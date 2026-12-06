const CONTINUOUS_LIGHT: i32 = 0;
const SPIN_SPEED: i32 = 50;
const SPIN_DURATION_MS: i32 = 700;
const WAIT_DURATION_MS: i32 = 2_000;

@external("toio", "move")
declare function move(left: i32, right: i32, durationMs: i32): i32;

@external("toio", "set_light")
declare function setLight(r: i32, g: i32, b: i32, durationMs: i32): i32;

@external("toio", "sleep_ms")
declare function sleepMs(ms: i32): void;

export function run(): i32 {
  if (setLight(0, 255, 0, CONTINUOUS_LIGHT) != 0) {
    return 1;
  }
  if (move(SPIN_SPEED, -SPIN_SPEED, SPIN_DURATION_MS) != 0) {
    return 1;
  }

  sleepMs(WAIT_DURATION_MS);

  // Match the C and WAT examples by treating the final LED update as best-effort.
  setLight(0, 0, 0, CONTINUOUS_LIGHT);
  return 0;
}
