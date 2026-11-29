# toiwas Guest ABI

**Status:** Draft 0.1

[日本語版](specification_ja.md)

## Module and entry point

A guest is a Core WebAssembly module that controls one cube selected by the host for the duration of the run. It may import any subset of the functions below from the `toio` module. All `i32` arguments and results are interpreted as signed 32-bit integers. The `toio` imports do not require guest memory.

| Guest format | Required export | Run outcome |
| --- | --- | --- |
| WASI Preview 1 command | `_start: () -> ()` | A normal return or `proc_exit(0)` indicates success. A nonzero exit status indicates failure. |
| Standalone Core Wasm | `run: () -> ()` | A normal return indicates success. |

A guest must provide exactly one of these entry-point exports. A `run` guest must omit WASI imports. The host rejects modules with a Core Wasm start section so that guest code begins at the selected entry point. Execution fails before the entry point runs if the entry point is missing, an import is unknown, or a signature does not match.

See [Core WebAssembly Specification — Start Function](https://webassembly.github.io/spec/core/syntax/modules.html#syntax-start).

## Imports

| Import | Core Wasm signature | Behavior |
| --- | --- | --- |
| `toio.move` | `(i32, i32, i32) -> i32` | Submit a timed motor command for `left`, `right`, and `duration_ms`, in that order. |
| `toio.stop` | `() -> i32` | Submit a command to set both motor speeds to zero. It can be called repeatedly, including while the cube is already stopped. |
| `toio.sleep_ms` | `(i32) -> ()` | Wait for at least the requested number of milliseconds using a monotonic clock. The function returns immediately if the argument is zero. It traps if the argument is negative or the host cancels the wait. |
| `toio.set_light` | `(i32, i32, i32, i32) -> i32` | Set the LED color and lighting duration. The arguments are `r`, `g`, `b`, and `duration_ms`, in that order. |
| `toio.play_sound` | `(i32) -> i32` | Play the built-in effect identified by `sound_id` once at a fixed volume. |

Each motor speed is a signed cube speed setting in `[-115, 115]`. Positive means forward, negative means reverse, and zero means stopped. A magnitude below `8` may produce no wheel motion. `duration_ms` must be a multiple of `10` in `[10, 2550]`. The cube treats an encoded duration of zero as unlimited, so the ABI requires a finite duration for every `move`.

See [toio Core Cube Technical Specification — Motor](https://toio.github.io/toio-spec/en/docs/ble_motor/).

Each `set_light` color channel is an integer in `[0, 255]`. A `duration_ms` of `0` keeps the color active until the cube applies another LED command. A positive duration must be a multiple of `10` in `[10, 2550]`. The LED turns off when that duration elapses. A later `set_light` replaces the previous LED command when the cube applies it. All-zero RGB turns off the LED immediately when applied, regardless of the valid duration supplied. `set_light(255, 0, 0, 0)` requests continuous red light, and `set_light(0, 0, 0, 0)` turns it off.

See [toio Core Cube Technical Specification — Light](https://toio.github.io/toio-spec/en/docs/ble_light/)

`play_sound` uses the cube's built-in effect IDs in `[0, 10]` and the fixed volume value `255`. For example, `play_sound(0)` requests the Enter effect.

See [toio Core Cube Technical Specification — Sound](https://toio.github.io/toio-spec/en/docs/ble_sound/)

The host submits each guest's cube commands in call order. A later `move` or `stop` replaces the previous motor command when applied by the cube. Cube commands return after the write completes or fails. The host leaves the LED state to the cube when the guest exits. Continuous illumination persists until the cube applies another LED command. The host does not explicitly initialize the cube state when a guest starts. Sound playback may also continue after the guest exits. `sleep_ms` performs no cube I/O and may be interrupted by the host's execution limit.

## Results and cleanup

| Result | Name | Meaning |
| ---: | --- | --- |
| `0` | `OK` | The backend accepted the write. For BLE, the host-side write completed. Receipt by the cube and completion of the physical action are unconfirmed. |
| `-1` | `INVALID_ARGUMENT` | An argument is outside the accepted range or violates the required time increment. |
| `-2` | `NOT_CONNECTED` | The host detected that the cube is disconnected. |
| `-3` | `TIMEOUT` | The write did not complete before the host's operation deadline. |
| `-4` | `IO_ERROR` | The backend reported another write failure. |
| `-5` | `STOPPING` | The host is stopping the run and rejected the guest command before submission. |

The result codes apply to `move`, `stop`, `set_light`, and `play_sound`. The host rejects invalid arguments before submitting a command and does not automatically retry a cube command after `TIMEOUT` or `IO_ERROR`. A command may already have reached the cube. On normal exit, trap, or cancellation, the host prevents new guest cube commands, resolves or cancels pending writes, and attempts to stop both motors before releasing the connection. When the connection is lost, a timed command already accepted by the cube remains bounded by its programmed duration.

## Compatibility and conformance

The initial import namespace is `toio`. Later versions may add imports to that namespace while preserving existing signatures and behavior. An incompatible change requires a new import namespace. Guests should treat any unrecognized negative command result as a failure.

The simulator uses the same argument validation, command ordering, and result codes as the BLE backend. Conformance tests should cover import and entry-point signatures, both speed limits, durations `0`, `1`, `10`, `11`, `2550`, and `2560` for motor and LED commands, rejection of `0` for `move`, and continuous illumination after `set_light` with `0`. They should also cover LED state after guest exit, replacement of a continuous LED command by a timed command, RGB channel limits and all-zero RGB, sound ID limits, a negative argument to `sleep_ms`, write failures, and cleanup after interruption.
