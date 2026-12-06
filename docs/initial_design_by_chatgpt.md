# toiwas — リポジトリ設計

## 1. 目的

`toiwas` は、さまざまなプログラミング言語で記述されたプログラムを WebAssembly (Wasm) にコンパイルし、共通の実行環境を通じて toio コア キューブを制御するための実験的なプロジェクトである。

ホスト側には Python と toio.py-fork を使用する。各ゲスト言語に BLE 通信の実装を用意するのではなく、言語非依存のホストインターフェースを提供することで、言語ごとの記述方法やツールチェーンの違いを比較できるようにする。

### 設計方針

- ゲストは `while`、関数呼び出し、待機などを用いた通常の逐次実行型プログラムとする。
- ホスト側の BLE 通信は asyncio のイベントループに集約する。
- 初期実装では軽量性よりも実装の容易さ、多言語対応、保守性を優先する。
- Wasm ランタイム固有の API はホスト側だけで使用し、ゲスト ABI を分離する。
- 実機なしでもホストとゲストの連携を検証できるようにする。
- 最初からすべての言語や機能に対応することは目指さない。

## 2. 技術選定

| 対象 | 採用方針 |
| --- | --- |
| パッケージ・リポジトリ名 | `toiwas` |
| ホスト言語 | Python 3.10 以上（開発環境は 3.14） |
| Wasm ランタイム | Wasmtime / wasmtime-py |
| toio 制御 | toio.py-fork（ToioCoreCube を初期候補とする） |
| 非同期処理 | asyncio |
| Wasm 実行 | `asyncio.to_thread()` によるワーカースレッド |
| ワーカースレッドからの非同期処理の実行依頼 | `asyncio.run_coroutine_threadsafe()` |
| ゲスト形式 | Core Wasm + 必要に応じて WASI Preview 1 |
| ゲストインターフェース | 独自の toio ABI |
| リポジトリ全体の環境管理 | mise |
| Python の依存関係管理 | uv |
| テスト・静的解析 | pytest / pytest-asyncio / Ruff |

Python バインディングとホスト関数を登録する API が利用でき、WASI や実行制限にも対応するため、Wasmtime を採用する。wasm3、WAMR、Wasmi などへの変更は将来の選択肢とし、初期実装では独自バインディングを作らない。

## 3. アーキテクチャ

```mermaid
flowchart TD
    A[C / C++ / Rust / Go / Zig / その他] --> B[Wasm モジュール]
    B --> C[Wasmtime: ワーカースレッド]
    C --> D[toio ABI / Python ホスト関数]
    D --> E[asyncio イベントループ]
    E --> F[toio.py-fork / Bleak]
    F <-->|BLE| G[toio コア キューブ]
    E --> H[センサー状態キャッシュ]
    H --> D
```

### 3.1 実行モデル

