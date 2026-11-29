import argparse
import sys
from collections.abc import Sequence
from pathlib import Path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="toiwas",
        description="Run a WebAssembly guest to control a toio Core Cube.",
    )
    parser.add_argument("wasm", type=Path, help="path to the guest Wasm module")

    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--simulate", action="store_true", help="use the cube simulator"
    )
    target.add_argument("--cube", metavar="NAME", help="select a cube by name")

    args = parser.parse_args(argv)
    print(f"toiwas: guest execution is not implemented ({args.wasm})", file=sys.stderr)
    return 1
