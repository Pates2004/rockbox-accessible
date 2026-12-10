/* Native engine admission and readiness; keep IRQ instructions in a small TU.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "config.h"

/* Classic Thumb cannot encode the CPSR instructions. Keeping this unit in ARM
 * mode avoids making the allocator/file/Unicode adapters fall back to ARM too.
 * The ordinary compiler wrapper can still fall back for older compilers. */
#if defined(__arm__) && defined(__thumb__) && defined(ARM_ARCH) && \
    (ARM_ARCH == 4 || ARM_ARCH == 5) && !(CONFIG_PLATFORM & PLATFORM_HOSTED)
#pragma GCC push_options
#pragma GCC target("arm")
#define RB_ESPEAK_IRQ_GUARD __attribute__((noinline))
#else
#define RB_ESPEAK_IRQ_GUARD
#endif

#include "system.h"
#include "native_runtime.h"

static volatile int engine_busy;
static volatile int engine_ready;

RB_ESPEAK_IRQ_GUARD int rb_espeak_engine_acquire(void)
{
#if CONFIG_PLATFORM & PLATFORM_HOSTED
    return !__atomic_exchange_n(&engine_busy, 1, __ATOMIC_ACQUIRE);
#else
    int previous = disable_irq_save();
    int acquired = !engine_busy;
    if (acquired)
        engine_busy = 1;
    restore_irq(previous);
    return acquired;
#endif
}

RB_ESPEAK_IRQ_GUARD void rb_espeak_engine_release(void)
{
#if CONFIG_PLATFORM & PLATFORM_HOSTED
    __atomic_store_n(&engine_busy, 0, __ATOMIC_RELEASE);
#else
    int previous = disable_irq_save();
    engine_busy = 0;
    restore_irq(previous);
#endif
}

RB_ESPEAK_IRQ_GUARD int rb_espeak_engine_ready(void)
{
#if CONFIG_PLATFORM & PLATFORM_HOSTED
    return __atomic_load_n(&engine_ready, __ATOMIC_ACQUIRE);
#else
    int previous = disable_irq_save();
    int ready = engine_ready;
    restore_irq(previous);
    return ready;
#endif
}

RB_ESPEAK_IRQ_GUARD void rb_espeak_engine_mark_ready(void)
{
#if CONFIG_PLATFORM & PLATFORM_HOSTED
    __atomic_store_n(&engine_ready, 1, __ATOMIC_RELEASE);
#else
    int previous = disable_irq_save();
    engine_ready = 1;
    restore_irq(previous);
#endif
}

#if defined(__arm__) && defined(__thumb__) && defined(ARM_ARCH) && \
    (ARM_ARCH == 4 || ARM_ARCH == 5) && !(CONFIG_PLATFORM & PLATFORM_HOSTED)
#pragma GCC pop_options
#endif
