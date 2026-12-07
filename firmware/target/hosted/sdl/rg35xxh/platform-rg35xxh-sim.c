/* Simulator: never inspect or control the PC's radios or system hardware.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "rg35xxh.h"
int rg35xxh_battery_percent(void) { return -1; }
int rg35xxh_process_id(void) { return 0; }
int rg35xxh_brightness_percent(void) { return -1; }
bool rg35xxh_set_brightness(int value) { (void)value; return false; }
bool rg35xxh_data_directory(char *path, size_t size) { (void)path; (void)size; return false; }
int rg35xxh_mounted_media(struct rg35xxh_media *media, int count) { (void)media; (void)count; return -1; }
bool rg35xxh_find_command(const char *name, char *path, size_t size)
{ (void)name; (void)path; (void)size; return false; }
bool rg35xxh_command_start(struct rg35xxh_command *command, const char *const *argv, unsigned timeout)
{ (void)command; (void)argv; (void)timeout; return false; }
bool rg35xxh_command_poll(struct rg35xxh_command *command) { (void)command; return true; }
void rg35xxh_command_cancel(struct rg35xxh_command *command) { (void)command; }
