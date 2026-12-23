# Rewards and curriculum

All numbers are starting guesses and will be tuned. Each lesson has [its own file](../ml/src/sensorai/lessons/) with its area, success rule, time limit and rewards. The mod only reports facts, so changing a reward never needs a mod rebuild.

## Rewards

| Layer | Example | Value | Rule |
|---|---|---|---|
| Objective | Advancement unlocked | +10, plus 10% for each step from the root of its tab | Once per life |
| Milestone | First log, planks, table, pickaxe | +0.5 to +3 | Once per life |
| Success | The lesson's goal is reached | +1 | Ends the episode |
| Shaping | Break progress, approaching a target | At most 0.05 per step | Potential-based; fades as success rises |
| Survival | Health lost, including starvation | −0.05 per HP | Healing earns nothing |
| Death | Episode ends | −5 | The main cost is lost future reward |
| Time | Each decision | −min(0.001, 2.5 / max decisions) | Total never exceeds half the death penalty |

**Why the time cost is scaled:** a Minecraft day is 20 minutes, or 6,000 decisions. A flat −0.001 would total −6, making it cheaper to die than to live through the day.

**Potential-based shaping** rewards the change in a progress score, so moving toward a target and back again earns nothing overall. This makes loops unprofitable. C0 and C1 have three scores: closeness to the nearest log, turning towards it and, in C1, mining progress. The trainer's discount must match the one given to the environment.

**Fading:** full shaping below 50% success over the last 100 training episodes, falling linearly to zero at the stage's gate.

## Exploits to test for

| Exploit | Prevention |
|---|---|
| Placing and re-mining a block, dropping and picking up an item | Rewards pay once per life |
| Unlocking an advancement by dying (the Adventure root may unlock when a mob kills you) | Ignore unlocks on the death tick |
| Dying early to stop the time cost | Time cost is capped below the death penalty |
| Hiding forever | Episode ends after a long period without progress |
| Starting to mine, stopping, starting again | Lost progress takes its reward back |
| Mining anything else for the mining hint | Only the lesson's target blocks count |

Each one has a unit test in `ml/tests/test_rewards.py` or `test_environment.py`. A lesson file whose time cost could exceed half the death penalty is refused.

## Curriculum

Gates are measured over 100 evaluation episodes on held-out seeds.

| Stage | Lesson | Gate to advance |
|---|---|---|
| C0 | Look at a tree trunk and walk up to it: crosshair on a log, within reach | ≥ 90% success |
| C1 | **Chop a tree and collect the log** (first win) | ≥ 80%, and ≥ 5× the better random agent |
| C2 | Open inventory, move the cursor, move an item | ≥ 90% |
| C3 | Logs → planks → crafting table | ≥ 70% |
| C4 | Place table, craft wooden pickaxe | ≥ 60% |
| C5 | Mine stone, craft stone pickaxe | ≥ 60% |
| C6 | Eat, avoid hazards, survive a night | ≥ 70% survive with progress |
| C7 | Furnace, smelt iron, iron pickaxe | ≥ 30% |
| C8 | Full game, one life | None; track median advancements per life |

- **Prepared starts:** later lessons begin with the items they need, then are chained from an empty inventory.
- **Moving on:** only a separate test counts, never training results. By default one runs every 250,000 decisions.
- **Random agents:** one picks every control anew each decision, the other keeps each choice for about 2 seconds. The better score is the one to beat.
- **Remembering:** about 20% of episodes replay earlier stages.
- **C6 progress:** at least one milestone earned during the episode, so hiding alone does not pass.

## Expectations

There are about 126 advancements; confirm the count for the pinned version. Clearing them all is the direction, not the finish line, since some need the Ender Dragon or every biome. Reaching C7 with human inputs on one GPU would be a strong result. Diamonds, the Nether and beyond are stretch goals.
