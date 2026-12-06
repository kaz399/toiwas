# toiwas 設計

本書は、現在実装されている toiwas の設計を説明する。[初期設計](initial_design_by_chatgpt.md)をもとに、
実装が初期設計に沿っている点、異なる点、未解決の点を記録する。
ゲスト ABI は [abi/specification_ja.md](../abi/specification_ja.md) で別途定義する。

## 1. 目的

toiwas は、さまざまな言語で記述して WebAssembly にコンパイルしたプログラムを、共通の Python ホスト上で実行し、
toio コア キューブを制御する。各ゲスト言語に BLE 通信を実装するのではなく、ホストが言語非依存の小さな
インポートインターフェースを提供する。これにより、同じキューブ操作を各言語・ツールチェーンでどう記述できるかを比較できる。

本プロジェクトは PoC である。実行効率や網羅性よりも、実装の容易さ、多言語対応、保守性を優先する。

### 設計方針

- ゲストは、ホスト関数の呼び出しと待機を用いた通常の逐次実行型プログラムとする。
- BLE 通信はすべてホストの単一の asyncio イベントループで行う。
- Wasm ランタイムの API はホスト側だけで使用し、ゲスト ABI をランタイムから独立させる。
- 実機なしでもホストとゲストの連携を検証できるようにする。

## 2. 技術選定

| 対象 | 採用 |
| --- | --- |
| ホスト言語 | Python 3.10 以上（開発は 3.14） |
| Wasm ランタイム | Wasmtime / wasmtime-py |
| キューブ制御 | toio.py-fork（`ToioCoreCube`） |
| 並行処理 | asyncio。Wasm は `asyncio.to_thread()` でワーカースレッドで実行する |
| ゲスト形式 | Core Wasm。必要に応じて WASI Preview 1 の command |
| ゲストインターフェース | `i32` 引数を用いる独自の `toio` インポートモジュール |
| ログ | `logging` と `rich.logging.RichHandler` |
| ツールのバージョン管理・タスク | mise |
| Python の依存関係 | uv |
| テスト・静的解析 | pytest / pytest-asyncio / Ruff |

## 3. アーキテクチャ

```mermaid
flowchart TD
    A[ゲストのソース: WAT / C / Rust / Zig / AssemblyScript / Go / MoonBit / Lisp] --> B[Wasm モジュール]
    B --> C[WasmRuntime: ワーカースレッド]
    C -->|toio インポート| D[ToioHostFunctions]
    D -->|run_coroutine_threadsafe| E[asyncio イベントループ]
    E --> F{CubeBackend}
    F --> G[BleCubeBackend: toio.py-fork / Bleak]
    F --> H[SimulatorCubeBackend: ログ出力のみ]
    G <-->|BLE| I[toio コア キューブ]
```

### 3.1 構成要素

| モジュール | 役割 |
| --- | --- |
| `src/toiwas/cli.py` | 引数の解析、ログの設定、バックエンドの選択、ゲストの実行 |
| `src/toiwas/runtime.py` | Wasmtime 固有の処理。Engine、モジュールの読み込み、WASI の設定、Linker、エントリポイントの呼び出し |
| `src/toiwas/host_functions.py` | `toio` インポートの定義、引数の検証、バックエンドの結果から ABI の結果コードへの変換 |
| `src/toiwas/backends/base.py` | `CubeBackend` プロトコルとバックエンドの例外型 |
| `src/toiwas/backends/ble.py` | `ToioCoreCube` を用いた実機用バックエンド |
| `src/toiwas/backends/simulator.py` | 命令を送信せずログに出力するバックエンド |

初期設計ではキューブを扱う層を `cube_manager.py` としていた。実機とシミュレータが同じプロトコルを実装し、
ホスト関数がどちらを使っているかを意識しなくて済むよう、`backends` パッケージとした。

### 3.2 実行モデル

1. `cli.main` がバックエンドを生成し、`asyncio.run(run_guest(...))` を呼ぶ。
2. `run_guest` はバックエンドを非同期コンテキストマネージャとして開始する。BLE の場合はここでキューブに接続する。
3. `WasmRuntime.run` を `asyncio.to_thread()` でワーカースレッドで実行する。`Store` と `Linker` を作成し、
   必要に応じて WASI を設定したうえで、同じ Linker に `ToioHostFunctions.register` が `toio` インポートを定義する。
