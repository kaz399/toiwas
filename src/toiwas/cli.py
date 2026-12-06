import argparse
import asyncio
from collections.abc import Sequence
from os import PathLike
from pathlib import Path

from .backends import BleCubeBackend, CubeBackend, SimulatorCubeBackend
from .host_functions import ToioHostFunctions
from .runtime import WasmRuntime


async def run_guest(wasm_file: PathLike, backend: CubeBackend, wasi: bool) -> int:
    async with backend:
        loop = asyncio.get_running_loop()
        runtime = WasmRuntime(wasm_file, wasi=wasi)
        host = ToioHostFunctions(backend=backend, loop=loop)

        try:
            return await asyncio.to_thread(runtime.run, host.register)
        finally:
            await backend.stop()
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
        help="enable/disable wasi",
    )

    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--simulate", "-s", action="store_true", help="use the cube simulator"
    )
    target.add_argument("--cube", "-c", metavar="NAME", help="select a cube by name")

    args = parser.parse_args(argv)

    backend: CubeBackend
    if args.simulate:
        backend = SimulatorCubeBackend()
    else:
        backend = BleCubeBackend(cube_name=args.cube)

    result = asyncio.run(run_guest(args.wasm, backend, args.wasi))
    return result
