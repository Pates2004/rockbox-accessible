/* Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef RG35XXH_BACKLIGHT_TARGET_H
#define RG35XXH_BACKLIGHT_TARGET_H
#include <stdbool.h>
bool backlight_hw_init(void);
void backlight_hw_on(void);
void backlight_hw_off(void);
void backlight_hw_brightness(int value);
#endif