1. Python 側でイベントループを起動し、キューブに接続する。
2. ワーカースレッド内で Wasmtime の Store と Linker を構築し、[4.3](#43-wasi-とエントリポイント) に従って設定と登録を行う。
3. ワーカースレッド内で Instance を構築し、ゲストのエントリポイントを実行する。
4. ホスト関数は `run_coroutine_threadsafe()` で BLE 操作をイベントループに投入する。
5. ワーカーは結果を待ち、完了後にゲストの逐次実行を再開する。
6. 終了時にはホスト側でモーターを停止し、接続を解放する。

```python
# Illustrative example with exception handling and shutdown logic omitted.


def host_move(left, right, duration_ms):
    future = asyncio.run_coroutine_threadsafe(
        cube.api.motor.motor_control(left, right, duration_ms),
        loop,
    )
    future.result(timeout=operation_timeout)
    return 0
```

BLE 操作とキューブの接続・切断は同じイベントループで行う。`future.result()` はイベントループのスレッド上で呼ばない。タイムアウト時には Future のキャンセルと安全停止を別途扱う。

この方式では I/O 待ち中もワーカースレッドを占有するが、ゲストの変換や独自ネイティブバインディングは不要である。将来、多数の並行実行が必要になった場合は、Wasmtime の非同期 API や Wasmi の再開可能な呼び出しを検討する。

### 3.2 センサー通知

Python 側で BLE 通知を購読し、座標・角度・ボタンなどの最新状態をキャッシュする。ゲストから状態の取得要求があったとき、ホストはキャッシュを参照し、必要な場合のみ BLE で読み出す。

キャッシュはロックまたは不変スナップショットで保護し、未取得・マット外・切断・古いデータを有効な座標と区別する。通知コールバックから実行中の Wasm Store を直接呼び出さない。

## 4. ゲスト ABI

初期版は Core Wasm の import/export と `i32` を中心とする独自 ABI を使用する。インポートモジュール名は `toio` とする。以下は提案仕様であり、実装済み API ではない。

| 関数 | 引数 | 戻り値 | 方針 |
| --- | --- | --- | --- |
| `move` | left, right, duration_ms | i32 | モーター命令を送信 |
| `stop` | なし | i32 | モーター停止 |
| `sleep_ms` | ms | void | ゲストの待機 |
| `get_x` | なし | i32 | X 座標 |
| `get_y` | なし | i32 | Y 座標 |
| `get_angle` | なし | i32 | 角度 |
| `get_button` | なし | i32 | ボタン状態 |
| `get_battery` | なし | i32 | バッテリー残量 |
| `set_light` | r, g, b, duration_ms | i32 | LED 操作 |
| `play_sound` | sound_id | i32 | サウンド再生 |
| `move_to` | x, y, speed | i32 | 目標座標への移動 |
| `turn` | angle, speed | i32 | 方向転換 |

初期実装は `move`、`stop`、`sleep_ms` に限定する。操作系の戻り値は成功を 0、失敗を負の値とする案を採用し、具体的なエラーコードは ABI 仕様で定義する。座標の無効値、速度・時間の範囲、単位、丸め、移動完了の意味も仕様化する。

`move` は BLE 命令送信の完了を待つものであり、物理的な移動完了を意味しない。`move_to` や `turn` の完了待ちはモーター応答通知とタイムアウトを含めて別途設計する。座標の一貫した取得が必要になれば、構造体相当の一括取得 API を追加する。

### 4.1 C ゲストの例

```c
__attribute__((import_module("toio"), import_name("move")))
extern int move(int left, int right, int duration_ms);

__attribute__((import_module("toio"), import_name("sleep_ms")))
extern void sleep_ms(int ms);

__attribute__((import_module("toio"), import_name("stop")))
extern int stop(void);

int main(void) {
    if (move(50, 50, 1000) != 0) return 1;
    sleep_ms(1000);
    return stop() != 0;
}
```

### 4.2 Rust ゲストの例

```rust
#[link(wasm_import_module = "toio")]
unsafe extern "C" {
    #[link_name = "move"]
    fn move_motor(left: i32, right: i32, ms: i32) -> i32;
    fn sleep_ms(ms: i32);
    fn stop() -> i32;
}

fn main() {
    unsafe {
        assert_eq!(move_motor(50, 50, 1000), 0);
        sleep_ms(1000);
        assert_eq!(stop(), 0);
    }
}
```

### 4.3 WASI とエントリポイント

C / Rust / Go などの標準入出力や時刻取得を利用できるよう、WASI Preview 1 を初期候補とする。ホストは Store と Linker に対して次の操作を行う。

1. WASI を利用する場合は、`WasiConfig` を Store に設定し、標準入出力、コマンドライン引数、環境変数などの WASI 実行環境を構成する。
2. WASI を利用する場合は、WASI が提供するインポート関数を Linker に登録する。
3. `toiwas` 独自の `toio` インポート関数を Linker に登録する。WASI を利用する場合は、手順 2 と同じ Linker を使用する。

WASI command の `_start` を初期のエントリポイントとし、非 WASI モジュールでは明示的な `run` export を追加でサポートする方針とする。ファイルシステム、環境変数、ネットワークなどのホスト権限は既定では必要最小限にする。言語処理系固有の import が必要な場合は、対応可否を個別に確認する。

## 5. リポジトリ構成

```text
toiwas/
├── REPOSITORY_DESIGN.md
├── README.md
├── .gitignore
├── mise.toml
├── mise.lock                 # If locking is enabled
├── pyproject.toml
├── uv.lock
├── src/
│   └── toiwas/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── runtime.py
│       ├── host_functions.py
│       ├── cube_manager.py
│       ├── sensor_cache.py
│       └── simulator.py
├── abi/
│   ├── specification.md
│   └── toio.h
├── examples/
│   ├── c/
│   ├── rust/
│   ├── go/
│   ├── zig/
│   └── assemblyscript/
├── mise-tasks/               # Use when the number of tasks grows
├── tests/
└── build/                    # Build artifacts, untracked by Git
```

`runtime.py` は Wasmtime 固有の処理を担当し、`host_functions.py` は ABI の変換を担当する。`cube_manager.py` は toio.py-fork でキューブに接続し、操作する。実機とシミュレータは同じ操作インターフェースを実装する。SDK が必要になった段階で `sdk/<language>/` を追加する。

## 6. 開発環境管理

### 6.1 mise と uv の責務

mise をリポジトリ全体のツールバージョン管理、環境変数、タスク実行に使用する。uv は Python の依存解決、仮想環境、ロックファイルに使用する。Python 本体の管理は mise に統一し、uv による自動ダウンロードを無効化する。

パッケージは Python 3.10 以上を対象とする。このリポジトリでの開発には Python 3.14 を使用し、`mise.toml` と `.python-version` で mise と uv の既定を揃える。

| 管理対象 | ツール |
| --- | --- |
| Python、uv、各言語のコンパイラ | mise |
| Python パッケージ | uv |
| Rust パッケージ | Cargo |
| Go パッケージ | Go Modules |
| AssemblyScript パッケージ | npm 等 |
| ビルドとテストの共通の実行方法 | mise tasks |

BLE への直接アクセスを優先し、初期の開発・実機実行はホスト OS 上で行う。Docker、Dev Container、Nix は必須としない。mise + uv は OS のシステムライブラリや Bluetooth ドライバまで固定するものではない。

### 6.2 初期 mise.toml の案

```toml
[tools]
python = "3.14"
uv = "latest"

[env]
UV_PYTHON_DOWNLOADS = "never"

[tasks.setup]
description = "Install Python dependencies"
run = "uv sync --locked"

[tasks.run]
description = "Run a Wasm guest"
run = "uv run --locked toiwas"

[tasks.test]
run = "uv run --locked pytest"

[tasks.lint]
run = "uv run --locked ruff check ."

[tasks.format]
run = "uv run --locked ruff format ."
```

Python は 3.14 系を使用する。uv の `latest` は仮設定で、必要に応じて動作確認済みのバージョンに固定し、mise.lock を管理する。WASI SDK、Rust、TinyGo、Zig、Node.js、Binaryen、wasm-tools は対応言語の追加時に導入する。mise のバックエンド、ツール名、OS ごとの利用可否はその時点で確認する。

### 6.3 初回セットアップ

```sh
# To initialize an empty repository
mise install
uv init --package --name toiwas
uv add wasmtime toio-py-fork
uv add --dev pytest pytest-asyncio ruff
```

`pyproject.toml` に CLI のエントリポイントを設定する。

```toml
[project.scripts]
toiwas = "toiwas.cli:main"
```

初期化後は `pyproject.toml` と `uv.lock` をコミットする。既存リポジトリの利用者は `uv init` を実行せず、次の手順を使用する。

```sh
mise install
mise run setup
mise run test
```

`.venv/`、`build/`、Python のキャッシュ、各言語のビルド生成物を Git 管理外とする。言語別の依存関係ロックファイルは原則コミットする。

### 6.4 言語別ビルド

初期は C（WASI SDK / Clang）、次に Rust（`wasm32-wasip1`）を対象とする。以降 TinyGo、Zig、AssemblyScript などを追加する。Go 標準コンパイラ、C++、その他の言語は生成物や ABI との互換性に応じて検討する。

タスク名は `build:c`、`build:rust`、`build:go` などに統一し、各言語のビルド成果物は `build/` 以下に出力する。Rust のターゲット追加など、ツールのインストール以外に必要な初期化もタスクに含める。

## 7. CLI の提案

```sh
uv run toiwas build/c/example.wasm
uv run toiwas build/c/example.wasm --simulate
uv run toiwas build/c/example.wasm --cube cube1
```

mise 経由でも同様に実行できるようにする。

```sh
mise run run -- build/c/example.wasm --simulate
```

初期は 1 プロセス・1 キューブ・1 ゲストとする。`toiwas` と `python -m toiwas` は同じ引数を受け付ける。`--simulate` と `--cube NAME` はいずれか一方を指定できる。現時点では引数の処理までを実装しており、ゲストの実行は未実装である。キューブ選択方法とログ設定は後から追加する。複数ゲストの実行方針は [11.1](#111-複数ゲストと複数キューブ) を参照。

## 8. 安全性と停止処理

- ホスト関数の速度、動作時間、座標などの入力を検証する。
- モーター命令に有限の動作時間を設け、異常時の継続走行を抑制する。
- Wasmtime の Fuel または Epoch Interruption で、ホスト関数を呼ばない無限ループを停止可能にする。
- BLE 操作にはタイムアウトを設け、キャンセル時に未完了 Future を整理する。
- asyncio 側のタスクキャンセルだけではワーカースレッドは停止しない。停止フラグ、Wasm の中断、ホスト関数のキャンセルを組み合わせ、ワーカー終了後に接続を解放する。
- 停止開始後は新たな走行命令を受け付けず、実行中の命令との競合を制御したうえでモーター停止を試みる。
- BLE 切断時は停止命令が届くとは限らないため、キューブ側の有限時間命令を活用する。
- Wasm のメモリや実行時間、同時実行数、ホスト権限に必要な制限を設ける。

## 9. テストと CI

実機を必要としないテストを標準とする。シミュレータやモックで ABI の型・エラー処理、命令の順序、センサー状態、タイムアウト、キャンセル、無限ループ停止を検証する。

- 単体テストでは Python からホスト関数を直接呼び出し、入力の検証、戻り値やエラー処理、シミュレータやモックへの操作要求を確認する。
- 結合テストでは小さな WAT モジュールを Wasmtime で実行し、Wasm から `toio` インポート経由でホスト関数を呼び出して、引数と戻り値が ABI の定義どおりに受け渡されることを確認する。
- ABI 適合テストでは各言語のコンパイル済み Wasm が ABI に適合することを確認する。

CI は mise と uv の固定バージョン・ロックファイルを使用し、BLE 実機テストは明示的に実行する。実機の対応範囲が明らかになった段階で、対象 OS と CI マトリクスを決定する。

## 10. 実装計画

- [ ] Phase 1: mise / uv / Python パッケージの初期化、WAT と Wasmtime の疎通確認
- [ ] Phase 2: `move` / `stop` / `sleep_ms`、asyncio ブリッジ、シミュレータ、停止処理
- [ ] Phase 3: toio.py-fork による実機制御、C + WASI SDK のサンプル
- [ ] Phase 4: Rust サンプル、ABI 適合テスト、センサー通知キャッシュ
- [ ] Phase 5: TinyGo、Zig、AssemblyScript などの追加、SDK の整備
- [ ] Phase 6: 1 つの `toiwas` プロセスでの複数ゲスト実行と、ゲストごとに 1 台のキューブを割り当てる仕組み

## 11. 将来的な拡張

### 11.1 複数ゲストと複数キューブ

複数キューブに対応する際は、1 つの `toiwas` プロセスで複数の Wasm ゲストを並行実行する。ホストは実行前にキューブを探索し、各ゲストに異なるキューブを 1 台ずつ割り当てる。割り当てた全台への接続を確認してからゲストを起動する。

各ゲストは専用の Wasmtime Store と Instance を持ち、`toio.move` などの操作は割り当てられたキューブに適用する。BLE 操作はホストの asyncio イベントループに集約する。ゲストが他のキューブの位置を参照する場合は、ホストがキューブごとに保持するセンサー状態を読み取れるようにする。割り当ての指定方法、共有する状態の取得 API、切断などで一部のゲストが継続できなくなった場合の停止範囲は、複数対応の設計時に決める。

### 11.2 WebAssembly Component Model

WebAssembly Component Model と WIT を利用すると、構造体、文字列、エラー、オプション型などを言語間でより自然に扱え、対応ツールによるバインディング生成も可能になる。

```wit
package toio:control@0.1.0;

interface cube {
    record position {
        x: s32,
        y: s32,
        angle: s32,
    }
    move-motor: func(left: s32, right: s32, duration-ms: u32) -> result<_, string>;
    stop: func();
    get-position: func() -> option<position>;
    sleep-ms: func(ms: u32);
}

world controller {
    import cube;
    export run: func();
}
```

初期版では Core Wasm を優先し、Component Model は Python ホストと各ゲスト言語のツールチェーン対応状況を確認したうえで別途評価する。

## 12. 未決事項・検証事項

- 対応 OS、各ツールの正確なバージョン。
- toio.py-fork の API と実機の速度・時間制約、エラー・通知の仕様。
- ABI のバージョニング、エラーコード、無効値、複数キューブの識別方法。
- 各ゲスト言語のビルドコマンド、WASI 対応、エントリポイントの互換性。
- 停止・タイムアウト・切断時の実機挙動。
- ライセンス、配布方法、公開パッケージ名 `toiwas` の利用可否。

本書は設計案であり、コード例や設定例のコンパイル、ツールのインストール、BLE 実機での動作検証は未実施である。

## 13. 参考資料

- [toio.py](https://github.com/toio/toio.py)
- [toio.py-fork](https://github.com/kaz399/toio.py-fork)
- [toio コア キューブ 技術仕様](https://toio.github.io/toio-spec/)
- [Wasmtime](https://docs.wasmtime.dev/)
- [wasmtime-py](https://github.com/bytecodealliance/wasmtime-py)
- [Python asyncio](https://docs.python.org/3/library/asyncio.html)
- [mise](https://mise.jdx.dev/)
- [uv](https://docs.astral.sh/uv/)
- [WASI SDK](https://github.com/WebAssembly/wasi-sdk)
- [WebAssembly Component Model](https://component-model.bytecodealliance.org/)
