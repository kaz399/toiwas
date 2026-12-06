import asyncio
import logging
from collections.abc import Coroutine
from enum import IntEnum
from typing import Any

import wasmtime

from .backends import CubeBackend, CubeIOError, CubeNotConnectedError

logger = logging.getLogger(__name__)


class AbiResult(IntEnum):
    OK = 0
    INVALID_ARGUMENT = -1
    NOT_CONNECTED = -2
    TIMEOUT = -3
    IO_ERROR = -4
    STOPPING = -5


class ToioHostFunctions:
    def __init__(
        self,
        backend: CubeBackend,
        loop: asyncio.AbstractEventLoop,
        operation_timeout: float = 5.0,
    ) -> None:
        self._backend = backend
        self._loop = loop
        self._timeout = operation_timeout

    def _submit(self, coro: Coroutine[Any, Any, None]) -> AbiResult:
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        try:
            future.result(timeout=self._timeout)
        except TimeoutError:
            future.cancel()
            return AbiResult.TIMEOUT
        except CubeNotConnectedError:
            return AbiResult.NOT_CONNECTED
        except CubeIOError:
            return AbiResult.IO_ERROR
        return AbiResult.OK

    def register(self, linker: wasmtime.Linker) -> None:
        """Called inside the worker thread to bind toio_* imports."""
        i32 = wasmtime.ValType.i32

        def move(left, right, duration_ms) -> int:
            logger.debug(
                "[move] left:%d, right:%d, duration_ms:%d", left, right, duration_ms
            )
            if not (-115 <= left <= 115):
                return AbiResult.INVALID_ARGUMENT
            if not (-115 <= right <= 115):
                return AbiResult.INVALID_ARGUMENT
            if not (1 <= int(duration_ms / 10) <= 255):
                return AbiResult.INVALID_ARGUMENT
            return self._submit(self._backend.move(left, right, duration_ms))

        linker.define_func(
            "toio", "move", wasmtime.FuncType([i32(), i32(), i32()], [i32()]), move
        )

        def stop() -> int:
            logger.debug("[stop]")
            return self._submit(self._backend.stop())

        linker.define_func("toio", "stop", wasmtime.FuncType([], [i32()]), stop)

        def sleep_ms(ms) -> None:
            logger.debug("[sleep_ms] ms:%d", ms)
            ms = max(ms, 0)
            future = asyncio.run_coroutine_threadsafe(
                asyncio.sleep(ms / 1000), self._loop
            )
            future.result()

        linker.define_func(
            "toio",
            "sleep_ms",
            wasmtime.FuncType(
                [i32()],
                [],
            ),
            sleep_ms,
        )

        def set_light(r: int, g: int, b: int, duration_ms: int) -> int:
            logger.debug(
                "[set_light] duration_ms:%d, r:%d, g:%d, b:%d", duration_ms, r, g, b
            )
            if not (0 <= r <= 255):
                return AbiResult.INVALID_ARGUMENT
            if not (0 <= g <= 255):
                return AbiResult.INVALID_ARGUMENT
            if not (0 <= b <= 255):
                return AbiResult.INVALID_ARGUMENT
            if not (0 <= int(duration_ms / 10) <= 255):
                return AbiResult.INVALID_ARGUMENT
            return self._submit(self._backend.set_light(r, g, b, duration_ms))

        linker.define_func(
            "toio",
            "set_light",
            wasmtime.FuncType([i32(), i32(), i32(), i32()], [i32()]),
            set_light,
        )

        def play_sound(sound_id: int) -> int:
            logger.debug("[play_sound] sound_id:%d", sound_id)
            if not (0 <= sound_id <= 255):
                return AbiResult.INVALID_ARGUMENT
            return self._submit(self._backend.play_sound(sound_id))

        linker.define_func(
            "toio", "play_sound", wasmtime.FuncType([i32()], [i32()]), play_sound
        )
