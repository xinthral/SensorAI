# Observation, action and event spec (v0)

This contract is implemented by the [message schema](../proto/sensorai/v0/sensorai.proto). Change both together.

## Observations: what the policy sees

Everything here must be something a player could perceive on screen.

| Group | Contents |
|---|---|
| Vision | 32×18 rays across the field of view. Each gives block or entity type, distance and light of the first surface, plus type and distance of the first solid thing behind it if that surface is see-through. [Details](#vision) |
| Crosshair | Target type, whether it is in reach, break progress |
| Body | Health, hunger, air, armor, velocity, pitch, on-ground, in-water, status effects |
| Inventory | Item, count and durability per slot; selected hotbar slot |
| GUI | Open screen type, cursor position, hovered slot, visible slots and their screen positions, carried item |
| Context | Active task ID, advancements unlocked, time of day (only when sky is visible) |

**Excluded:** coordinates, world seed, hidden blocks, off-screen entities. Sound may be added later.

### Screens

While an inventory screen is open, the agent sees what a player does on it:

- **Slots:** item, count, durability and position of every slot shown. Positions are measured in slots from the middle of the screen, so they mean the same in a window of any size.
- **Cursor:** its position, the slot under it and the stack it carries. It starts in the middle whenever a screen opens.
- **For the policy**, each slot also gets its distance from the cursor. Up to 90 slots fit, enough for a large chest.
- **Other screens**, such as the death screen, only report their type.

### Vision

- **Field of view:** 70° high on a 16:9 screen, the game's default. Rays are about 1.6° apart at the centre and 4° at the sides. `HelloReply` sends their exact positions.
- **Range:** 128 blocks, or less where fog hides things: underwater, in lava, or with blindness.
- **Darkness:** a surface that would look black to a player is reported as `sensorai:dark`, without a distance. Block light 1 is dark and 2 is not. On the surface at night, open ground stays visible but deep shade doesn't.
- **See-through:** a ray passes any amount of water and clear glass, up to three plants or stained panes, and one leaf block. What stops it is reported as the thing behind. The list is in `SeeThrough`; anything not on it is solid.
- **Entities:** met at their hitbox, which is slightly larger than the drawn body. Invisible ones are never reported.
- **Not reported:** block states, such as a crop's age or an open door, and which item a dropped item is.

The crosshair follows the same rules. If its target is too dark to recognize, the agent still learns that something is in reach, as a player does from the block outline.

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
| Mouse X, mouse Y | 11 each: 0, ±1, ±3, ±8, ±20, ±45 degrees |

- **Mouse:** turns the camera in the world and moves the cursor in a GUI, where the choices are 0, ±1/9, ±1/3, ±1, ±3 and ±6 slots. The cursor moves first, then clicks.
- **Sneak:** acts as shift in a GUI, for shift-clicking.
- **Holding:** attack, use and movement stay held for the whole step. Choosing attack again keeps holding it, which mining requires.
- **Clicking:** in a GUI, each attack or use choice is one full press and release.
- **Single press:** drop, hotbar and inventory fire once per step.
- **Open screens:** the inventory key also closes any screen. In inventory screens, the mouse, attack, use and sneak work too. In any other screen, nothing else does. An input meant for a screen never reaches the world, even if the screen closes.
- **Dropping items:** the cursor can leave the inventory's picture by 1.5 slots. Clicking there drops the carried stack, as in the normal game.
- **Recipe book:** its button can't be clicked. The agent places items in the grid itself.
- **Masking:** choices with no effect are masked, such as movement in a GUI. The pause menu and chat are unreachable.

## Events: for rewards and metrics only

Each event carries its tick number. Only the agent's own actions count, not those of mobs or other players.

| Event | Details |
|---|---|
| Block broken, block placed | Block type |
| Item picked up, crafted, smelted | Item, count |
| Item moved in GUI | Item, source slot, destination slot, numbered as the open screen numbers them |
| Damage taken | Health actually lost, source (including starvation) |
| Food eaten | Item. Cake is not reported, since it is eaten as a block |
| Entity killed | Entity type |
| Advancement unlocked | Advancement ID, steps from the root of its tab. Hidden ones that only unlock recipes are left out |
| Screen opened, closed | Screen type |
| Death | Cause |

## Telemetry: for rewards and metrics only

Sent once per step. It may contain hidden information, so it must never reach the policy.

| Field | Used for |
|---|---|
| Distance and angle to the nearest log in the lesson area | Hints for C0 and C1 |
| World time | C6 night survival |
| Position and seed | Replay and debugging |
