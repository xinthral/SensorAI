# SensorAI ML project

Needs [uv](https://docs.astral.sh/uv/), which installs Python 3.12 and all packages.

Set up and test, from this folder:

```
uv run pytest
```

After changing [`proto/`](../proto/sensorai/v0/sensorai.proto), raise its schema version and regenerate the Python code. A test fails if you forget to regenerate.

```
uv run python scripts/generate_proto.py
```
