from types import TracebackType
from typing import Self


class SimulatorCubeBackend:
    def __init__(self) -> None:
        pass

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        pass

    async def move(self, left: int, right: int, duration_ms: int) -> None:
        print(f"[move] left:{left}, right:{right}, duration_ms:{duration_ms}")

    async def stop(self) -> None:
        print("[stop]")

    async def set_light(self, r: int, g: int, b: int, duration_ms: int) -> None:
        print(f"[set_light] duration_ms:{duration_ms}, r:{r}, g:{g}, b:{b}")

    async def play_sound(self, sound_id: int) -> None:
        print(f"[play_sound] sound_id:{sound_id}")
