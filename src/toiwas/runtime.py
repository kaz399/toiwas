from os import PathLike
from typing import cast

import wasmtime

_GLOBAL_ENGINE: wasmtime.Engine | None = None


def _obtain_engine() -> wasmtime.Engine:
    global _GLOBAL_ENGINE

    if _GLOBAL_ENGINE is None:
        _GLOBAL_ENGINE = wasmtime.Engine()
    return _GLOBAL_ENGINE


class WasmRuntime:
    def __init__(
        self, wasm_file: PathLike, entry_point: str = "main", wasi: bool = True
    ) -> None:
        self._engine = _obtain_engine()
        self._module = wasmtime.Module.from_file(self._engine, wasm_file)
        self._store = wasmtime.Store(self._engine)
        self._linker = wasmtime.Linker(self._engine)
        self.wasi = wasi
        if self.wasi:
            self.setup_wasi()
        self.entry_point = entry_point

    def setup_wasi(self) -> None:
        self._linker.define_wasi()
        wasi = wasmtime.WasiConfig()
        wasi.inherit_stdout()
        wasi.inherit_stderr()
        self._store.set_wasi(wasi)

    def run(self) -> int:
        self._instance = self._linker.instantiate(self._store, self._module)
        entry = self._instance.exports(self._store)[self.entry_point]
        if not isinstance(entry, wasmtime.Func):
            raise TypeError(f"{self.entry_point} is not a function")
        result: int = cast(int, entry(self._store))
        return result
