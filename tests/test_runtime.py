from pathlib import Path

import pytest
import wasmtime

from toiwas.runtime import WasmRuntime


class TestWasmRuntime:
    WAT_RUN_RETURN_3 = """
(module
  (func (export "run") (result i32)
    i32.const 3
  )
)"""

    WAT_START_RETURN_0 = """
(module
  (func (export "_start") (result i32)
    i32.const 0
  )
)"""

    WAT_CUSTOM_ENTRY = """
(module
  (func (export "custom") (result i32)
    i32.const 7
  )
)"""

    WAT_NON_FUNC_EXPORT = """
(module
  (global (export "run") i32 (i32.const 1))
)"""

    WAT_IMPORT_ADD = """
(module
  (import "toio" "add" (func $add (param i32 i32) (result i32)))
  (func (export "run") (result i32)
    i32.const 20
    i32.const 22
    call $add
  )
)"""

    def test_wrong_path(self, tmp_path: Path):
        # 存在しないファイルを指定した場合に FileNotFoundError となることを確認する
        wasm_file = tmp_path / "notexist.wat"
        with pytest.raises(FileNotFoundError):
            WasmRuntime(wasm_file)

    def test_default_entry_point_for_wasi(self, tmp_path: Path):
        # wasi=True の既定エントリポイントが _start となり実行できることを確認する
        wasm_file = tmp_path / "start.wat"
        wasm_file.write_text(self.WAT_START_RETURN_0, encoding="utf-8")
        runtime = WasmRuntime(wasm_file, wasi=True)
        assert runtime.entry_point == "_start"
        assert runtime.run() == 0

    @pytest.mark.parametrize("status", [0, 7])
    def test_wasi_proc_exit_returns_guest_status(self, tmp_path: Path, status: int):
        wasm_file = tmp_path / "exit.wat"
        wasm_file.write_text(
            f"""
(module
  (import "wasi_snapshot_preview1" "proc_exit" (func $exit (param i32)))
  (memory (export "memory") 1)
  (func (export "_start")
    i32.const {status}
    call $exit
    unreachable
  )
)""",
            encoding="utf-8",
        )

        assert WasmRuntime(wasm_file, wasi=True).run() == status

    def test_default_entry_point_for_standalone(self, tmp_path: Path):
        # wasi=False の既定エントリポイントが run となり実行できることを確認する
        wasm_file = tmp_path / "run.wat"
        wasm_file.write_text(self.WAT_RUN_RETURN_3, encoding="utf-8")
        runtime = WasmRuntime(wasm_file, wasi=False)
        assert runtime.entry_point == "run"
        assert runtime.run() == 3

    def test_explicit_entry_point(self, tmp_path: Path):
        # entry_point を明示指定した場合にその関数が実行されることを確認する
        wasm_file = tmp_path / "custom.wat"
        wasm_file.write_text(self.WAT_CUSTOM_ENTRY, encoding="utf-8")
        runtime = WasmRuntime(wasm_file, entry_point="custom", wasi=False)
        assert runtime.entry_point == "custom"
        assert runtime.run() == 7

    def test_run_with_register_imports(self, tmp_path: Path):
        # register_imports で登録したホスト関数を Wasm 側から呼び出せることを確認する
        wasm_file = tmp_path / "import.wat"
        wasm_file.write_text(self.WAT_IMPORT_ADD, encoding="utf-8")
        runtime = WasmRuntime(wasm_file, wasi=False)

        def register_imports(linker: wasmtime.Linker) -> None:
            i32 = wasmtime.ValType.i32
            linker.define_func(
                "toio",
                "add",
                wasmtime.FuncType([i32(), i32()], [i32()]),
                lambda a, b: a + b,
            )

        assert runtime.run(register_imports=register_imports) == 42

    def test_non_function_entry_point_raises_type_error(self, tmp_path: Path):
        # 関数以外の export をエントリポイントに指定した場合に TypeError となることを確認する
        wasm_file = tmp_path / "non_func.wat"
        wasm_file.write_text(self.WAT_NON_FUNC_EXPORT, encoding="utf-8")
        runtime = WasmRuntime(wasm_file, wasi=False)
        with pytest.raises(TypeError, match="run is not a function"):
            runtime.run()

    def test_run_can_be_called_multiple_times(self, tmp_path: Path):
        # 同じ WasmRuntime インスタンスに対して run() を複数回呼び出せることを確認する
        wasm_file = tmp_path / "run.wat"
        wasm_file.write_text(self.WAT_RUN_RETURN_3, encoding="utf-8")
        runtime = WasmRuntime(wasm_file, wasi=False)
        assert runtime.run() == 3
        assert runtime.run() == 3
