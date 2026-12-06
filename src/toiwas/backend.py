from types import TracebackType
from typing import Protocol, Self

from toio import IndicatorParam, SoundId, ToioCoreCube


class CubeBackend(Protocol):
    async def __aenter__(self) -> Self: ...
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None: ...
    async def move(self, left: int, right: int, duration_ms: int) -> None: ...
    async def stop(self) -> None: ...
    async def set_light(self, r: int, g: int, b: int, duration_ms: int) -> None: ...
    async def play_sound(self, sound_id: int) -> None: ...


class CubeError(Exception):
    """Base error for cube backend operations."""


class CubeNotConnectedError(CubeError):
    """Raised when the cube is not connected."""


class CubeIOError(CubeError):
    """Raised when a backend write operation fails."""


# ----------------------------------------


class BleCubeBackend:
    def __init__(self, cube_name: str | None = None) -> None:
        self._cube_name = cube_name
        self._cube: ToioCoreCube | None = None

    async def __aenter__(self) -> Self:
        cube = ToioCoreCube(name=self._cube_name)
        await cube.__aenter__()
        self._cube = cube
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._cube is not None:
            try:
                await self._cube.__aexit__(exc_type, exc_val, exc_tb)
            finally:
                self._cube = None

    def _require_cube(self) -> ToioCoreCube:
        if self._cube is None:
            raise CubeNotConnectedError("cube is not connected")
        return self._cube

    async def move(self, left: int, right: int, duration_ms: int) -> None:
        await self._require_cube().api.motor.motor_control(left, right, duration_ms)

    async def stop(self) -> None:
        await self._require_cube().api.motor.motor_control(0, 0, 0)

    async def set_light(self, r: int, g: int, b: int, duration_ms: int) -> None:
        param: IndicatorParam = IndicatorParam.from_int(duration_ms, r, g, b)
        await self._require_cube().api.indicator.turn_on(param)

    async def play_sound(self, sound_id: int) -> None:
        await self._require_cube().api.sound.play_sound_effect(SoundId(sound_id), 255)
