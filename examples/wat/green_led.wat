;; Turn on the LED in green for 2 seconds, then turn it off and exit.
(module
  (import "toio" "set_light" (func $set_light (param i32 i32 i32 i32) (result i32)))
  (import "toio" "sleep_ms" (func $sleep_ms (param i32)))

  (func (export "run")
    ;; Turn on green LED continuously (r=0, g=255, b=0, duration_ms=0)
    i32.const 0
    i32.const 255
    i32.const 0
    i32.const 0
    call $set_light
    drop

    ;; Wait 2000 ms
    i32.const 2000
    call $sleep_ms

    ;; Turn off LED (r=0, g=0, b=0, duration_ms=0)
    i32.const 0
    i32.const 0
    i32.const 0
    i32.const 0
    call $set_light
    drop
  )
)
