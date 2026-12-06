#![no_std]

use core::panic::PanicInfo;

const CONTINUOUS_LIGHT: i32 = 0;
const SPIN_SPEED: i32 = 50;
const SPIN_DURATION_MS: i32 = 700;
const WAIT_DURATION_MS: i32 = 2_000;

#[link(wasm_import_module = "toio")]
unsafe extern "C" {
    #[link_name = "move"]
    fn move_cube(left: i32, right: i32, duration_ms: i32) -> i32;
    fn set_light(r: i32, g: i32, b: i32, duration_ms: i32) -> i32;
    fn sleep_ms(ms: i32);
}

#[panic_handler]
fn panic(_: &PanicInfo<'_>) -> ! {
    core::arch::wasm32::unreachable()
}

#[unsafe(no_mangle)]
pub extern "C" fn run() -> i32 {
    // SAFETY: The host linker checks the signatures of these scalar-only imports.
    unsafe {
        if set_light(0, 255, 0, CONTINUOUS_LIGHT) != 0 {
            return 1;
        }
        if move_cube(SPIN_SPEED, -SPIN_SPEED, SPIN_DURATION_MS) != 0 {
            return 1;
        }

        sleep_ms(WAIT_DURATION_MS);

        // Match the C and WAT examples by treating the final LED update as best-effort.
        set_light(0, 0, 0, CONTINUOUS_LIGHT);
    }
    0
}