4. ゲストがホスト関数を呼ぶと、ホスト関数はバックエンドのコルーチンを `asyncio.run_coroutine_threadsafe()` で
   イベントループに投入し、完了またはタイムアウト（既定 5 秒）までワーカースレッドで待つ。
5. エントリポイントが戻るかトラップすると、`run_guest` は `backend.stop()` を呼んでからバックエンドのコンテキストを抜け、接続を解放する。

`future.result()` はワーカースレッドからのみ呼び、イベントループのスレッドでは呼ばない。ゲストが I/O を待つ間は
ワーカースレッドを占有するが、1 プロセス 1 ゲストであるため許容する。

```python
# Simplified from host_functions.py
def _submit(self, coro):
    future = asyncio.run_coroutine_threadsafe(coro, self._loop)
    try:
        future.result(timeout=self._timeout)
    except TimeoutError:
        future.cancel()
        return AbiResult.TIMEOUT
    except CubeNotConnectedError:
        return AbiResult.NOT_CONNECTED
    except CubeIOError:
        return AbiResult.IO_ERROR
    return AbiResult.OK
```

### 3.3 エントリポイントと WASI

| 形式 | CLI オプション | エントリポイント | Linker の設定 |
| --- | --- | --- | --- |
| スタンドアロンの Core Wasm | 既定 | `run` | `toio` インポートのみ |
| WASI Preview 1 の command | `--wasi` | `_start` | 標準出力・標準エラー出力を引き継いだ WASI インポートと、`toio` インポート |

ほとんどのサンプルがスタンドアロンのモジュールであるため、CLI では WASI を既定で無効にしている。
`WasmRuntime` 自体は `wasi=True` を既定とし、エントリポイント名を明示的に指定することもできる。

終了コードはエントリポイントの結果から決まる。

- `run` が `i32` を返す場合、その値をプロセスの終了コードとする。現在のスタンドアロンのサンプルはすべて
  `run: () -> i32` を公開し、キューブ操作が失敗すると `1` を返す。
- エントリポイントが値を返さない場合、終了コードは `0` とする。
- WASI の `proc_exit(code)` は `wasmtime.ExitTrap` として捕捉し、`code` を終了コードとする。

## 4. ゲスト ABI

ABI は [abi/specification_ja.md](../abi/specification_ja.md)（草案 0.1）で定義している。実装済みのインポートは次のとおり。

| インポート | シグネチャ | バックエンドの処理 |
| --- | --- | --- |
| `toio.move` | `(i32, i32, i32) -> i32` | `move(left, right, duration_ms)` |
| `toio.stop` | `() -> i32` | `stop()` |
| `toio.sleep_ms` | `(i32) -> ()` | イベントループ上の `asyncio.sleep()`。キューブとの I/O は行わない |
| `toio.set_light` | `(i32, i32, i32, i32) -> i32` | `set_light(r, g, b, duration_ms)` |
| `toio.play_sound` | `(i32) -> i32` | 音量 255 で `play_sound(sound_id)` |

初期設計では、最初に `move`、`stop`、`sleep_ms` だけを実装する予定だった。すべてのサンプルが結果を目で確認できるよう
LED を使うため、`set_light` と `play_sound` を追加した。センサー系（`get_x`、`get_y`、`get_angle`、`get_button`、
`get_battery`）と移動系（`move_to`、`turn`）のインポートは未実装である。

引数の検証は命令を投入する前に `ToioHostFunctions` で行う。そのため、BLE バックエンドとシミュレータは同じ検証と
結果コードを共有する。バックエンドは `CubeNotConnectedError` または `CubeIOError` を送出し、ホストはそれぞれ
`NOT_CONNECTED` と `IO_ERROR` に変換する。

## 5. バックエンド

`CubeBackend` は `__aenter__`、`__aexit__`、`move`、`stop`、`set_light`、`play_sound` を持つ `typing.Protocol` である。

