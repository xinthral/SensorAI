# SensorAI
A Minecraft mod meant to expose sensory data for machine learning control. We all yern for the mines, even the AI.


## Overview
The mod reports what a player could perceive and applies keyboard and mouse inputs. A Python project learns to play through it, aiming to unlock as many advancements as possible in a single life.

**Status:** Sprint 1, foundation. The two projects and their shared message format exist; the mod does not sense or act yet.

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
