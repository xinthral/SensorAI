# SensorAI
A Minecraft mod meant to expose sensory data for machine learning control. We all yern for the mines, even the AI.


## Overview
The mod reports what a player could perceive and applies keyboard and mouse inputs. A Python project learns to play through it, aiming to unlock as many advancements as possible in a single life.

**Status:** Sprint 7 done, and with it the first win. Starting from nothing, the agent learns to walk to a tree and chop it in Minecraft in about half an hour. It managed this in three runs out of three, on a flat practice area. Sprint 8 is done too: the agent can now see and use the inventory and crafting screens. A scripted player turned logs into a wooden pickaxe that way in 100 of 100 starts. The first lessons can still be learned from nothing with the new senses. Next is Sprint 9: teaching the agent to craft.

## Layout
- [mod/](mod/README.md): the Minecraft mod (Java)
- [ml/](ml/README.md): the learning project (Python)
- [proto/](proto/sensorai/v0/sensorai.proto): the message format they share

## Docs
- [Work breakdown structure](docs/WBS.md): tasks, dependencies and gates
- [Sprints](docs/sprints.md): design Q&A, budget tests and the sprint plan
- [Architecture](docs/architecture.md): components, step cycle and resets
- [Observation and action spec](docs/observation-action-spec.md): what the agent sees and controls
- [Rewards and curriculum](docs/rewards-and-curriculum.md): what it is rewarded for and in what order it learns

## License
Proprietary, © 2026 XinthralLLC. Individuals may use and redistribute SensorAI unaltered; altering it or claiming ownership is not allowed. See the [license](LICENSE) for the full terms and the [third-party notices](THIRD_PARTY_NOTICES.md) for bundled components.