- **`BleCubeBackend`**: 開始時に `ToioCoreCube(name=...)` で接続し、終了時に切断する。`--cube NAME` の名前は
  toio.py-fork にそのまま渡し、指定しない場合は toio.py-fork がキューブを選ぶ。接続前に操作を呼ぶと
  `CubeNotConnectedError` を送出する。
- **`SimulatorCubeBackend`**: どこにも接続せず、各命令を INFO レベルでログに出力する。位置、時間経過、LED の状態はモデル化しない。

CLI では `--simulate` でシミュレータを選ぶ。`--simulate` と `--cube` は同時に指定できない。

## 6. コマンドラインインターフェース

```sh
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm             # real cube
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm --simulate  # simulator
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm --cube NAME # select a cube
uv run toiwas build/go/main.wasm --wasi                                       # WASI command
```

| オプション | 意味 |
| --- | --- |
| `--wasi` / `--no-wasi` | WASI Preview 1 を有効にして `_start` を呼ぶ（既定は無効で、`run` を呼ぶ） |
| `-s`, `--simulate` | シミュレータのバックエンドを使う |
| `-c`, `--cube NAME` | 名前でキューブを選ぶ |
| `-v`, `--verbose` | `toiwas` のログを DEBUG レベルで出力する。ホスト関数の呼び出しもすべて出力する |

`toiwas` と `python -m toiwas` は同じ引数を受け付ける。

## 7. リポジトリ構成

```text
toiwas/
├── README.md, README_ja.md
├── mise.toml                 # Python and uv
├── pyproject.toml, uv.lock
├── abi/
│   ├── specification.md      # Guest ABI (English)
│   └── specification_ja.md   # Guest ABI (Japanese)
├── docs/
│   ├── design.md             # This document
│   └── initial_design_by_chatgpt.md
├── src/toiwas/
│   ├── cli.py, __main__.py
│   ├── runtime.py
│   ├── host_functions.py
│   └── backends/             # base.py, ble.py, simulator.py
├── examples/
│   ├── mise.toml             # Example toolchains and tasks
│   ├── wat/  c/  rust/  zig/  assemblyscript/  go/  moonbit/  lisp/
├── tests/                    # test_runtime.py, test_backend.py
└── build/                    # Build output and MoonBit toolchain, untracked
```

共通の `abi/toio.h` は用意していない。各サンプルがそれぞれの言語でインポートを宣言する（例: `examples/c/toio.h`）。
言語別の SDK も提供していない。

## 8. サンプルとツールチェーン

どのサンプルも同じ処理を行う。LED を緑に点灯し、その場で 700 ms 回転し、2 秒待ってから LED を消灯する。

| 言語 | ツールチェーン | ターゲット | エントリポイント |
| --- | --- | --- | --- |
| WAT | wabt の `wat2wasm` | Core Wasm | `run` |
| C | wasi-sdk の Clang | `wasm32`（libc なし） | `run` |
| Rust | rustc / Cargo | `wasm32-unknown-unknown` | `run` |
| Zig | Zig | `wasm32-freestanding` | `run` |
| AssemblyScript | `asc`（npm） | Core Wasm、stub ランタイム | `run` |
| Go | Go | `GOOS=wasip1 GOARCH=wasm` | `_start`（WASI） |
| MoonBit | `moon` | `wasm` | `run` |
| Lisp | rontolisp | Core Wasm、WASI なし | `run` |

初期設計では、C は WASI SDK、Rust は `wasm32-wasip1`、Go は TinyGo を想定していた。実装では、ほとんどのゲストが
WASI のインポートを必要としないよう、言語が許す限りスタンドアロンの `run` モジュールとした。Go は標準コンパイラを
使っており、標準コンパイラは WASI の command しか生成できない。MoonBit と Lisp は当初の計画にはなかったが追加した。

### 8.1 ツールチェーンの管理

ルートの `mise.toml` はホスト用の Python と uv を管理する。ゲスト用のツールチェーンは `examples/mise.toml` で
別に管理し、ホストだけを開発する人がインストールしなくて済むようにしている。

- mise のバックエンドがあるツールチェーンは `[tools]` でバージョンを固定する。
- rontolisp は mise の `http` バックエンドで GitHub のリリースからインストールする。リリースは中身が更新され続ける
  `0.1.0-SNAPSHOT` タグを使っている。
