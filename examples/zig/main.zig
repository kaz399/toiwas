const continuous_light: i32 = 0;
const spin_speed: i32 = 50;
const spin_duration_ms: i32 = 700;
const wait_duration_ms: i32 = 2_000;

extern "toio" fn move(left: i32, right: i32, duration_ms: i32) i32;
extern "toio" fn set_light(r: i32, g: i32, b: i32, duration_ms: i32) i32;
extern "toio" fn sleep_ms(ms: i32) void;

export fn run() i32 {
    if (set_light(0, 255, 0, continuous_light) != 0) {
        return 1;
    }
    if (move(spin_speed, -spin_speed, spin_duration_ms) != 0) {
        return 1;
    }

    sleep_ms(wait_duration_ms);

    // Match the C and WAT examples by treating the final LED update as best-effort.
    _ = set_light(0, 0, 0, continuous_light);
    return 0;
}
