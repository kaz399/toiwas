///|
const ContinuousLight : Int32 = 0

///|
const SpinSpeed : Int32 = 50

///|
const SpinDurationMs : Int32 = 700

///|
const WaitDurationMs : Int32 = 2_000

///|
fn move_cube(left : Int32, right : Int32, duration_ms : Int32) -> Int32 = "toio" "move"

///|
fn set_light(r : Int32, g : Int32, b : Int32, duration_ms : Int32) -> Int32 = "toio" "set_light"

///|
fn sleep_ms(ms : Int32) -> Unit = "toio" "sleep_ms"

///|
#export_name("run")
pub fn run() -> Int32 {
  if set_light(0, 255, 0, ContinuousLight) != 0 {
    return 1
  }
  if move_cube(SpinSpeed, -SpinSpeed, SpinDurationMs) != 0 {
    return 1
  }

  sleep_ms(WaitDurationMs)

  // Keep the final LED update best-effort, as in the C and WAT examples.
  ignore(set_light(0, 0, 0, ContinuousLight))
  0
}
