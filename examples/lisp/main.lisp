(defconstant +continuous-light+ 0)
(defconstant +spin-speed+ 50)
(defconstant +spin-duration-ms+ 700)
(defconstant +wait-duration-ms+ 2000)

(rontolisp:wasm-import 'set-light
                       :from "toio"
                       :as "set_light"
                       :params '(:s32 :s32 :s32 :s32)
                       :returns :s32)
(rontolisp:wasm-import 'move-cube
                       :from "toio"
                       :as "move"
                       :params '(:s32 :s32 :s32)
                       :returns :s32)
(rontolisp:wasm-import 'sleep-ms
                       :from "toio"
                       :as "sleep_ms"
                       :params '(:s32)
                       :returns :void)

(defun run ()
  (cond ((/= (set-light 0 255 0 +continuous-light+) 0) 1)
        ((/= (move-cube +spin-speed+ (- +spin-speed+) +spin-duration-ms+) 0) 1)
        (t
         (sleep-ms +wait-duration-ms+)
         ;; Keep the final LED update best-effort, as in the C and WAT examples.
         (set-light 0 0 0 +continuous-light+)
         0)))

(rontolisp:wasm-export 'run :as "run" :params '() :returns :s32)
