from collections.abc import Callable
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
        self, wasm_file: PathLike, entry_point: str | None = None, wasi: bool = True
    ) -> None:
        self._engine = _obtain_engine()
        self._module = wasmtime.Module.from_file(self._engine, wasm_file)
        self.wasi = wasi
        if entry_point is None:
            if self.wasi:
                entry_point = "_start"
            else:
                entry_point = "run"
        self.entry_point = entry_point

    def setup_wasi(self, store: wasmtime.Store, linker: wasmtime.Linker) -> None:
        linker.define_wasi()
        wasi = wasmtime.WasiConfig()
        wasi.inherit_stdout()
        wasi.inherit_stderr()
        store.set_wasi(wasi)

    def run(
        self, register_imports: Callable[[wasmtime.Linker], None] | None = None
    ) -> int:
        store = wasmtime.Store(self._engine)
        linker = wasmtime.Linker(self._engine)

        if self.wasi:
            self.setup_wasi(store, linker)
        if register_imports:
            register_imports(linker)

        instance = linker.instantiate(store, self._module)
        entry = instance.exports(store)[self.entry_point]

        if not isinstance(entry, wasmtime.Func):
            raise TypeError(f"{self.entry_point} is not a function")
        try:
            return cast(int, entry(store))
        except wasmtime.ExitTrap as exc:
            return exc.code
