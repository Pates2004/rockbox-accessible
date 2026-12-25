/* Native SDL controller input and PortMaster-compatible keyboard fallback.
 * Based on Hairo R. Carela's RG Nano / Retro Handheld keyboard maps.
 * Copyright (C) 2025 Hairo R. Carela
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#include <SDL.h>
#include <stdlib.h>
#include "config.h"
#include "button.h"
#include "volume-keys.h"

static SDL_atomic_t keyboard_auxiliary;
static SDL_atomic_t controller_auxiliary;
static SDL_atomic_t keyboard_volume;

bool rg35xxh_controller_key(int key, bool pressed)
{
    /* F1..F5: left up/down/left/right/click. F6..F10: right equivalents.
     * F11 represents the controller's separate Function/Guide button. */
    SDL_atomic_t *state = &keyboard_auxiliary;
    int mask;
    if (key >= SDLK_F1 && key <= SDLK_F10)
        mask = 1 << (RG35XXH_AUX_LEFT_UP + key - SDLK_F1);
    else if (key == SDLK_F11)
        mask = 1 << RG35XXH_AUX_GUIDE;
    else if (key == SDLK_VOLUMEUP || key == SDLK_VOLUMEDOWN)
    {
        state = &keyboard_volume;
        mask = key == SDLK_VOLUMEUP ? BUTTON_VOL_UP : BUTTON_VOL_DOWN;
    }
    else
        return false;
    int before, after;
    do
    {
        before = SDL_AtomicGet(state);
        after = pressed ? before | mask : before & ~mask;
    } while (!SDL_AtomicCAS(state, before, after));
    return true;
}

void rg35xxh_controller_release_keys(void)
{
    SDL_AtomicSet(&keyboard_auxiliary, 0);
    SDL_AtomicSet(&keyboard_volume, 0);
}

unsigned int button_read_auxiliary(void)
{
    return (unsigned int)(SDL_AtomicGet(&keyboard_auxiliary) |
                          SDL_AtomicGet(&controller_auxiliary));
}

int key_to_button(int key)
{
    switch (key)
    {
        case SDLK_UP: case SDLK_w: return BUTTON_UP;
        case SDLK_DOWN: case SDLK_s: return BUTTON_DOWN;
        case SDLK_LEFT: case SDLK_a: return BUTTON_LEFT;
        case SDLK_RIGHT: case SDLK_d: return BUTTON_RIGHT;
        case SDLK_RETURN: case SDLK_SPACE: case SDLK_l: return BUTTON_A;
        case SDLK_BACKSPACE: case SDLK_k: return BUTTON_B;
        case SDLK_i: return BUTTON_X;
        case SDLK_j: return BUTTON_Y;
        case SDLK_g: return BUTTON_START;
        case SDLK_f: return BUTTON_SELECT;
        case SDLK_q: return BUTTON_L;
        case SDLK_e: return BUTTON_R;
        case SDLK_z: return BUTTON_L2;
        case SDLK_c: return BUTTON_R2;
        case SDLK_PLUS: case SDLK_EQUALS: case SDLK_KP_PLUS: case SDLK_VOLUMEUP: return BUTTON_VOL_UP;
        case SDLK_MINUS: case SDLK_KP_MINUS: case SDLK_VOLUMEDOWN: return BUTTON_VOL_DOWN;
        case SDLK_AUDIOPLAY: return RC_BUTTON_PLAY;
        case SDLK_AUDIOPREV: return RC_BUTTON_PREVSONG;
        case SDLK_AUDIONEXT: return RC_BUTTON_NEXTSONG;
        default: return BUTTON_NONE;
    }
}

#ifndef SIMULATOR
static SDL_GameController *controller;
static SDL_atomic_t controller_state;
static int left_direction, right_direction;

static int analog_direction(int x, int y, int previous)
{
    const int press = 16000, release = 12000, diagonal_margin = 3000;
    int ax = abs(x), ay = abs(y);
    if ((previous == 1 && y <= -release && ay + diagonal_margin >= ax) ||
        (previous == 2 && y >= release && ay + diagonal_margin >= ax) ||
        (previous == 3 && x <= -release && ax + diagonal_margin >= ay) ||
        (previous == 4 && x >= release && ax + diagonal_margin >= ay))
        return previous;
    if (ax < press && ay < press)
        return 0;
    return ax > ay ? (x < 0 ? 3 : 4) : (y < 0 ? 1 : 2);
}

static void open_controller(void)
{
    if (controller) return;
    for (int i = 0; i < SDL_NumJoysticks(); ++i)
        if (SDL_IsGameController(i) && (controller = SDL_GameControllerOpen(i))) break;
}

