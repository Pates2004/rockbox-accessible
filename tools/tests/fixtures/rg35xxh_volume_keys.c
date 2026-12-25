/* Controlled OS endpoints for the actual read-only volume-key backend.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
static struct fake_device
{
    unsigned int capabilities, pressed;
    bool regular, deny_open, deny_capabilities, deny_state;
} devices[70];
static unsigned int device_count, scans, opens, closes, live;
static Uint32 fake_time;

static int fake_open(const char *path, int flags, ...)
{
    unsigned int index;
    assert(sscanf(path, "/dev/input/event%u", &index) == 1 && index < device_count);
    assert((flags & O_ACCMODE) == O_RDONLY && (flags & O_NONBLOCK) && (flags & O_CLOEXEC));
    if (devices[index].deny_open) return -1;
    ++opens; ++live;
    return 100 + (int)index;
}
static int fake_close(int descriptor)
{
    assert(descriptor >= 100 && descriptor < 170 && live);
    ++closes; --live;
    return 0;
}
static int fake_fstat(int descriptor, struct stat *status)
{
    assert(descriptor >= 100 && descriptor < 170);
    memset(status, 0, sizeof(*status));
    status->st_mode = devices[descriptor - 100].regular ? S_IFREG : S_IFCHR;
    return 0;
}
static int fake_glob(const char *pattern, int flags,
                     int (*error)(const char *, int), glob_t *paths)
{
    static char names[70][32];
    static char *pointers[70];
    assert(!strcmp(pattern, "/dev/input/event*") && !flags && !error);
    ++scans;
    if (!device_count) return GLOB_NOMATCH;
    for (unsigned int index = 0; index < device_count; ++index)
    {
        snprintf(names[index], sizeof(names[index]), "/dev/input/event%u", index);
        pointers[index] = names[index];
    }
    paths->gl_pathc = device_count;
    paths->gl_pathv = pointers;
    return 0;
}
static void fake_globfree(glob_t *paths) { (void)paths; }
static Uint32 fake_ticks(void) { return fake_time; }
static int fake_ioctl(int descriptor, unsigned long request, ...)
{
    assert(descriptor >= 100 && descriptor < 170);
    struct fake_device *device = &devices[descriptor - 100];
    va_list arguments;
    va_start(arguments, request);
    unsigned long *keys = va_arg(arguments, unsigned long *);
    va_end(arguments);
    assert(_IOC_SIZE(request) == KEY_WORDS * sizeof(unsigned long));
    unsigned int buttons;
    if (_IOC_NR(request) == 0x20 + EV_KEY)
    {
        if (device->deny_capabilities) return -1;
        buttons = device->capabilities;
    }
    else
    {
        /* Any attempt to grab input or write a mixer is a fixture failure. */
        assert(_IOC_NR(request) == 0x18 && _IOC_DIR(request) == _IOC_READ);
        if (device->deny_state) return -1;
        buttons = device->pressed;
    }
    memset(keys, 0, KEY_WORDS * sizeof(unsigned long));
    if (buttons & BUTTON_VOL_UP) keys[KEY_VOLUMEUP / KEY_WORD_BITS] |= 1ul << (KEY_VOLUMEUP % KEY_WORD_BITS);
    if (buttons & BUTTON_VOL_DOWN) keys[KEY_VOLUMEDOWN / KEY_WORD_BITS] |= 1ul << (KEY_VOLUMEDOWN % KEY_WORD_BITS);
    /* A Power key on the same device must never become a Rockbox input. */
    keys[KEY_POWER / KEY_WORD_BITS] |= 1ul << (KEY_POWER % KEY_WORD_BITS);
    return 0;
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    int scenario = atoi(argv[1]);
    const unsigned int both = BUTTON_VOL_UP | BUTTON_VOL_DOWN;
    if (scenario == 0)
    {
        assert(rg35xxh_volume_buttons(BUTTON_START | both) == (BUTTON_START | both));
        fake_time = 4999;
        rg35xxh_volume_buttons(0); assert(scans == 1);
        fake_time = 5000;
        rg35xxh_volume_buttons(0); assert(scans == 2);
    }
    else if (scenario == 1)
    {
        device_count = 1; devices[0].capabilities = both;
        for (unsigned int index = 0; index < 6; ++index)
        {
            devices[0].pressed = index % 2 ? 0 : (index == 2 ? BUTTON_VOL_DOWN : BUTTON_VOL_UP);
            assert(rg35xxh_volume_buttons(BUTTON_START | both) == (BUTTON_START | devices[0].pressed));
        }
        assert(scans == 1 && live == 1);
    }
    else if (scenario == 2)
    {
        device_count = 1; devices[0].capabilities = BUTTON_VOL_UP;
        devices[0].pressed = both;
        assert(rg35xxh_volume_buttons(BUTTON_A | BUTTON_VOL_DOWN) == (BUTTON_A | both));
        devices[0].pressed = 0;
        assert(rg35xxh_volume_buttons(BUTTON_A | both) == (BUTTON_A | BUTTON_VOL_DOWN));
    }
    else if (scenario == 3)
    {
        device_count = 4;
        for (unsigned int index = 0; index < device_count; ++index) devices[index].capabilities = both;
        devices[0].deny_open = true; devices[1].regular = true;
        devices[2].deny_capabilities = true; devices[3].capabilities = 0;
        assert(rg35xxh_volume_buttons(BUTTON_B | both) == (BUTTON_B | both));
        assert(!live && opens == closes);
    }
    else if (scenario == 4)
    {
        device_count = 1; devices[0].capabilities = both; devices[0].pressed = BUTTON_VOL_UP;
        assert(rg35xxh_volume_buttons(0) == BUTTON_VOL_UP);
        devices[0].deny_state = true;
        assert(rg35xxh_volume_buttons(BUTTON_VOL_UP) == 0);
        assert(rg35xxh_volume_buttons(BUTTON_VOL_UP) == 0);
        assert(rg35xxh_volume_buttons(0) == 0);
        assert(rg35xxh_volume_buttons(BUTTON_VOL_UP) == BUTTON_VOL_UP);
        assert(!live);
        devices[0].deny_state = false; devices[0].pressed = BUTTON_VOL_DOWN;
        fake_time = 5000;
        assert(rg35xxh_volume_buttons(0) == BUTTON_VOL_DOWN);
    }
    else if (scenario == 5)
    {
        device_count = 2;
        devices[0].capabilities = BUTTON_VOL_UP; devices[0].pressed = BUTTON_VOL_UP;
        devices[1].capabilities = BUTTON_VOL_DOWN; devices[1].pressed = BUTTON_VOL_DOWN;
        assert(rg35xxh_volume_buttons(BUTTON_X) == (BUTTON_X | both));
        devices[0].pressed = 0;
        assert(rg35xxh_volume_buttons(BUTTON_X | BUTTON_VOL_UP) == (BUTTON_X | BUTTON_VOL_DOWN));
    }
    else if (scenario == 6)
    {
        device_count = 70;
        for (unsigned int index = 0; index < device_count; ++index) devices[index].capabilities = both;
        rg35xxh_volume_buttons(0); assert(live == 8 && opens == 8);
        fake_time = 5000;
        rg35xxh_volume_buttons(0); assert(live == 8 && opens == 16 && closes == 8);
    }
    else if (scenario == 7)
    {
        fake_time = UINT32_MAX - 1000;
        rg35xxh_volume_buttons(0);
        fake_time = 1000;
        rg35xxh_volume_buttons(0); assert(scans == 1);
        fake_time = 5000;
        rg35xxh_volume_buttons(0); assert(scans == 2);
    }
    else assert(false);
    rg35xxh_volume_close();
    assert(!live && opens == closes);
    puts("PASS: read-only volume state, bounded discovery and closure");
    return 0;
}
