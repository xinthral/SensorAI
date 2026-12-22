# Architecture

SensorAI has two programs that talk over a local connection: a Minecraft mod that senses and acts, and a Python project that learns.

```
mod/ (Java, Fabric client + integrated server)     ml/ (Python, Gymnasium + PyTorch)
  client sensors  -> observation -------------->  env wrapper -> policy (PPO)
  input injector  <-------------- action          reward engine <- events, telemetry
  server hooks    -> events, telemetry -------->  curriculum, logging, evaluation
            proto/ = shared message schema (Protobuf over localhost TCP)
```

Build instructions are in [mod/](../mod/README.md) and [ml/](../ml/README.md).

## Decisions

| Topic | Decision |
|---|---|
| Goal | Unlock as many advancements as possible in one life |
| Mod | Client-side Fabric mod, one pinned Minecraft 26.x version, Java 25 |
| Perception | Structured data a player could perceive; no x-ray |
| Actions | Human inputs only, including mouse-driven inventory screens |
| Learning | One policy, staged curriculum, RL first; human demos if a stage stalls |
| Death | Ends the episode |

## Principles

1. **The mod reports facts; Python assigns rewards.** Tuning rewards never needs a mod rebuild.
2. **The policy sees only observations.** Events and telemetry come from the server and may contain hidden information, so they feed rewards and metrics only. The Python environment returns them in `info`, never in the observation.
3. **The game waits for the agent.** Results must not depend on how fast the policy runs.

## Step cycle

1. Python sends an action.
2. The mod applies the inputs.
3. Client and integrated server advance together by N ticks. Start with N = 4: at 20 ticks per game-second, that is 5 decisions per game-second.
4. The mod gathers events and telemetry from all N ticks, and one observation from the last.
5. The mod replies and waits.

If the agent dies partway through, the step stops at that tick.

Client and server run on separate threads, so each tick takes strict turns:

1. The client ticks while the server is parked.
2. The mod waits until every packet between them has been received.
3. The server ticks while the client waits.
4. The mod waits for packets again, then the client applies what the server sent.

While waiting for an action, the window stays responsive but nothing ticks. Lockstep starts when an agent first connects and stays on until the world closes.

The code is in `TurnGate` (the turns) and `Lockstep` (steps, resets and timeouts).

## Drawing

The agent never needs the picture, so games skip drawing in lockstep. Lighting still updates, because sensing depends on it. One frame every 5 seconds lets the GPU clean up. Particles, ambient effects and animated textures are skipped too.

To watch a game, press **F9** in its window. Each press moves to the next mode:

| Mode | What you see |
|---|---|
| Drawing off | A frame every 5 seconds |
| Watching, full speed | Every tick, as fast as the game runs |
| Watching, real time | Every tick, at normal game speed |

When games are stepped together, a watched game slows down all the others.

## Reset

| Type | What happens | Used for |
|---|---|---|
| Soft | Restore the lesson area, teleport, reset inventory, health, hunger, effects and time, revoke advancements | Lessons |
| Hard | Create a new world from a given seed | Full-game episodes |

A reset replies with the first observation only when nearby chunks are loaded and any open screen is closed.

## Connection

- Localhost only, one port and one game folder per instance.
- Every message is Protobuf, preceded by its length as a 4-byte little-endian integer. The handshake compares schema versions and refuses a mismatch.
- One agent at a time; a second one is refused.
- If Python disconnects, or sends nothing for 30 seconds during an episode, the mod releases all inputs and keeps the world frozen until an agent reconnects and resets. The interrupted episode is discarded.

| Setting (Java system property) | Default |
|---|---|
| `sensorai.port` | 5555 |
| `sensorai.ticksPerStep` | 4 |
| `sensorai.timeoutSeconds` | 30 |
| `sensorai.viewDistance` | 8 chunks; the furthest the agent can ever see |
| `sensorai.simulationDistance` | 6 chunks |
| `sensorai.watch` | `OFF`; also `FAST` or `REAL_TIME` |

## Running several games

`sensorai.games.Game` starts Minecraft directly from Python, with its own port, folder and memory limit, and stops it again. Call `export_launch()` once first: it builds the mod and records how to start it.

```python
from sensorai.games import Game, export_launch

export_launch()
with Game("game0", port=5571) as game, game.connect() as bridge:
    bridge.reset()
```

Without a test-world setting, the game waits at the title screen until someone opens a world. Creating worlds on request is WBS 2.5.

## Logged data

- **Per episode:** seed, stage, reward by component, advancements with timestamps, survival time, cause of death
- **Per run:** git commit, config, schema version, decisions per second, PPO health (entropy, KL, value loss)
- **Headline metric:** median advancements per life on held-out seeds