void rg35xxh_controller_init(void)
{
    rg35xxh_controller_release_keys();
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");
    if (!SDL_InitSubSystem(SDL_INIT_GAMECONTROLLER)) open_controller();
}

void rg35xxh_controller_event(const SDL_Event *event)
{
    if (event->type == SDL_CONTROLLERDEVICEREMOVED && controller &&
        SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(controller)) == event->cdevice.which)
    {
        SDL_GameControllerClose(controller); controller = NULL;
        SDL_AtomicSet(&controller_state, 0);
        SDL_AtomicSet(&controller_auxiliary, 0);
        left_direction = right_direction = 0;
    }
    if (event->type == SDL_CONTROLLERDEVICEADDED || event->type == SDL_CONTROLLERDEVICEREMOVED) open_controller();
    if (!controller) return;
    int bits = 0;
    static const struct { SDL_GameControllerButton button; int mask; } map[] = {
        {SDL_CONTROLLER_BUTTON_A, BUTTON_A}, {SDL_CONTROLLER_BUTTON_B, BUTTON_B},
        {SDL_CONTROLLER_BUTTON_X, BUTTON_X}, {SDL_CONTROLLER_BUTTON_Y, BUTTON_Y},
        {SDL_CONTROLLER_BUTTON_BACK, BUTTON_SELECT},
        {SDL_CONTROLLER_BUTTON_START, BUTTON_START},
        {SDL_CONTROLLER_BUTTON_LEFTSHOULDER, BUTTON_L}, {SDL_CONTROLLER_BUTTON_RIGHTSHOULDER, BUTTON_R},
        {SDL_CONTROLLER_BUTTON_DPAD_UP, BUTTON_UP}, {SDL_CONTROLLER_BUTTON_DPAD_DOWN, BUTTON_DOWN},
        {SDL_CONTROLLER_BUTTON_DPAD_LEFT, BUTTON_LEFT}, {SDL_CONTROLLER_BUTTON_DPAD_RIGHT, BUTTON_RIGHT},
    };
    for (size_t i = 0; i < sizeof(map) / sizeof(map[0]); ++i)
        if (SDL_GameControllerGetButton(controller, map[i].button)) bits |= map[i].mask;
    left_direction = analog_direction(
        SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTX),
        SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_LEFTY), left_direction);
    right_direction = analog_direction(
        SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_RIGHTX),
        SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_RIGHTY), right_direction);
    unsigned int auxiliary = 0;
    if (left_direction)
        auxiliary |= 1u << (RG35XXH_AUX_LEFT_UP + left_direction - 1);
    if (right_direction)
        auxiliary |= 1u << (RG35XXH_AUX_RIGHT_UP + right_direction - 1);
    if (SDL_GameControllerGetButton(controller, SDL_CONTROLLER_BUTTON_LEFTSTICK))
        auxiliary |= 1u << RG35XXH_AUX_LEFT_CLICK;
    if (SDL_GameControllerGetButton(controller, SDL_CONTROLLER_BUTTON_RIGHTSTICK))
        auxiliary |= 1u << RG35XXH_AUX_RIGHT_CLICK;
    if (SDL_GameControllerGetButton(controller, SDL_CONTROLLER_BUTTON_GUIDE))
        auxiliary |= 1u << RG35XXH_AUX_GUIDE;
    if (SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERLEFT) > 16000) bits |= BUTTON_L2;
    if (SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > 16000) bits |= BUTTON_R2;
    SDL_AtomicSet(&controller_state, bits);
    SDL_AtomicSet(&controller_auxiliary, auxiliary);
}
int rg35xxh_controller_buttons(void)
{
    return SDL_AtomicGet(&controller_state) |
        rg35xxh_volume_buttons((unsigned int)SDL_AtomicGet(&keyboard_volume));
}
void rg35xxh_controller_close(void)
{
    rg35xxh_volume_close();
    if (controller) SDL_GameControllerClose(controller);
    controller = NULL;
    SDL_AtomicSet(&controller_state, 0);
    SDL_AtomicSet(&controller_auxiliary, 0);
    rg35xxh_controller_release_keys();
    left_direction = right_direction = 0;
}
#else
void rg35xxh_controller_init(void) { rg35xxh_controller_release_keys(); }
void rg35xxh_controller_event(const SDL_Event *event) { (void)event; }
int rg35xxh_controller_buttons(void) { return SDL_AtomicGet(&keyboard_volume); }
void rg35xxh_controller_close(void) { rg35xxh_controller_release_keys(); }
#endif
