;; Turn on the LED in green, spin in place for 700 ms, wait 2 seconds, then turn off the LED and return an exit code.
(module
  (import "toio" "move" (func $move (param i32 i32 i32) (result i32)))
  (import "toio" "set_light" (func $set_light (param i32 i32 i32 i32) (result i32)))
  (import "toio" "sleep_ms" (func $sleep_ms (param i32)))

  (func (export "run") (result i32)
    ;; Turn on green LED continuously (r=0, g=255, b=0, duration_ms=0)
    i32.const 0
    i32.const 255
    i32.const 0
    i32.const 0
    call $set_light
    if
      i32.const 1
      return
    end

    ;; Super-tight turning for 700 ms
    i32.const 50
    i32.const -50
    i32.const 700
    call $move
    if
      i32.const 1
      return
    end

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

    i32.const 0
  )
)
