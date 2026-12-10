/* Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include <SDL.h>
#include "buttonmap.h"
struct button_map bm[] = {
    {SDLK_UP, 0, 0, 0, "Up"},
    {SDLK_DOWN, 0, 0, 0, "Down"},
    {SDLK_LEFT, 0, 0, 0, "Left"},
    {SDLK_RIGHT, 0, 0, 0, "Right"},
    {SDLK_RETURN, 0, 0, 0, "A / accept / play"},
    {SDLK_BACKSPACE, 0, 0, 0, "B / back"},
    {SDLK_i, 0, 0, 0, "X / track info"},
    {SDLK_j, 0, 0, 0, "Y / main menu"},
    {SDLK_g, 0, 0, 0, "Start / context menu"},
    {SDLK_f, 0, 0, 0, "Select / accessibility shortcut (triple press)"},
    {SDLK_q, 0, 0, 0, "L1 / hotkey"},
    {SDLK_e, 0, 0, 0, "R1 / quickscreen"},
    {SDLK_z, 0, 0, 0, "L2 / lock with R2"},
    {SDLK_c, 0, 0, 0, "R2 / exit with Start, lock with L2"},
    {SDLK_PLUS, 0, 0, 0, "Volume up"},
    {SDLK_MINUS, 0, 0, 0, "Volume down"},
    {SDLK_F1, 0, 0, 0, "Left stick up (unassigned)"},
    {SDLK_F2, 0, 0, 0, "Left stick down (unassigned)"},
    {SDLK_F3, 0, 0, 0, "Left stick left (unassigned)"},
    {SDLK_F4, 0, 0, 0, "Left stick right (unassigned)"},
    {SDLK_F5, 0, 0, 0, "Left stick click (unassigned)"},
    {SDLK_F6, 0, 0, 0, "Right stick up (unassigned)"},
    {SDLK_F7, 0, 0, 0, "Right stick down (unassigned)"},
    {SDLK_F8, 0, 0, 0, "Right stick left (unassigned)"},
    {SDLK_F9, 0, 0, 0, "Right stick right (unassigned)"},
    {SDLK_F10, 0, 0, 0, "Right stick click (unassigned)"},
    {SDLK_F11, 0, 0, 0, "Function / Guide (unassigned)"},
    {0, 0, 0, 0, ""}
};
