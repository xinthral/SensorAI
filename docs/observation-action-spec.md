# Observation, action and event spec (v0)

This contract is implemented by the [message schema](../proto/sensorai/v0/sensorai.proto). Change both together.

## Observations: what the policy sees

Everything here must be something a player could perceive on screen.

| Group | Contents |
|---|---|
| Vision | Ray grid across the field of view, starting at 32×18. Each ray gives block or entity type, distance and light, stopping at the first visible surface |
| Crosshair | Target type, whether it is in reach, break progress |
| Body | Health, hunger, air, armor, velocity, pitch, on-ground, in-water, status effects |
| Inventory | Item, count and durability per slot; selected hotbar slot |
| GUI | Open screen type, cursor position, hovered slot, visible slots and their screen positions, carried item |
| Context | Active task ID, advancements unlocked, time of day (only when sky is visible) |

**Excluded:** coordinates, world seed, hidden blocks, off-screen entities. Sound may be added later.

## Actions: what the policy controls

One choice per group, per decision.

| Group | Choices |
|---|---|
| Move | none, forward, back |
| Strafe | none, left, right |
| Jump, sneak, sprint | off, on (each) |
| Attack / left click | off, on |
| Use / right click | off, on |
| Drop | off, on |
| Hotbar | none, 1–9 |
| Inventory key | off, on |
| Mouse X, mouse Y | Non-uniform bins: fine near zero, coarse further out |

- **Mouse:** turns the camera in the world and moves the cursor in a GUI.
- **Sneak:** acts as shift in a GUI, for shift-clicking.
- **Holding:** attack, use and movement stay held for the whole step. Choosing attack again keeps holding it, which mining requires.
- **Clicking:** in a GUI, each attack or use choice is one full press and release.
- **Single press:** drop, hotbar and inventory fire once per step.
- **Masking:** choices with no effect are masked, such as movement in a GUI. The pause menu and chat are unreachable.

## Events: for rewards and metrics only

Each event carries its tick number.

| Event | Details |
|---|---|
| Block broken, block placed | Block type |
| Item picked up, crafted, smelted | Item, count |
| Item moved in GUI | Item, source slot, destination slot |
| Damage taken | Amount, source (including starvation) |
| Food eaten | Item |
| Entity killed | Entity type |
| Advancement unlocked | Advancement ID |
| Screen opened, closed | Screen type |
| Death | Cause |

## Telemetry: for rewards and metrics only

Sent once per step. It may contain hidden information, so it must never reach the policy.

| Field | Used for |
|---|---|
| Distance and angle to the lesson target | Approach shaping, C0 success |
| World time | C6 night survival |
| Position and seed | Replay and debugging |
