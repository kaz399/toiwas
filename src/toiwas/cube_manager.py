import asyncio
from os import PathLike

import wasmtime
from toio.simple import AsyncSimpleCube

from .runtime import WasmRuntime


class CubeRuntime(WasmRuntime):
    def __init__(
        self,
        wasm_file: PathLike,
        entry_point: str = "main",
        wasi: bool = True,
        cube_name: str | None = None,
    ) -> None:
        super().__init__(wasm_file=wasm_file, entry_point=entry_point, wasi=wasi)
        self.cube_name = cube_name

    def register_move(self, cube):
        i32 = wasmtime.ValType.i32

        def move(left, right, duration):
            future = asyncio.run_coroutine_threadsafe(
                cube.api.motor.motor_control(left, right, duration), self.loop
            )
            future.result()

        self._linker.define_func(
            "env", "move", wasmtime.FuncType([i32(), i32(), i32()], []), move
        )

    def register_sleep_ms(self, cube):
        i32 = wasmtime.ValType.i32

        def sleep_ms(ms):
            future = asyncio.run_coroutine_threadsafe(
                asyncio.sleep(ms / 1000), self.loop
            )
            future.result()

        self._linker.define_func(
            "env",
            "sleep_ms",
            wasmtime.FuncType(
                [i32()],
                [],
            ),
            sleep_ms,
        )

    def setup_cube_functions(self, cube) -> None:
        self.register_move(cube)
        self.register_sleep_ms(cube)

    def cube_main(self) -> int:
        return self.run()

    async def main(self) -> int:
        self.loop = asyncio.get_running_loop()
        async with AsyncSimpleCube(name=self.cube_name) as cube:
            self.setup_cube_functions(cube)
            result = await asyncio.to_thread(self.cube_main)
        return result



