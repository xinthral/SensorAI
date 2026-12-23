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

### Seeing what the agent sees

Press **F8** to show one dot per vision ray, coloured by what it met. A smaller dot inside is what lies behind a see-through surface; a black dot with a white edge is too dark to recognize. The panel lists body readings, the crosshair target, the current inputs and the most common types. It also works while you play yourself.

## Reset

| Type | What happens | Used for |
|---|---|---|
| Soft | Teleport, reset inventory, experience, health, hunger and effects, revoke advancements. With a lesson area: also rebuild it, remove animals and items, and set a clear morning | Lessons |
| Hard | Close the open world, create a new natural one from a given seed, then do a soft reset there. Takes about 7 seconds | Natural terrain, full-game episodes |

A reset replies with the first observation only when nearby chunks are loaded and any open screen is closed.

A lesson area is a square of grass inside a fence, with natural oaks at random spots. The reset's seed decides the spots and the start direction. Building one replaces everything there, so the mod refuses it outside flat worlds. No tree stands within two blocks of the start: its leaves could hang at head height and make the player crawl. Without a lesson area, a soft reset leaves the world's blocks, animals and time as they are, and only removes loose items and experience.

**Starting items:** a reset can ask for items, one stack of each. The seed picks their slots, so the agent can't learn a slot by heart. Otherwise the inventory starts empty.

**In natural worlds**, a reset can ask for a natural start: a clear morning on dry ground, at a spot the seed picks around the world's spawn, with a tree nearby if wanted. Every 20 seeds share a world, so most lives only move to a new spot. Digging from earlier lives stays.

**Deleting worlds:** a hard reset deletes the world it replaces. It only does so for worlds the mod made itself (`sensorai-test-...`), and refuses if any other world is open.

The player can't be hurt until the first observation is sent. Otherwise a mob waiting at spawn could hit before the agent's first decision.

## Connection

- Localhost only, one port and one game folder per instance.
- Every message is Protobuf, preceded by its length as a 4-byte little-endian integer. The handshake compares schema versions and refuses a mismatch.
- One agent at a time; a second one is refused.
- If Python disconnects, or sends nothing for 5 minutes during an episode, the mod releases all inputs and keeps the world frozen until an agent reconnects and resets. The interrupted episode is discarded.

| Setting (Java system property) | Default |
|---|---|
| `sensorai.port` | 5555 |
| `sensorai.ticksPerStep` | 4 |
| `sensorai.timeoutSeconds` | 300 |
| `sensorai.viewDistance` | 8 chunks; the furthest the agent can ever see |
| `sensorai.simulationDistance` | 6 chunks |
| `sensorai.watch` | `OFF`; also `FAST` or `REAL_TIME` |
| `sensorai.overlay` | `false`; `true` starts with the overlay shown |
| `sensorai.checkScreens` | `false`; `true` compares the reported slots with the drawn ones and logs the totals. For tests only |

## Running several games

`sensorai.games.Game` starts Minecraft directly from Python, with its own port, folder and memory limit, and stops it again. Call `export_launch()` once first: it builds the mod and records how to start it.

```python
from sensorai.games import Game, export_launch

export_launch()
with Game("game0", port=5571) as game, game.connect() as bridge:
    bridge.reset()
```

Without a test-world setting, the game waits at the title screen until someone opens a world.

## Learning environment

`sensorai.environment` turns running games into a standard [Gymnasium](https://gymnasium.farama.org/) environment: `SensorAIEnv` for one game, `SensorAIVectorEnv` for several stepped together.

| Module | Job |
|---|---|
| `lessons` | Reads and checks the lesson files |
| `observations` | Turns the mod's observation, and nothing else, into arrays for the policy |
| `controls` | The agent's choices, which of them are allowed now, and the message to the mod |
| `rewards` | Turns events and telemetry into rewards, split by reason |
| `curriculum` | Picks each episode's lesson and seed, fades hints, moves on after a passed test |
| `agents`, `evaluation` | Random agents, a scripted tree chopper and a scripted crafter, and scoring on held-out seeds |
| `fake` | A tiny stand-in for the game, so all of this can be tested without Minecraft |

- **Not for the policy:** `info` holds events, telemetry and, at the end, the episode summary. Only its `action_mask` may be used to choose actions.
- **Seeds:** training uses 0 to 999,999 and the separate tests start at 1,000,000.
- **Choices that aren't allowed** are replaced by doing nothing.

## Trainer

| Module | Job |
|---|---|
| `network` | What the agent sees now goes through an encoder, then an LSTM for memory, then to one preference per choice and an estimate of the reward to come. At most 2^22 parameters |
| `ppo` | The learning algorithm. It plays all games for 430 decisions each, learns from them, and repeats |
| `training` | The full loop: playing, learning, separate tests, logs and checkpoints |
| `train`, `watch` | The commands for training in real games and for watching a saved agent |

- **Open screens:** one small network part reads every slot, so it works for screens with any number of them. Its output is zero while no inventory screen is open.
- **Memory** is trained on stretches of 215 decisions (43 seconds) and cleared at the start of every episode.
- **Randomness:** the agent draws its choices at random, in tests too. In tests and when watching, each episode's draws come from its seed.
- **The games wait** while the agent learns.
- **Run folder:** `ml/runs/<name>/` holds the config, TensorBoard logs, one line per episode in `episodes.jsonl`, and the checkpoints: the last 5, the best, and one per separate test. It is not in git.
- **Continuing:** a restarted run gets back its network, optimizer, curriculum and random numbers. The episodes under way are lost and new ones start.
- **Compatibility:** a checkpoint only loads in a game with the same blocks, items, effects and screens, and in the same network. Sprint 7's agents don't load since Sprint 8 added the screens.

## Logged data

- **Per episode:** seed, stage, reward by component, advancements with timestamps, survival time, cause of death
- **Per run:** git commit, config, schema version, decisions per second, PPO health (entropy, KL, value loss)
- **Headline metric:** median advancements per life on held-out seeds
