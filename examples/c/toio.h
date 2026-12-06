#ifndef TOIO_H
#define TOIO_H

#include <stdint.h>

#define TOIO_IMPORT(name) __attribute__((import_module("toio"), import_name(name)))

TOIO_IMPORT("move")
extern int32_t toio_move(int32_t left, int32_t right, int32_t duration_ms);

TOIO_IMPORT("stop")
extern int32_t toio_stop(void);

TOIO_IMPORT("sleep_ms")
extern void toio_sleep_ms(int32_t ms);

TOIO_IMPORT("set_light")
extern int32_t toio_set_light(int32_t r, int32_t g, int32_t b, int32_t duration_ms);

TOIO_IMPORT("play_sound")
extern int32_t toio_play_sound(int32_t sound_id);

#endif /* TOIO_H */
