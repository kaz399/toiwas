# toiwas 設計

本書は、現在実装されている toiwas の設計を説明します。[初期設計](initial_design_by_chatgpt.md)をもとに、
実装が初期設計に沿っている点、異なる点、未解決の点を記録します。
ゲスト ABI は [abi/specification_ja.md](../abi/specification_ja.md) で別途定義します。

## 1. 目的

toiwas は、さまざまな言語で記述して WebAssembly にコンパイルしたプログラムを、共通の Python ホスト上で実行し、
toio コア キューブを制御します。各ゲスト言語に BLE 通信を実装するのではなく、ホストが言語非依存の小さな
インポートインターフェースを提供します。これにより、同じキューブ操作を各言語・ツールチェーンでどう記述できるかを比較できます。

本プロジェクトは PoC です。実行効率や網羅性よりも、実装の容易さ、多言語対応、保守性を優先します。

### 設計方針

- ゲストは、ホスト関数の呼び出しと待機を用いた通常の逐次実行型プログラムとします。
- BLE 通信はすべてホストの単一の asyncio イベントループで行います。
- Wasm ランタイムの API はホスト側だけで使用し、ゲスト ABI をランタイムから独立させます。
- 実機なしでもホストとゲストの連携を検証できるようにします。

## 2. 技術選定

| 対象 | 採用 |
| --- | --- |
| ホスト言語 | Python 3.10 以上（開発は 3.14） |
| Wasm ランタイム | Wasmtime / wasmtime-py |
| キューブ制御 | toio.py-fork（`ToioCoreCube`） |
| 並行処理 | asyncio。Wasm は `asyncio.to_thread()` を使ってワーカースレッドで実行します。 |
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

初期設計ではキューブを扱う層を `cube_manager.py` としていました。実機とシミュレータが同じプロトコルを実装し、
ホスト関数がどちらを使っているかを意識しなくて済むよう、`backends` パッケージとしました。

### 3.2 実行モデル

1. `cli.main` がバックエンドを生成し、`asyncio.run(run_guest(...))` を呼びます。
2. `run_guest` はバックエンドを非同期コンテキストマネージャとして開始します。BLE の場合はここでキューブに接続します。
3. `run_guest` は `asyncio.to_thread()` を使って `WasmRuntime.run` をワーカースレッドで実行します。
   `WasmRuntime.run` は `Store` と `Linker` を作成し、必要に応じて WASI を設定します。
   その後、`ToioHostFunctions.register` が同じ `Linker` に `toio` インポートを定義します。
4. ゲストがホスト関数を呼ぶと、ホスト関数はバックエンドのコルーチンを `asyncio.run_coroutine_threadsafe()` で
   イベントループに投入し、完了またはタイムアウト（既定 5 秒）までワーカースレッドで待ちます。
5. エントリポイントが戻るかトラップすると、`run_guest` は `backend.stop()` を呼んでからバックエンドのコンテキストを抜け、接続を解放します。

`future.result()` はワーカースレッドからのみ呼び、イベントループのスレッドでは呼びません。ゲストが I/O を待つ間は
ワーカースレッドを占有しますが、1 プロセス 1 ゲストであるため許容します。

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

ほとんどのサンプルがスタンドアロンのモジュールであるため、CLI では WASI を既定で無効にしています。
`WasmRuntime` 自体は `wasi=True` を既定とし、エントリポイント名を明示的に指定することもできます。

終了コードはエントリポイントの結果から決まります。

- `run` が `i32` を返す場合、その値をプロセスの終了コードとします。現在のスタンドアロンのサンプルはすべて
  `run: () -> i32` を公開し、キューブ操作が失敗すると `1` を返します。
- エントリポイントが値を返さない場合、終了コードは `0` とします。
- WASI の `proc_exit(code)` は `wasmtime.ExitTrap` として捕捉し、`code` を終了コードとします。

## 4. ゲスト ABI

ABI は [abi/specification_ja.md](../abi/specification_ja.md)（草案 0.1）で定義しています。実装済みのインポートは次のとおりです。

