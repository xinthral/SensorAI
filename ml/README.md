# SensorAI ML project

Needs [uv](https://docs.astral.sh/uv/), which installs Python 3.12 and all packages.

Set up and test, from this folder:

```
uv run pytest
```

## Train

```
uv run python -m sensorai.train my-run
```

This opens four games and trains until every lesson is passed. Ctrl+C saves and stops; the same command continues. Follow progress with `uv run tensorboard --logdir runs`, or draw a picture of it with `uv run --with matplotlib python scripts/plot_run.py my-run`.

To watch the best agent so far play live:

```
uv run python -m sensorai.watch my-run --dots
```

`--dots` shows what the agent sees. Add `--lesson` or `--seed` to pick what it plays.

On Windows this uses an NVIDIA graphics card. Elsewhere, `pyproject.toml` installs the CPU version of PyTorch.

## Use the environment yourself

Wrap one or more connections:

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

## Change the message format

After changing [`proto/`](../proto/sensorai/v0/sensorai.proto), raise its schema version and regenerate the Python code. A test fails if you forget to regenerate.

```
uv run python scripts/generate_proto.py
```
