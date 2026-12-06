import argparse
import asyncio
import logging
from collections.abc import Sequence
from os import PathLike
from pathlib import Path

from rich.logging import RichHandler

from .backends import BleCubeBackend, CubeBackend, SimulatorCubeBackend
from .host_functions import ToioHostFunctions
from .runtime import WasmRuntime

logger = logging.getLogger(__name__)


async def run_guest(wasm_file: PathLike, backend: CubeBackend, wasi: bool) -> int:
    logger.info("CLI: start wasm runtime")
    result: int | None = None
    async with backend:
        loop = asyncio.get_running_loop()
        runtime = WasmRuntime(wasm_file, wasi=wasi)
        host = ToioHostFunctions(backend=backend, loop=loop)

        try:
            result = await asyncio.to_thread(runtime.run, host.register)
        finally:
            logger.info("CLI: stop toio core cube")
            await backend.stop()
            if result is None:
                logger.info("CLI: end wasm runtime")
                result = 0
            else:
                logger.info("CLI: end wasm runtime (result:%d)", result)
    return result


def setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        handlers=[RichHandler(rich_tracebacks=True)],
    )
    if verbose:
        logging.getLogger("toiwas").setLevel(logging.DEBUG)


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
    parser.add_argument(
        "--verbose", "-v", action="store_true", default=False, help="verbose mode"
    )

    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--simulate", "-s", action="store_true", help="use the cube simulator"
    )
    target.add_argument("--cube", "-c", metavar="NAME", help="select a cube by name")

    args = parser.parse_args(argv)

    setup_logging(args.verbose)

    backend: CubeBackend
    if args.simulate:
        backend = SimulatorCubeBackend()
    else:
        backend = BleCubeBackend(cube_name=args.cube)

    result = asyncio.run(run_guest(args.wasm, backend, args.wasi))
    return result
