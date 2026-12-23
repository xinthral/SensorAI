# SensorAI
A Minecraft mod meant to expose sensory data for machine learning control. We all yern for the mines, even the AI.


## Overview
The mod reports what a player could perceive and applies keyboard and mouse inputs. A Python project learns to play through it, aiming to unlock as many advancements as possible in a single life.

**Status:** Sprint 5 done. Lessons, rewards and a learning environment are in place for walking to a tree and chopping it, with random and scripted scores to beat. Nothing learns yet; that is Sprint 6.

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
