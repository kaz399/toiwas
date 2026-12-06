import argparse
import asyncio
import traceback
from collections.abc import Sequence
from os import PathLike
from pathlib import Path

from .backends import BleCubeBackend, CubeBackend
from .host_functions import ToioHostFunctions
from .runtime import WasmRuntime


async def run_guest(wasm_file: PathLike, backend: CubeBackend, wasi: bool) -> int:
    try:
        async with backend:
            loop = asyncio.get_running_loop()
            runtime = WasmRuntime(wasm_file, wasi=wasi)
            host = ToioHostFunctions(backend=backend, loop=loop)

            try:
                return await asyncio.to_thread(runtime.run, host.register)
            finally:
                await backend.stop()
    except Exception:
        traceback.print_exc()
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="toiwas",
        description="Run a WebAssembly guest to control a toio Core Cube.",
    )
    parser.add_argument("wasm", type=Path, help="path to the guest Wasm module")
    parser.add_argument(
        "--wasi",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="disable wasi",
    )

    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--simulate", action="store_true", help="use the cube simulator"
    )
    target.add_argument("--cube", metavar="NAME", help="select a cube by name")

    args = parser.parse_args(argv)

    backend = BleCubeBackend(cube_name=args.cube)
    result = asyncio.run(run_guest(args.wasm, backend, args.wasi))
    return result