| インポート | シグネチャ | バックエンドの処理 |
| --- | --- | --- |
| `toio.move` | `(i32, i32, i32) -> i32` | `move(left, right, duration_ms)` |
| `toio.stop` | `() -> i32` | `stop()` |
| `toio.sleep_ms` | `(i32) -> ()` | イベントループ上の `asyncio.sleep()`。キューブとの I/O は行いません。 |
| `toio.set_light` | `(i32, i32, i32, i32) -> i32` | `set_light(r, g, b, duration_ms)` |
| `toio.play_sound` | `(i32) -> i32` | 音量 255 で `play_sound(sound_id)` |

初期設計では最初に `move`、`stop`、`sleep_ms` だけを実装する予定でした。
すべてのサンプルで結果を目で確認できるよう、LED を操作する `set_light` を追加しました。
音を鳴らす `play_sound` も追加しました。

センサー系（`get_x`、`get_y`、`get_angle`、`get_button`、`get_battery`）と
移動系（`move_to`、`turn`）のインポートは未実装です。

引数の検証は命令を投入する前に `ToioHostFunctions` で行います。そのため、BLE バックエンドとシミュレータは同じ検証と
結果コードを共有します。バックエンドは `CubeNotConnectedError` または `CubeIOError` を送出し、ホストはそれぞれ
`NOT_CONNECTED` と `IO_ERROR` に変換します。

## 5. バックエンド

`CubeBackend` は `__aenter__`、`__aexit__`、`move`、`stop`、`set_light`、`play_sound` を持つ `typing.Protocol` です。

- **`BleCubeBackend`** は開始時に `ToioCoreCube(name=...)` で接続し、終了時に切断します。`--cube NAME` の名前は
  toio.py-fork にそのまま渡し、指定しない場合は toio.py-fork がキューブを選びます。接続前に操作を呼ぶと
  `CubeNotConnectedError` を送出します。
- **`SimulatorCubeBackend`** はどこにも接続せず、各命令を INFO レベルでログに出力します。位置、時間経過、LED の状態はモデル化しません。

CLI では `--simulate` でシミュレータを選びます。`--simulate` と `--cube` は同時に指定できません。

## 6. コマンドラインインターフェース

```sh
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm             # real cube
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm --simulate  # simulator
uv run toiwas build/rust/wasm32-unknown-unknown/release/main.wasm --cube NAME # select a cube
uv run toiwas build/go/main.wasm --wasi                                       # WASI command
```

| オプション | 意味 |
| --- | --- |
| `--wasi` / `--no-wasi` | WASI Preview 1 を有効にして `_start` を呼びます。既定では無効で、`run` を呼びます。 |
| `-s`, `--simulate` | シミュレータのバックエンドを使います。 |
| `-c`, `--cube NAME` | 名前でキューブを選びます。 |
| `-v`, `--verbose` | `toiwas` のログを DEBUG レベルで出力します。ホスト関数の呼び出しもすべて出力します。 |

`toiwas` と `python -m toiwas` は同じ引数を受け付けます。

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

共通の `abi/toio.h` は用意していません。各サンプルがそれぞれの言語でインポートを宣言します。
たとえば、C のサンプルでは `examples/c/toio.h` で宣言します。言語別の SDK も提供していません。

## 8. サンプルとツールチェーン

どのサンプルも同じ処理を行います。LED を緑に点灯し、その場で 700 ms 回転し、2 秒待ってから LED を消灯します。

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

初期設計では、C は WASI SDK、Rust は `wasm32-wasip1`、Go は TinyGo を想定していました。実装では、ほとんどのゲストが
WASI のインポートを必要としないよう、言語が許す限りスタンドアロンの `run` モジュールとしました。Go は標準コンパイラを
使っており、標準コンパイラは WASI の command しか生成できません。MoonBit と Lisp は当初の計画にはありませんでしたが、追加しました。

### 8.1 ツールチェーンの管理

ルートの `mise.toml` はホスト用の Python と uv を管理します。ゲスト用のツールチェーンは `examples/mise.toml` で
別に管理し、ホストだけを開発する人がインストールしなくて済むようにしています。

mise で管理するツールチェーンのバージョンは原則として `[tools]` で固定します。
MoonBit と rontolisp はインストールされるバージョンを保証しません。PoC であるため、
両ツールの動作を確認したバージョンを README に記録します。

- rontolisp は mise の `http` バックエンドで GitHub のリリースからインストールします。リリースは中身が更新され続ける
  `0.1.0-SNAPSHOT` タグを使っています。
