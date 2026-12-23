# SensorAI mod

Client-side Fabric mod for Minecraft 26.4.1. Needs Java 25; Gradle downloads everything else.

Build it, from this folder:

```
.\gradlew build
```

On Linux or macOS, use `./gradlew build`. The jar lands in `build/libs/`.

| Task | What it does |
|---|---|
| `runClient` | Starts the game with the mod loaded |
| `runClientGameTest` | Starts the game, checks that vision never shows hidden blocks, exits. Pictures land in `build/run/clientGameTest/screenshots/` |
| `roundTripTest` | Sends a sample message to Python and back; also needs [uv](https://docs.astral.sh/uv/) |

Java message classes are generated from [`proto/`](../proto/sensorai/v0/sensorai.proto) during the build.
