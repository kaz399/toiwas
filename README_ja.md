# toiwas

[English](README.md)

toio.py を使って toio コアキューブを WebAssembly から操作する、実験的なインターフェースです。

## サンプル

どのサンプルも、LED を緑に点灯し、キューブをその場で 700 ms 回転させ、2 秒待ってから
LED を消灯します。コマンドはすべてリポジトリのルートで実行してください。

### サンプル用のツールチェーン

`examples/mise.toml` で、Apple Silicon の macOS と arm64・x86-64 の Linux 向けに
サンプル用のツールチェーンを管理しています。Python と uv はルートの `mise.toml` で管理しています。
mise 2026.12.2 で動作を確認しています。

```sh
mise trust mise.toml
mise trust examples/mise.toml
mise -C examples install
```

Rust には Wasm ターゲットも含まれ、C のサンプルでは wasi-sdk の Clang を使います。
rontolisp のリリースは、中身が更新され続ける `0.1.0-SNAPSHOT` タグを使っています。
MoonBit と AssemblyScript のコンパイラは、それぞれのサンプルを初めてビルドするときに
インストールされます。MoonBit は、その時点の公式ツールチェーンを `build/toolchains/moonbit` に
ダウンロードします。入れ直すときは `mise -C examples run setup:moonbit --force` を実行してください。

### mise タスクでサンプルを実行する

`example` タスクは、サンプルをビルドして実機のキューブで実行します。
`--simulate` を付けると、代わりにキューブシミュレータで実行します。

```sh
mise -C examples run example rust                # real cube
mise -C examples run example rust --simulate     # simulator
mise -C examples run example rust --cube NAME    # select a cube by name
```

言語には `wat`、`c`、`rust`、`zig`、`assemblyscript`、`go`、`moonbit`、`lisp` のいずれかを
指定します。実行せずにビルドだけするときは `build:<言語>` を、全サンプルをビルドするときは
`build` を使います。タスクの一覧は `mise -C examples tasks` で確認できます。

```sh
mise -C examples run build:rust
mise -C examples run build
```

以下の各節には、タスクの中で実行しているコマンドを載せています。これらを直接実行するときは、
先に Bash または Zsh の現在のシェルにツールチェーンを読み込んでください。

```sh
mise -C examples run setup:moonbit
eval "$(mise -C examples env --shell bash)"
```

### WAT

```sh
mkdir -p build/wat
wat2wasm examples/wat/green_led.wat -o build/wat/main.wasm
uv run toiwas build/wat/main.wasm --simulate
```

### C

mise では [wasi-sdk](https://github.com/WebAssembly/wasi-sdk) 34 を導入します。
mise を使わない場合は、WebAssembly に対応した Clang と LLD の `wasm-ld` を `PATH` に通してください。
Apple Clang は Wasm をターゲットにできません。C のゲストは素の `wasm32` ターゲットを使い、
ホスト関数を `toio` モジュールからインポートします。

```sh
mkdir -p build/c
make -C examples/c TARGET=../../build/c/main.wasm
uv run toiwas build/c/main.wasm --simulate
```

### Rust

Rust 1.85 以降を使ってください。mise を使わずに Rust をインストールした場合は、
`rustup target add wasm32-unknown-unknown` でターゲットを追加してください。

```sh
cargo build --manifest-path examples/rust/Cargo.toml --release \
  --target wasm32-unknown-unknown --target-dir build/rust
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm --simulate
```

### Zig

Zig 0.17.1 を使ってください。

```sh
zig build --build-file examples/zig/build.zig --prefix build/zig \
  --cache-dir build/zig/cache
uv run toiwas build/zig/bin/main.wasm --simulate
```

### AssemblyScript

Node.js 20 以降と npm 10 以降を使ってください。

```sh
npm --prefix examples/assemblyscript ci
npm --prefix examples/assemblyscript run build
uv run toiwas build/assemblyscript/main.wasm --simulate
```

### Go

Go 1.21 以降を使ってください。ゲストは WASI Preview 1 を使い `_start` をエクスポートするため、
`toiwas` に `--wasi` を指定します。

```sh
mkdir -p build/go
GOOS=wasip1 GOARCH=wasm go build -o build/go/main.wasm examples/go/main.go
uv run toiwas build/go/main.wasm --wasi --simulate
```

### MoonBit

[MoonBit ツールチェーン](https://www.moonbitlang.com/download/)を使ってください。
`moon` 0.1.20261126 で動作を確認しています。

```sh
moon -C examples/moonbit build --target wasm --release --target-dir ../../build/moonbit
uv run toiwas build/moonbit/wasm/release/build/moonbit.wasm --simulate
```

### Lisp

[rontolisp](https://making.github.io/rontolisp/docs/en/getting-started/build.html) を使ってください。
`0.1.0-SNAPSHOT`（commit `4174594`）で動作を確認しています。

```sh
mkdir -p build/lisp
rontolisp examples/lisp/main.lisp --no-gc --no-wasi -o build/lisp/main.wasm
uv run toiwas build/lisp/main.wasm --simulate
```
