#include "toio.h"

static const int32_t CONTINUOUS_LIGHT = 0;
static const int32_t SPIN_SPEED = 50;
static const int32_t SPIN_DURATION_MS = 700;
static const int32_t WAIT_DURATION_MS = 2000;

__attribute__((export_name("run")))
int run(void) {
    if (toio_set_light(0, 255, 0, CONTINUOUS_LIGHT) != 0) {
        return 1;
    }
    if (toio_move(SPIN_SPEED, -SPIN_SPEED, SPIN_DURATION_MS) != 0) {
        return 1;
    }

    toio_sleep_ms(WAIT_DURATION_MS);

    /* The final LED update is best-effort. */
    toio_set_light(0, 0, 0, CONTINUOUS_LIGHT);
    return 0;
}
