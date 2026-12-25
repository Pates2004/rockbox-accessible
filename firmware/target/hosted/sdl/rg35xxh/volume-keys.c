/* Read only the current Linux volume-key state. Some handheld SDL video
 * backends do not deliver keyboard events from a multimedia-only device.
 * No event grabbing, system mixer writes or Power-key handling is used.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#define _POSIX_C_SOURCE 200809L
#include "config.h"
#include "button.h"
#include "volume-keys.h"
#include <fcntl.h>
#include <glob.h>
#include <linux/input.h>
#include <stdbool.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <SDL.h>

#define VOLUME_DEVICES_MAX 8
#define VOLUME_SCAN_PATHS_MAX 64
#define VOLUME_SCAN_MS 5000u
#define KEY_WORD_BITS (8u * sizeof(unsigned long))
#define KEY_WORDS ((KEY_MAX + KEY_WORD_BITS) / KEY_WORD_BITS)

static struct volume_device
{
    int descriptor;
    unsigned int buttons;
} volume_devices[VOLUME_DEVICES_MAX];
static unsigned int volume_device_count;
static Uint32 volume_last_scan;
static bool volume_scanned;
static unsigned int volume_previous_owned, volume_blocked_sdl;

static bool key_bit(const unsigned long *bits, unsigned int key)
{
    return (bits[key / KEY_WORD_BITS] & (1ul << (key % KEY_WORD_BITS))) != 0;
}

static void volume_close_devices(void)
{
    for (unsigned int index = 0; index < volume_device_count; ++index)
        if (volume_devices[index].descriptor >= 0)
            close(volume_devices[index].descriptor);
    volume_device_count = 0;
    volume_scanned = false;
}

void rg35xxh_volume_close(void)
{
    volume_close_devices();
    volume_previous_owned = volume_blocked_sdl = 0;
}

static void volume_scan(Uint32 now)
{
    glob_t paths = {0};
    volume_close_devices();
    volume_last_scan = now;
    volume_scanned = true;
    if (glob("/dev/input/event*", 0, NULL, &paths) != 0)
    {
        globfree(&paths);
        return;
    }
    for (size_t index = 0; index < paths.gl_pathc &&
         index < VOLUME_SCAN_PATHS_MAX && volume_device_count < VOLUME_DEVICES_MAX; ++index)
    {
        int descriptor = open(paths.gl_pathv[index], O_RDONLY | O_NONBLOCK | O_CLOEXEC);
        if (descriptor < 0)
            continue;
        struct stat status;
        unsigned long keys[KEY_WORDS] = {0};
        unsigned int buttons = 0;
        if (fstat(descriptor, &status) == 0 && S_ISCHR(status.st_mode) &&
            ioctl(descriptor, EVIOCGBIT(EV_KEY, sizeof(keys)), keys) >= 0)
        {
            if (key_bit(keys, KEY_VOLUMEUP)) buttons |= BUTTON_VOL_UP;
            if (key_bit(keys, KEY_VOLUMEDOWN)) buttons |= BUTTON_VOL_DOWN;
        }
        if (!buttons)
        {
            close(descriptor);
            continue;
        }
        volume_devices[volume_device_count++] = (struct volume_device){descriptor, buttons};
    }
    globfree(&paths);
}

unsigned int rg35xxh_volume_buttons(unsigned int buttons)
{
    Uint32 now = SDL_GetTicks();
    if (!volume_scanned || (Uint32)(now - volume_last_scan) >= VOLUME_SCAN_MS)
        volume_scan(now);
    unsigned int owned = 0, pressed = 0;
    for (unsigned int index = 0; index < volume_device_count; ++index)
    {
        struct volume_device *device = &volume_devices[index];
        if (device->descriptor < 0)
            continue;
        unsigned long keys[KEY_WORDS] = {0};
        if (ioctl(device->descriptor, EVIOCGKEY(sizeof(keys)), keys) < 0)
        {
            close(device->descriptor);
            device->descriptor = -1;
            continue;
        }
        owned |= device->buttons;
        if (key_bit(keys, KEY_VOLUMEUP)) pressed |= device->buttons & BUTTON_VOL_UP;
        if (key_bit(keys, KEY_VOLUMEDOWN)) pressed |= device->buttons & BUTTON_VOL_DOWN;
    }
    /* Select one authoritative state per supported volume direction, even
     * when SDL delivers the same physical key too. All other buttons pass. */
    /* A disconnected reader must not revive a stale SDL down state. Require
     * release before returning that direction to the keyboard fallback. */
    volume_blocked_sdl |= volume_previous_owned & ~owned & buttons;
    volume_blocked_sdl &= buttons;
    volume_previous_owned = owned;
    return (buttons & ~(owned | volume_blocked_sdl)) | pressed;
}
