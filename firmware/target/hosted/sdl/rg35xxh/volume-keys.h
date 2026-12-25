/* Optional Linux multimedia-key input for hosted RG35XX H.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef RG35XXH_VOLUME_KEYS_H
#define RG35XXH_VOLUME_KEYS_H
#if defined(RG35XXH) && defined(__linux__) && !defined(SIMULATOR)
unsigned int rg35xxh_volume_buttons(unsigned int buttons);
void rg35xxh_volume_close(void);
#else
static inline unsigned int rg35xxh_volume_buttons(unsigned int buttons)
{ return buttons; }
static inline void rg35xxh_volume_close(void) {}
#endif
#endif
