/* Shared, versioned editor service. Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef ACCESSIBILITY_BUTTON_EDITOR_H
#define ACCESSIBILITY_BUTTON_EDITOR_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum accessibility_action
{
    ACCESSIBILITY_ACTION_NONE,
    ACCESSIBILITY_ACTION_UP,
    ACCESSIBILITY_ACTION_DOWN,
    ACCESSIBILITY_ACTION_LEFT,
    ACCESSIBILITY_ACTION_RIGHT,
    ACCESSIBILITY_ACTION_OK,
    ACCESSIBILITY_ACTION_BACK,
    ACCESSIBILITY_ACTION_HOME,
    ACCESSIBILITY_ACTION_CONTEXT,
    ACCESSIBILITY_ACTION_VOLUP,
    ACCESSIBILITY_ACTION_VOLDOWN,
    ACCESSIBILITY_ACTION_BATTERY,
    ACCESSIBILITY_ACTION_LAUNCH,
    ACCESSIBILITY_ACTION_SHUTDOWN,
    ACCESSIBILITY_ACTION_LOCK,
    ACCESSIBILITY_ACTION_CURTAIN,
    ACCESSIBILITY_ACTION_TIME,
    ACCESSIBILITY_ACTION_TOGGLE_ESPEAK,
    ACCESSIBILITY_ACTION_TOGGLE_VOICE_FILES,
    ACCESSIBILITY_ACTION_TOGGLE_TOUCH,
    ACCESSIBILITY_ACTION_DATE,
    ACCESSIBILITY_ACTION_SUMMARY,
    ACCESSIBILITY_ACTION_FIRST,
    ACCESSIBILITY_ACTION_LAST,
    ACCESSIBILITY_ACTION_PAGE_FIRST,
    ACCESSIBILITY_ACTION_PAGE_LAST,
    ACCESSIBILITY_ACTION_SHORTCUT,
    ACCESSIBILITY_ACTION_COUNT,
    ACCESSIBILITY_ACTION_SYSTEM = ACCESSIBILITY_ACTION_COUNT
};

enum accessibility_control_flags
{
    ACCESSIBILITY_CONTROL_SHORTCUT = 1,
    ACCESSIBILITY_CONTROL_UNASSIGNED = 2,
    ACCESSIBILITY_CONTROL_VOLUME_UP = 4,
    ACCESSIBILITY_CONTROL_VOLUME_DOWN = 8,
    ACCESSIBILITY_CONTROL_POWER = 16
};

struct accessibility_control
{
    int button;
    int label;
    unsigned int flags;
};


struct simplelist_info;
struct opt_items;
struct accessibility_binding { unsigned int action, target; };
#define ACCESSIBILITY_BUTTON_EDITOR_VERSION 1u
struct accessibility_button_editor
{
    unsigned int version;
    size_t size;
    const struct accessibility_control *controls;
    unsigned int control_count;
    char *(*text)(int id);
    void (*speak)(int id, bool enqueue);
    void (*value)(int value, int unit, bool enqueue);
    int (*format)(char *buffer, size_t length, const char *format, ...);
    size_t (*length)(const char *text);
    void (*list_init)(struct simplelist_info *, char *, int, void *);
    bool (*list_show)(struct simplelist_info *);
    int (*default_action)(int button, int context, bool held_release);
    int (*action_label)(unsigned int action);
    unsigned int (*action_count)(void);
    unsigned int (*action_index)(unsigned int action);
    unsigned int (*action_at)(unsigned int index);
    bool (*choose)(const char *, int *, const struct opt_items *, int);
    struct accessibility_binding (*binding)(int context, unsigned int button, unsigned int slot);
    const char *(*launch_name)(unsigned int target);
    void (*speak_launch)(unsigned int target);
    int (*apply)(int context, unsigned int button, unsigned int slot, unsigned int action);
    int (*reset)(int context); /* -1 resets both profiles */
    unsigned int (*hold_time)(void);
    int (*edit_hold_time)(void);
    void (*session)(bool running);
};
const struct accessibility_button_editor *accessibility_button_editor_get(void);
int accessibility_controls_ui(const struct accessibility_button_editor *editor);
#endif