- MoonBit には mise のバックエンドがありません。`setup:moonbit` タスクが最新の公式ツールチェーンを
  `build/toolchains/moonbit` にダウンロードし、Wasm 用のコアライブラリをビルドします。`--force` で入れ直せます。
- AssemblyScript のコンパイラは npm の依存関係で、`setup:assemblyscript` がインストールします。
  `node_modules` が最新ならスキップします。

### 8.2 タスク

| タスク | 用途 |
| --- | --- |
| `build:<言語>` | 1 つのサンプルを `build/<言語>/` にビルドします。 |
| `build` | すべてのサンプルをビルドします。 |
| `example <言語> [-s] [-c NAME] [-v]` | 1 つのサンプルをビルドして実行します。既定は実機で、`-s` を指定するとシミュレータを使います。 |
| `setup:moonbit [--force]` | MoonBit をインストールします。`build:moonbit` の依存タスクです。 |
| `setup:assemblyscript` | `npm ci` を実行します。`build:assemblyscript` の依存タスクです。 |

ビルドタスクはすべてリポジトリのルートで実行します。初期設計にあったホスト用のタスク（`setup`、`test`、`lint`、
`format`）は定義していないため、`uv sync`、`uv run pytest`、`uv run ruff` を直接使います。

## 9. テスト

すべてのテストは実機なしで実行できます。

- `tests/test_runtime.py` では、小さな WAT モジュールを `WasmRuntime` で実行し、エントリポイントの選択、WASI の終了コード、
  独自インポートの登録、エラーケースを確認します。
- `tests/test_backend.py` では、`ToioCoreCube` をモックにして `BleCubeBackend` が toio.py-fork を正しく呼ぶこと、
  シミュレータが命令をログに出力することを確認します。

`ToioHostFunctions` の引数検証と結果コードの変換には、まだ直接のテストがありません。サンプルは `--simulate` で手動で確認しています。

## 10. 未解決の差分

次の点は ABI の草案または初期設計と異なっており、今後解決します。

| 項目 | 現在の挙動 | 仕様または計画上の挙動 |
| --- | --- | --- |
| 時間の検証 | `move` と `set_light` は `int(duration_ms / 10)` で範囲を確認するため、10 の倍数でない値（`11` や `2559` など）も受け付け、キューブ側で切り捨てられます。 | 10 の倍数でない値を拒否します。 |
| `sleep_ms` | 負の値は `0` として扱い、待機は中断できません。 | 負の値でトラップし、ホストが待機を中断できます。 |
| `STOPPING`（`-5`） | 定義していますが、返すことはありません。 | 停止処理の開始後は命令を拒否します。 |
| `run` のシグネチャ | サンプルは `run: () -> i32` を公開し、ホストは結果を終了コードとして使います。 | ABI 草案は `run: () -> ()` と定義します。 |
| start セクション | 確認していません。 | Core Wasm の start セクションを持つモジュールを拒否します。 |
| 実行制限 | Fuel や Epoch Interruption を使っておらず、ホスト関数を呼ばない無限ループを止められません。 | Fuel または Epoch Interruption を使います。 |
| 停止処理 | ゲストの終了後に `stop()` を試みます。中断時に未完了の書き込みをキャンセルしません。 | 新しい命令を止め、未完了の書き込みを解決してからモーターを停止します。 |
| 接続失敗 | キューブが見つからないと `ToioCoreCube` が `AssertionError` を送出します。 | 分かりやすい接続エラーを報告します。 |
| Python 3.10 | `typing.Self` と、`concurrent.futures` のタイムアウトを組み込みの `TimeoutError` で捕捉する処理は Python 3.11 以降が必要です。 | `requires-python = ">=3.10"` |
| センサー | 通知の購読も状態のキャッシュもありません。 | 通知から座標、角度、ボタン、バッテリーをキャッシュします。 |

## 11. 今後の課題

初期設計にある次の項目は、引き続き今後の課題とします。

- 1 プロセスで複数のゲストを実行し、ゲストごとに 1 台のキューブを割り当てます。
- WebAssembly Component Model と WIT で、より豊かな型を扱います。
- 各サンプル言語でコンパイルしたゲストを使って ABI 適合テストを行います。
- バージョンを固定したツールで CI を実行します。
