"""Regenerates src/sensorai/v0 from the shared schema in proto/.

Usage: uv run python scripts/generate_proto.py
"""

import sys
from pathlib import Path

from grpc_tools import protoc

ML = Path(__file__).resolve().parent.parent
PROTO = ML.parent / "proto"


def generate(output: Path) -> None:
    source = PROTO / "sensorai" / "v0" / "sensorai.proto"
    code = protoc.main(
        ["protoc", f"-I{PROTO}", f"--python_out={output}", f"--pyi_out={output}", str(source)]
    )
    if code != 0:
        sys.exit(code)


if __name__ == "__main__":
    generate(ML / "src")
