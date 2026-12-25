# Work breakdown structure

Size is relative effort: S, M or L. "Needs" lists what must be finished first.

**Related:** [sprints](sprints.md) · [architecture](architecture.md) · [observation and action spec](observation-action-spec.md) · [rewards and curriculum](rewards-and-curriculum.md)

**Critical path:** 1.1 → 1.2 → 2.1 → 2.2 → G1 → 4.1 → 6.1 → 6.2

## 1. Foundation

| Done | ID | Work package | Size | Needs |
|---|---|---|---|---|
| [x] | 1.1 | Pin Minecraft, Fabric Loader, Fabric API and Loom versions | S | – |
| [x] | 1.2 | Create `mod/` Gradle project and `ml/` Python project | S | 1.1 |
| [x] | 1.3 | Define versioned `proto/` schema v0; generate Java and Python code | M | 1.2 |
| [x] | 1.4 | CI: build the mod, lint and unit-test Python | S | 1.2 |

## 2. Mod: control and speed

The highest-risk work, so it comes first.

| Done | ID | Work package | Size | Needs |
|---|---|---|---|---|
| [x] | 2.1 | Lockstep tick control across client and server threads | L | 1.2 |
| [x] | 2.2 | Uncapped tick rate; minimal or no world rendering | L | 2.1 |
| [x] | 2.3 | TCP bridge with timeouts and reconnect | M | 1.3 |
| [x] | 2.4 | Soft reset | M | 2.1 |
| [x] | 2.5 | Hard reset with seed | M | 2.1 |
| [x] | 2.6 | Several instances with separate ports and folders | M | 2.3 |
| [x] | **G1** | **Gate: ≥ 100 decisions/s in total** | – | 2.2, 2.6 |

G1 means 1M decisions in under 3 hours. If it is missed, revisit rendering, instance count or decision rate before continuing. Re-measure once ray vision (3.1) is in, since sensing adds cost.

## 3. Mod: sensors, inputs and events

| Done | ID | Work package | Size | Needs |
|---|---|---|---|---|
| [x] | 3.1 | Ray vision and crosshair | L | 1.3 |
| [x] | 3.2 | Body, inventory and context | S | 1.3 |
| [x] | 3.3 | GUI state | M | 1.3 |
| [x] | 3.4 | Keyboard and mouse injection in the world | M | 1.3, 2.1 |
| [x] | 3.5 | Mouse and keyboard injection in GUIs | L | 3.3, 3.4 |
| [x] | 3.6 | Server events and telemetry | M | 1.3 |
| [x] | 3.7 | Debug overlay showing what the agent sees | M | 3.1 |
| [ ] | 3.8 | Only if 6.2 stalls: record human play in the same format | M | 3.1, 3.2, 3.3, 3.5, 3.6 |

## 4. ML environment

| Done | ID | Work package | Size | Needs |
|---|---|---|---|---|
| [x] | 4.1 | Gymnasium wrapper, then vectorized | M | G1, 2.4, 3.1, 3.2, 3.4 |
| [x] | 4.2 | Reward engine: config-driven, unit-tested, logs each component | M | 1.3 |
| [x] | 4.3 | Task definitions and curriculum scheduler | M | 2.4, 4.2 |
| [x] | 4.4 | Fake environment for testing without Minecraft | S | 1.3 |

## 5. Training

| Done | ID | Work package | Size | Needs |
|---|---|---|---|---|
| [x] | 5.1 | Random and scripted baselines | S | 4.1 |
| [x] | 5.2 | PPO in readable, CleanRL style; check on a standard small environment first | M | 1.2 |
| [x] | 5.3 | Policy network: embeddings, ray encoder, inventory encoder, LSTM memory | L | 4.4, 5.2 |
| [x] | 5.4 | Checkpoints, resume, TensorBoard, saved config per run | M | 5.2 |
| [x] | 5.5 | Evaluation on fixed held-out seeds; replay viewer | M | 4.1, 4.3 |

4.2, 4.4, 5.2, 5.3 and 5.4 don't need a working game connection, so they can proceed alongside sections 2 and 3.

## 6. Learning stages

| Done | ID | Work package | Size | Needs |
|---|---|---|---|---|
| [x] | 6.1 | Train C0 and C1 | L | 3.6, 5.1, 5.3, 5.4, 5.5 |
| [x] | **G2** | **Gate: first win, the agent reliably chops a tree** | – | 6.1 |
| [ ] | 6.2 | Train C2 to C4 (GUI crafting) | L | G2, 3.5 |
| [ ] | **G3** | **Gate: crafts a wooden pickaxe** | – | 6.2 |
| [ ] | 6.3 | Only if 6.2 stalls after two reward or lesson revisions: record demos, pretrain by imitation | L | 3.8 |
| [ ] | 6.4 | Train C5 to C7 | L | G3 |
| [ ] | **G4** | **Gate: crafts an iron pickaxe** | – | 6.4 |
| [ ] | 6.5 | Train C8 full game; report advancements per life | L | G4, 2.5 |

Gate thresholds are in the [curriculum](rewards-and-curriculum.md#curriculum).

## Risks

| Risk | Response |
|---|---|
| Simulation too slow | G1 comes before Minecraft training |
| GUI crafting never learned | Isolated C2 lesson, prepared inventories, demo fallback (6.3) |
| Reward exploits | Component logging, replay review, unit tests |
| Forgetting old skills | Replay earlier lessons; re-evaluate all stages |
| Minecraft updates | Stay on the pinned version |

## Acceptance checks

- **Determinism:** the same seed and actions give matching results across short runs, within a documented tolerance.
- **Fairness:** the overlay shows no hidden blocks, and no event or telemetry field reaches the policy.
- **Stability:** a 1-hour random-agent run across all instances finishes without a hang or memory growth.
- **Learning code:** PPO solves the small reference environment before it touches Minecraft.