- MoonBit には mise のバックエンドがない。`setup:moonbit` タスクが最新の公式ツールチェーンを
  `build/toolchains/moonbit` にダウンロードし、Wasm 用のコアライブラリをビルドする。`--force` で入れ直せる。
- AssemblyScript のコンパイラは npm の依存関係で、`setup:assemblyscript` がインストールする。
  `node_modules` が最新ならスキップする。

MoonBit と rontolisp は、インストールされるバージョンを保証しない。PoC であるため、バージョンを強制する代わりに
動作を確認したバージョンを README に記録する。

### 8.2 タスク

| タスク | 用途 |
| --- | --- |
| `build:<言語>` | 1 つのサンプルを `build/<言語>/` にビルドする |
| `build` | すべてのサンプルをビルドする |
| `example <言語> [-s] [-c NAME] [-v]` | 1 つのサンプルをビルドして実行する。既定は実機で、`-s` でシミュレータ |
| `setup:moonbit [--force]` | MoonBit をインストールする。`build:moonbit` の依存タスク |
| `setup:assemblyscript` | `npm ci` を実行する。`build:assemblyscript` の依存タスク |

ビルドタスクはすべてリポジトリのルートで実行する。初期設計にあったホスト用のタスク（`setup`、`test`、`lint`、
`format`）は定義していないため、`uv sync`、`uv run pytest`、`uv run ruff` を直接使う。

## 9. テスト

すべてのテストは実機なしで実行できる。

- `tests/test_runtime.py`: 小さな WAT モジュールを `WasmRuntime` で実行し、エントリポイントの選択、WASI の終了コード、
  独自インポートの登録、エラーケースを確認する。
- `tests/test_backend.py`: `ToioCoreCube` をモックにして `BleCubeBackend` が toio.py-fork を正しく呼ぶこと、
  シミュレータが命令をログに出力することを確認する。

`ToioHostFunctions` の引数検証と結果コードの変換には、まだ直接のテストがない。サンプルは `--simulate` で手動で確認している。

## 10. 未解決の差分

次の点は ABI の草案または初期設計と異なっており、今後解決する。

| 項目 | 現在の挙動 | 仕様または計画上の挙動 |
| --- | --- | --- |
| 時間の検証 | `move` と `set_light` は `int(duration_ms / 10)` で範囲を確認するため、10 の倍数でない値（`11` や `2559` など）も受け付け、キューブ側で切り捨てられる | 10 の倍数でない値を拒否する |
| `sleep_ms` | 負の値は `0` として扱い、待機は中断できない | 負の値でトラップし、ホストが待機を中断できる |
| `STOPPING`（`-5`） | 定義しているが返すことはない | 停止処理の開始後は命令を拒否する |
| `run` のシグネチャ | サンプルは `run: () -> i32` を公開し、ホストは結果を終了コードとして使う | ABI 草案は `run: () -> ()` と定義する |
| start セクション | 確認していない | Core Wasm の start セクションを持つモジュールを拒否する |
| 実行制限 | Fuel や Epoch Interruption を使っておらず、ホスト関数を呼ばない無限ループを止められない | Fuel または Epoch Interruption を使う |
| 停止処理 | ゲストの終了後に `stop()` を試みる。中断時に未完了の書き込みをキャンセルしない | 新しい命令を止め、未完了の書き込みを解決してからモーターを停止する |
| 接続失敗 | キューブが見つからないと `ToioCoreCube` が `AssertionError` を送出する | 分かりやすい接続エラーを報告する |
| Python 3.10 | `typing.Self` と、`concurrent.futures` のタイムアウトを組み込みの `TimeoutError` で捕捉する処理は Python 3.11 以降が必要 | `requires-python = ">=3.10"` |
| センサー | 通知の購読も状態のキャッシュもない | 通知から座標、角度、ボタン、バッテリーをキャッシュする |

## 11. 今後の課題

初期設計にある次の項目は、引き続き今後の課題とする。

- 1 プロセスで複数のゲストを実行し、ゲストごとに 1 台のキューブを割り当てる。
- WebAssembly Component Model と WIT による、より豊かな型の扱い。
- 各サンプル言語でコンパイルしたゲストによる ABI 適合テスト。
- バージョンを固定したツールによる CI。
