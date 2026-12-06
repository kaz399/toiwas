# toiwas

An experimental wasm interface for toio core cube using toio.py.

## Examples

Each example turns the LED green, spins the cube in place for 700 ms, waits two
seconds, and turns the LED off. Run the commands from the repository root.

### Example toolchains

`examples/mise.toml` manages the example toolchains for Apple Silicon macOS
and Linux on arm64 or x86-64. The root `mise.toml` manages Python and uv.
The setup was verified with mise 2026.12.2. In Bash or Zsh, run the following
from the repository root to use the toolchains in the current shell.

```sh
mise trust mise.toml
mise trust examples/mise.toml
mise -C examples install
mise -C examples run setup:moonbit
eval "$(mise -C examples env --shell bash)"
```

The Rust setup includes the Wasm target. MoonBit setup downloads the current
official toolchain into `build/toolchains/moonbit`. The rontolisp release uses
a rolling `0.1.0-SNAPSHOT` tag.

### WAT

```sh
mkdir -p build/wat
wat2wasm examples/wat/green_led.wat -o build/wat/main.wasm
uv run toiwas build/wat/main.wasm --simulate
```

### C

Put a WebAssembly-capable Clang and LLD's `wasm-ld` on `PATH`. The C guest
uses the bare `wasm32` target and imports its host functions from `toio`.

```sh
mkdir -p build/c
make -C examples/c TARGET=../../build/c/main.wasm
uv run toiwas build/c/main.wasm --simulate
```

### Rust

Use Rust 1.85 or later. For a standalone Rust installation, add the target with
`rustup target add wasm32-unknown-unknown`.

```sh
cargo build --manifest-path examples/rust/Cargo.toml --release \
  --target wasm32-unknown-unknown --target-dir build/rust
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm --simulate
```

### Zig

Use Zig 0.17.1.

```sh
zig build --build-file examples/zig/build.zig --prefix build/zig \
  --cache-dir build/zig/cache
uv run toiwas build/zig/bin/main.wasm --simulate
```

### AssemblyScript

Use Node.js 20 or later and npm 10 or later.

```sh
npm --prefix examples/assemblyscript ci
npm --prefix examples/assemblyscript run build
uv run toiwas build/assemblyscript/main.wasm --simulate
```

### Go

Use Go 1.21 or later. The guest uses WASI Preview 1 and exports `_start`, so
pass `--wasi` to `toiwas`.

```sh
mkdir -p build/go
GOOS=wasip1 GOARCH=wasm go build -o build/go/main.wasm examples/go/main.go
uv run toiwas build/go/main.wasm --wasi --simulate
```

### MoonBit

Use the [MoonBit toolchain](https://www.moonbitlang.com/download/). This example
was verified with `moon` 0.1.20261126.

```sh
moon -C examples/moonbit build --target wasm --release --target-dir ../../build/moonbit
uv run toiwas build/moonbit/wasm/release/build/moonbit.wasm --simulate
```

### Lisp

Use [rontolisp](https://making.github.io/rontolisp/docs/en/getting-started/build.html).
This example was verified with `0.1.0-SNAPSHOT` (commit `4174594`).

```sh
mkdir -p build/lisp
rontolisp examples/lisp/main.lisp --no-gc --no-wasi -o build/lisp/main.wasm
uv run toiwas build/lisp/main.wasm --simulate
```

