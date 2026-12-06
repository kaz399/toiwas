import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from toio import IndicatorParam, SoundId

from toiwas.backends import BleCubeBackend, CubeNotConnectedError, SimulatorCubeBackend


def _make_mock_cube() -> MagicMock:
    # 実機接続なしで ToioCoreCube の呼び出しを検証するためのモックを作成する
    cube = MagicMock()
    cube.__aenter__ = AsyncMock(return_value=cube)
    cube.__aexit__ = AsyncMock(return_value=None)
    cube.api.motor.motor_control = AsyncMock(return_value=None)
    cube.api.indicator.turn_on = AsyncMock(return_value=None)
    cube.api.sound.play_sound_effect = AsyncMock(return_value=None)
    return cube


class TestBleCubeBackend:
    @pytest.mark.asyncio
    async def test_operations_before_connect_raise_not_connected(self):
        # 未接続状態で各操作を呼び出すと CubeNotConnectedError となることを確認する
        backend = BleCubeBackend(cube_name="toio-001")

        with pytest.raises(CubeNotConnectedError):
            await backend.move(50, 50, 100)
        with pytest.raises(CubeNotConnectedError):
            await backend.stop()
        with pytest.raises(CubeNotConnectedError):
            await backend.set_light(255, 0, 0, 100)
        with pytest.raises(CubeNotConnectedError):
            await backend.play_sound(0)

    @pytest.mark.asyncio
    async def test_context_manager_connects_and_disconnects(self):
        # async with で ToioCoreCube に接続・切断され、抜けた後は未接続状態に戻ることを確認する
        cube = _make_mock_cube()
        mock_cube_cls = MagicMock(return_value=cube)

        with patch("toiwas.backends.ble.ToioCoreCube", mock_cube_cls):
            backend = BleCubeBackend(cube_name="toio-test")
            async with backend as entered:
                assert entered is backend

        mock_cube_cls.assert_called_once_with(name="toio-test")
        cube.__aenter__.assert_awaited_once()
        cube.__aexit__.assert_awaited_once()

        with pytest.raises(CubeNotConnectedError):
            await backend.stop()

    @pytest.mark.asyncio
    async def test_enter_failure_leaves_backend_disconnected(self):
        # 接続 (__aenter__) に失敗した場合、未接続状態のまま保たれることを確認する
        cube = _make_mock_cube()
        cube.__aenter__ = AsyncMock(side_effect=RuntimeError("connection failed"))
        mock_cube_cls = MagicMock(return_value=cube)

        with patch("toiwas.backends.ble.ToioCoreCube", mock_cube_cls):
            backend = BleCubeBackend()
            with pytest.raises(RuntimeError, match="connection failed"):
                await backend.__aenter__()

        with pytest.raises(CubeNotConnectedError):
            await backend.stop()

    @pytest.mark.asyncio
    async def test_exit_failure_still_clears_cube_reference(self):
        # 切断 (__aexit__) で例外が発生しても内部のキューブ参照がクリアされることを確認する
        cube = _make_mock_cube()
        cube.__aexit__ = AsyncMock(side_effect=RuntimeError("disconnect failed"))
        mock_cube_cls = MagicMock(return_value=cube)

        with patch("toiwas.backends.ble.ToioCoreCube", mock_cube_cls):
            backend = BleCubeBackend()
            with pytest.raises(RuntimeError, match="disconnect failed"):
                async with backend:
                    pass

        with pytest.raises(CubeNotConnectedError):
            await backend.stop()

    @pytest.mark.asyncio
    async def test_move_calls_motor_control(self):
        # move() が motor_control(left, right, duration_ms) を呼び出すことを確認する
        cube = _make_mock_cube()
        mock_cube_cls = MagicMock(return_value=cube)

        with patch("toiwas.backends.ble.ToioCoreCube", mock_cube_cls):
            async with BleCubeBackend() as backend:
                await backend.move(50, -50, 100)

        cube.api.motor.motor_control.assert_awaited_once_with(50, -50, 100)

    @pytest.mark.asyncio
    async def test_stop_calls_motor_control_with_zeros(self):
        # stop() が motor_control(0, 0, 0) を呼び出すことを確認する
        cube = _make_mock_cube()
        mock_cube_cls = MagicMock(return_value=cube)

        with patch("toiwas.backends.ble.ToioCoreCube", mock_cube_cls):
            async with BleCubeBackend() as backend:
                await backend.stop()

        cube.api.motor.motor_control.assert_awaited_once_with(0, 0, 0)

    @pytest.mark.asyncio
    async def test_set_light_calls_indicator_turn_on(self):
        # set_light() が IndicatorParam を生成して indicator.turn_on を呼び出すことを確認する
        cube = _make_mock_cube()
        mock_cube_cls = MagicMock(return_value=cube)
        expected_param = IndicatorParam.from_int(500, 255, 0, 128)

        with patch("toiwas.backends.ble.ToioCoreCube", mock_cube_cls):
            async with BleCubeBackend() as backend:
                await backend.set_light(255, 0, 128, 500)

        cube.api.indicator.turn_on.assert_awaited_once_with(expected_param)

    @pytest.mark.asyncio
    async def test_play_sound_calls_play_sound_effect(self):
        # play_sound() が SoundId と固定音量 255 で play_sound_effect を呼び出すことを確認する
        cube = _make_mock_cube()
        mock_cube_cls = MagicMock(return_value=cube)

        with patch("toiwas.backends.ble.ToioCoreCube", mock_cube_cls):
            async with BleCubeBackend() as backend:
                await backend.play_sound(0)

        cube.api.sound.play_sound_effect.assert_awaited_once_with(SoundId(0), 255)


class TestSimulatorCubeBackend:
    @pytest.mark.asyncio
    async def test_move_logs_command(self, caplog: pytest.LogCaptureFixture):
        caplog.set_level(logging.INFO, logger="toiwas.backends.simulator")
        async with SimulatorCubeBackend() as backend:
            await backend.move(50, -50, 100)

        assert "[move] left:50, right:-50, duration_ms:100" in caplog.text

    @pytest.mark.asyncio
    async def test_stop_logs_command(self, caplog: pytest.LogCaptureFixture):
        caplog.set_level(logging.INFO, logger="toiwas.backends.simulator")
        async with SimulatorCubeBackend() as backend:
            await backend.stop()

        assert "[stop]" in caplog.text
