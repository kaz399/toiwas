import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import wasmtime

from toiwas.cube_manager import CubeRuntime


def _make_mock_cube() -> MagicMock:
    # 実機接続なしで motor_control の呼び出しを検証するためのモックキューブを作成する
    cube = MagicMock()
    cube.api.motor.motor_control = AsyncMock(return_value=None)
    return cube


def _make_mock_cube_cls(cube: MagicMock) -> MagicMock:
    # `async with AsyncSimpleCube(name=...) as cube:` を再現するコンテキストマネージャのモックを作成する
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=cube)
    cm.__aexit__ = AsyncMock(return_value=None)
    return MagicMock(return_value=cm)


class TestCubeRuntime:
    # 外部関数を import せず、固定値 42 を返す最小の WAT
    WAT_MAIN_RETURN_42 = """
(module
  (func (export "main") (result i32)
    i32.const 42
  )
)"""

    # env.move と env.sleep_ms を import して順に呼び出す WAT
    WAT_CALL_MOVE_AND_SLEEP = """
(module
  (import "env" "move" (func $move (param i32 i32 i32)))
  (import "env" "sleep_ms" (func $sleep_ms (param i32)))
  (func (export "main") (result i32)
    i32.const 50
    i32.const -50
    i32.const 100
    call $move
    i32.const 250
    call $sleep_ms
    i32.const 0
  )
)"""

    def test_init_stores_attributes(self, tmp_path: Path):
        # コンストラクタに渡した各種設定値が属性として保持されることを確認する
        wasm_file = tmp_path / "main.wat"
        wasm_file.write_text(self.WAT_MAIN_RETURN_42, encoding="utf-8")

        runtime = CubeRuntime(
            wasm_file, entry_point="main", wasi=False, cube_name="toio-001"
        )

        assert runtime.entry_point == "main"
        assert runtime.wasi is False
        assert runtime.cube_name == "toio-001"

    def test_init_wrong_path(self, tmp_path: Path):
        # 存在しないファイルを指定した場合に FileNotFoundError となることを確認する
        wasm_file = tmp_path / "notexist.wat"

        with pytest.raises(FileNotFoundError):
            CubeRuntime(wasm_file)

    @pytest.mark.asyncio
    async def test_register_move_calls_motor_control(self, tmp_path: Path):
        # register_move で登録した env.move がイベントループ経由で motor_control を呼ぶことを確認する
        wasm_file = tmp_path / "main.wat"
        wasm_file.write_text(self.WAT_MAIN_RETURN_42, encoding="utf-8")
        runtime = CubeRuntime(wasm_file, wasi=False)
        runtime.loop = asyncio.get_running_loop()
        cube = _make_mock_cube()

        runtime.register_move(cube)
        move_func = runtime._linker.get(runtime._store, "env", "move")
        assert isinstance(move_func, wasmtime.Func)

        # run_coroutine_threadsafe + future.result() は同一スレッドだとデッドロックするため別スレッドで実行する
        await asyncio.to_thread(move_func, runtime._store, 30, -30, 500)

        cube.api.motor.motor_control.assert_awaited_once_with(30, -30, 500)

    @pytest.mark.asyncio
    async def test_register_sleep_ms_calls_asyncio_sleep(self, tmp_path: Path):
        # register_sleep_ms で登録した env.sleep_ms がミリ秒を秒に変換して asyncio.sleep を呼ぶことを確認する
        wasm_file = tmp_path / "main.wat"
        wasm_file.write_text(self.WAT_MAIN_RETURN_42, encoding="utf-8")
        runtime = CubeRuntime(wasm_file, wasi=False)
        runtime.loop = asyncio.get_running_loop()
        cube = _make_mock_cube()

        runtime.register_sleep_ms(cube)
        sleep_func = runtime._linker.get(runtime._store, "env", "sleep_ms")
        assert isinstance(sleep_func, wasmtime.Func)

        # 実際の待機時間を発生させないよう asyncio.sleep をモック化して引数のみ検証する
        with patch("toiwas.cube_manager.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            await asyncio.to_thread(sleep_func, runtime._store, 250)

        mock_sleep.assert_awaited_once_with(0.25)

    def test_setup_cube_functions_registers_move_and_sleep(self, tmp_path: Path):
        # setup_cube_functions により env.move と env.sleep_ms の両方が Linker に登録されることを確認する
        wasm_file = tmp_path / "main.wat"
        wasm_file.write_text(self.WAT_MAIN_RETURN_42, encoding="utf-8")
        runtime = CubeRuntime(wasm_file, wasi=False)
        cube = _make_mock_cube()

        runtime.setup_cube_functions(cube)

        assert isinstance(
            runtime._linker.get(runtime._store, "env", "move"), wasmtime.Func
        )
        assert isinstance(
            runtime._linker.get(runtime._store, "env", "sleep_ms"), wasmtime.Func
        )

    @pytest.mark.asyncio
    async def test_main_returns_wasm_result(self, tmp_path: Path):
        # main() が AsyncSimpleCube をコンテキストマネージャとして開閉し、WASM の戻り値を返すことを確認する
        wasm_file = tmp_path / "main.wat"
        wasm_file.write_text(self.WAT_MAIN_RETURN_42, encoding="utf-8")
        runtime = CubeRuntime(wasm_file, wasi=False, cube_name="toio-test")
        cube = _make_mock_cube()
        mock_cube_cls = _make_mock_cube_cls(cube)

        with patch("toiwas.cube_manager.AsyncSimpleCube", mock_cube_cls):
            result = await runtime.main()

        assert result == 42
        mock_cube_cls.assert_called_once_with(name="toio-test")
        mock_cube_cls.return_value.__aenter__.assert_awaited_once()
        mock_cube_cls.return_value.__aexit__.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_main_with_imported_cube_functions(self, tmp_path: Path):
        # main() 経由で WASM から env.move / env.sleep_ms を呼び出せることを結合的に確認する
        wasm_file = tmp_path / "move.wat"
        wasm_file.write_text(self.WAT_CALL_MOVE_AND_SLEEP, encoding="utf-8")
        cube = _make_mock_cube()
        mock_cube_cls = _make_mock_cube_cls(cube)

        with (
            patch("toiwas.cube_manager.AsyncSimpleCube", mock_cube_cls),
            patch("toiwas.cube_manager.asyncio.sleep", new_callable=AsyncMock) as mock_sleep,
        ):
            runtime = CubeRuntime(wasm_file, wasi=False)
            result = await runtime.main()

        assert result == 0
        cube.api.motor.motor_control.assert_awaited_once_with(50, -50, 100)
        mock_sleep.assert_awaited_once_with(0.25)
