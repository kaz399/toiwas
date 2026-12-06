#include "toio.h"

__attribute__((export_name("run")))
int run(void) {
    /* Turn on green LED continuously (r=0, g=255, b=0, duration_ms=0) */
    if (toio_set_light(0, 255, 0, 0) != 0) {
        return 1;
    }

    /* Super-tight turning 700ms */
    if (toio_move(50, -50, 700) != 0) {
        return 1;
    }

    /* Wait 2000 ms */
    toio_sleep_ms(2000);

    /* Turn off LED */
    toio_set_light(0, 0, 0, 0);

    return 0;
}
