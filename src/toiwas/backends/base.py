from types import TracebackType
from typing import Protocol, Self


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


