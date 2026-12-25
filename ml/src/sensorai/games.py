"""Starts and stops Minecraft instances, each with its own port and folder."""

import os
import socket
import subprocess
import time
from pathlib import Path

from sensorai.bridge import DEFAULT_PORT, Bridge

MOD = Path(__file__).resolve().parents[3] / "mod"
DEFAULT_HEAP_MB = 2048
# Quiet, and straight past the first-run screen. Used only when a game folder is new.
_FIRST_OPTIONS = {
    "onboardAccessibility": "false",
    "soundCategory_master": "0.0",
    "tutorialStep": "none",
}
# The lowest video settings, to save memory. They don't change what the agent senses. The mod sets
# its own distances once an agent connects, so these two only matter while a world loads.
# Leave entityDistanceScaling alone: it decides which entities the agent can see.
_LOW_VIDEO = {
    "ao": "false",
    "biomeBlendRadius": "0",
    "chunkSectionFadeInTime": "0.0",
    "cloudRange": "2",
    "entityShadows": "false",
    "improvedFog": "false",
    "maxAnisotropyBit": "1",
    "menuBackgroundBlurriness": "0",
    "mipmapLevels": "0",
    "particles": "2",
    "renderClouds": '"false"',
    "renderDistance": "8",
    "simulationDistance": "6",
}


def export_launch() -> None:
    """Builds the mod and writes the launch files. Run once before starting games."""
    gradle = MOD / ("gradlew.bat" if os.name == "nt" else "gradlew")
    subprocess.run(
        [str(gradle), "exportLaunch", "--console=plain", "--quiet"],
        cwd=MOD,
        stdin=subprocess.DEVNULL,
        check=True,
    )


class Game:
    """One running game. Stop it, or use it in a `with` block."""

    def __init__(
        self,
        name: str,
        port: int = DEFAULT_PORT,
        properties: dict[str, object] | None = None,
        heap_mb: int = DEFAULT_HEAP_MB,
        extra_mods: str | None = None,
        size: tuple[int, int] = (480, 270),
        low_video: bool = True,
    ):
        """`properties` are mod settings without the `sensorai.` prefix.

        `extra_mods` is a mod jar to load as well. `size` is the window's, in pixels.
        `low_video` sets the lowest video settings; turn it off for games people watch.
        """
        self.name = name
        self.port = port
        self.folder = MOD / "run" / name
        _require_free(port)
        self.folder.mkdir(parents=True, exist_ok=True)
        options = self.folder / "options.txt"
        if not options.exists():
            set_options(options, _FIRST_OPTIONS)
        if low_video:
            set_options(options, _LOW_VIDEO)
        self._log.unlink(missing_ok=True)  # so log() never shows an earlier run
        settings = {"port": port} | (properties or {})
        command = [
            (MOD / "build" / "launch.java").read_text().strip(),
            f"-Xmx{heap_mb}M",
            # Otherwise every game sizes its thread pools as if it had the whole CPU.
            "-XX:ActiveProcessorCount=4",
            *(f"-Dsensorai.{key}={_text(value)}" for key, value in settings.items()),
            *([f"-Dfabric.addMods={extra_mods}"] if extra_mods else []),
            f"@{MOD / 'build' / 'launch.args'}",
            *("--width", str(size[0]), "--height", str(size[1])),
        ]
        with (self.folder / "console.log").open("w") as console:
            self.process = subprocess.Popen(
                command,
                cwd=self.folder,
                stdin=subprocess.DEVNULL,
                stdout=console,
                stderr=subprocess.STDOUT,
            )

    @property
    def _log(self) -> Path:
        return self.folder / "logs" / "latest.log"

    def connect(self, reply_timeout: float = 120.0) -> Bridge:
        """Connects an agent, waiting for the game to start if needed."""
        return Bridge(self.port, connect_timeout=180, reply_timeout=reply_timeout)

    def log(self) -> str:
        return self._log.read_text(errors="replace") if self._log.exists() else ""

    def wait_for_log(self, text: str, seconds: float = 180) -> None:
        deadline = time.monotonic() + seconds
        while text not in self.log():
            if self.process.poll() is not None:
                raise RuntimeError(f"{self.name} exited; see {self.folder / 'console.log'}")
            if time.monotonic() > deadline:
                raise TimeoutError(f"{self.name} never logged {text!r}")
            time.sleep(0.5)

    def stop(self) -> None:
        """Ends the game at once. Unsaved world changes are lost."""
        self.process.kill()
        self.process.wait()

    def __enter__(self) -> "Game":
        return self

    def __exit__(self, *_) -> None:
        self.stop()


def set_options(path: Path, values: dict[str, str]) -> None:
    """Changes these settings in a Minecraft options file and keeps the rest."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    kept = [line for line in lines if line.split(":", 1)[0] not in values]
    changed = [f"{key}:{value}" for key, value in values.items()]
    path.write_text("\n".join(kept + changed) + "\n", encoding="utf-8")


def _text(value: object) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _require_free(port: int) -> None:
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"port {port} is in use; is a game from an earlier run still open?")
