/* Compatible with the RG Nano plugin controls, with RG35XX H extra buttons.
 * Copyright (C) 2025 Hairo R. Carela
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#ifndef RG35XXH_BUTTON_TARGET_H
#define RG35XXH_BUTTON_TARGET_H
#define BUTTON_START  0x00000001
#define BUTTON_FN     0x00000002
#define BUTTON_SELECT BUTTON_FN
#define BUTTON_A      0x00000004
#define BUTTON_B      0x00000008
#define BUTTON_X      0x00000010
#define BUTTON_Y      0x00000020
#define BUTTON_L      0x00000040
#define BUTTON_R      0x00000080
#define BUTTON_UP     0x00000100
#define BUTTON_DOWN   0x00000200
#define BUTTON_LEFT   0x00000400
#define BUTTON_RIGHT  0x00000800
#define BUTTON_L2     0x00001000
#define BUTTON_R2     0x00002000
#define BUTTON_VOL_UP 0x00004000
#define BUTTON_VOL_DOWN 0x00008000
#define RC_BUTTON_PLAY 0x00010000
#define RC_BUTTON_PREVSONG 0x00020000
#define RC_BUTTON_NEXTSONG 0x00040000
#define BUTTON_MAIN   0x0007ffff
#define RG35XXH_AUX_GUIDE 0
#define RG35XXH_AUX_LEFT_UP 1
#define RG35XXH_AUX_LEFT_DOWN 2
#define RG35XXH_AUX_LEFT_LEFT 3
#define RG35XXH_AUX_LEFT_RIGHT 4
#define RG35XXH_AUX_LEFT_CLICK 5
#define RG35XXH_AUX_RIGHT_UP 6
#define RG35XXH_AUX_RIGHT_DOWN 7
#define RG35XXH_AUX_RIGHT_LEFT 8
#define RG35XXH_AUX_RIGHT_RIGHT 9
#define RG35XXH_AUX_RIGHT_CLICK 10
#define BUTTON_AUXILIARY_COUNT 11
/* The console's physical Power key belongs to the OS. Triple Select is the
 * application accessibility gesture; do not intercept system power-off. */
#define BUTTON_POWER BUTTON_SELECT
#define POWEROFF_BUTTON (BUTTON_START | BUTTON_R2)
#define POWEROFF_BUTTON_MATCH(button) (((button) & BUTTON_MAIN) == POWEROFF_BUTTON)
#define POWEROFF_COUNT 10
int key_to_button(int key);
union SDL_Event;
void rg35xxh_controller_init(void);
void rg35xxh_controller_event(const union SDL_Event *event);
int rg35xxh_controller_buttons(void);
void rg35xxh_controller_close(void);
bool rg35xxh_controller_key(int key, bool pressed);
void rg35xxh_controller_release_keys(void);
#endif
