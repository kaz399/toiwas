import logging
from types import TracebackType
from typing import Self

logger = logging.getLogger(__name__)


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
        logger.info(
            "[move] left:%d, right:%d, duration_ms:%d", left, right, duration_ms
        )

    async def stop(self) -> None:
        logger.info("[stop]")

    async def set_light(self, r: int, g: int, b: int, duration_ms: int) -> None:
        logger.info(
            "[set_light] duration_ms:%d, r:%d, g:%d, b:%d", duration_ms, r, g, b
        )

    async def play_sound(self, sound_id: int) -> None:
        logger.info("[play_sound] sound_id:%d", sound_id)
