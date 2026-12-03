from pathlib import Path

import pytest

from toiwas.runtime import WasmRuntime


class TestRunTime:
    WAT_MAIN_RETURN_3 = """
(module
  (func (export "main") (result i32)
    i32.const 3
  )
)"""

    def test_wrong_path(self, tmp_path: Path):
        wasm_file = tmp_path / "notexist.wat"
        with pytest.raises(FileNotFoundError):
            WasmRuntime(wasm_file)

    def test_main(self, tmp_path: Path):
        wasm_file = tmp_path / "main.wat"
        wasm_file.write_text(TestRunTime.WAT_MAIN_RETURN_3, encoding="utf-8")
        runtime = WasmRuntime(wasm_file)
        result = runtime.run()
        assert result == 3
