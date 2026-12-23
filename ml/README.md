# SensorAI ML project

Needs [uv](https://docs.astral.sh/uv/), which installs Python 3.12 and all packages.

Set up and test, from this folder:

```
uv run pytest
```

To train or test in the real game, wrap one or more connections:

```python
from sensorai import lessons
from sensorai.environment import SensorAIEnv
from sensorai.games import Game, export_launch

export_launch()
with Game("game0", port=5571, properties={"testWorld": 1}) as game, game.connect() as bridge:
    env = SensorAIEnv(bridge, lessons.load("c1_chop_tree"))
    observation, info = env.reset(seed=0)
```

Without Minecraft, use `sensorai.fake.FakeGame()` in place of `bridge`. Lessons and their rewards are the TOML files in [`src/sensorai/lessons/`](src/sensorai/lessons/). Scores to beat are in [`baselines.json`](baselines.json).

After changing [`proto/`](../proto/sensorai/v0/sensorai.proto), raise its schema version and regenerate the Python code. A test fails if you forget to regenerate.

```
uv run python scripts/generate_proto.py
```
