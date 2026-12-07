/* Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef RG35XXH_PLATFORM_H
#define RG35XXH_PLATFORM_H
#include <stdbool.h>
#include <stddef.h>
#define RG35XXH_PATH_MAX 512
#define RG35XXH_COMMAND_OUTPUT 16384
#define RG35XXH_MAX_MEDIA 16
struct rg35xxh_media {
    char path[RG35XXH_PATH_MAX];
    int kind; /* 1: first microSD, 2: second microSD, 3: USB */
};
/* Missing/malformed battery values are -1, never a manufactured percentage. */
int rg35xxh_battery_percent(void);
int rg35xxh_process_id(void);
int rg35xxh_brightness_percent(void);
bool rg35xxh_set_brightness(int percent);
bool rg35xxh_data_directory(char *path, size_t size);
int rg35xxh_mounted_media(struct rg35xxh_media *media, int count);
bool rg35xxh_find_command(const char *name, char *path, size_t size);

/* One owned process at a time; the UI polls without blocking Rockbox's
 * scheduler. All arguments are passed separately, never through a shell. */
struct rg35xxh_command {
    int pid, fd, exit_code;
    unsigned long long deadline_ms, cancel_ms;
    bool active, cancelled, timed_out, overflow, reaped, eof, io_error;
    size_t length;
    char output[RG35XXH_COMMAND_OUTPUT];
};
bool rg35xxh_command_start(struct rg35xxh_command *command,
                          const char *const *argv, unsigned timeout_ms);
bool rg35xxh_command_poll(struct rg35xxh_command *command);
void rg35xxh_command_cancel(struct rg35xxh_command *command);
#endif
