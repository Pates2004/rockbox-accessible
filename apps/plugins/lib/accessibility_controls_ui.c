/* Accessible control editor UI, loaded only when opened.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "config.h"
#include "action.h"
#include "lang.h"
#include "list.h"
#include "menu.h"
#include "settings.h"
#include "talk.h"
#include "button.h"
#include "accessibility_buttons.h"
#include "accessibility_button_editor.h"

static const struct accessibility_button_editor *editor;
#define physical_controls (editor->controls)
#define ACCESSIBILITY_BUTTON_COUNT ((int)editor->control_count)
#define str editor->text
#define talk_id editor->speak
#define talk_value editor->value
#define snprintf editor->format
#define strlen editor->length
#define simplelist_info_init editor->list_init
#define simplelist_show_list editor->list_show
#define accessibility_default_button_action editor->default_action
#define accessibility_selectable_actions editor->action_count
#define accessibility_action_index editor->action_index
#define accessibility_action_at editor->action_at
#define accessibility_launch_name editor->launch_name
#define accessibility_playback_context(context) ((context) == CONTEXT_WPS)

static const int press_labels[ACCESSIBILITY_BUTTON_SLOT_COUNT] = {
    LANG_ACCESSIBILITY_SINGLE_PRESS, LANG_ACCESSIBILITY_DOUBLE_PRESS,
    LANG_ACCESSIBILITY_TRIPLE_PRESS, LANG_ACCESSIBILITY_HOLD
};

static int physical_label(unsigned int action)
{
    return action == ACCESSIBILITY_ACTION_SYSTEM ? LANG_ACCESSIBILITY_SYSTEM_DEFAULT :
        editor->action_label(action);
}

static int button_default_label(int button, unsigned int slot, int context, bool unassigned)
{
    if (BUTTON_IS_AUXILIARY(button))
        return LANG_ACCESSIBILITY_DEFAULT_NO_ACTION;
    unsigned int flags = 0;
    for (int index = 0; index < ACCESSIBILITY_BUTTON_COUNT; ++index)
        if (physical_controls[index].button == button) flags = physical_controls[index].flags;
    if (unassigned && (flags & ACCESSIBILITY_CONTROL_VOLUME_UP))
        return LANG_ACCESSIBILITY_VOLUME_UP;
    if (unassigned && (flags & ACCESSIBILITY_CONTROL_VOLUME_DOWN))
        return LANG_ACCESSIBILITY_VOLUME_DOWN;
    if ((flags & ACCESSIBILITY_CONTROL_POWER) && slot == ACCESSIBILITY_BUTTON_HOLD && context != CONTEXT_KEYBOARD)
        return LANG_ACCESSIBILITY_DEFAULT_POWER_HOLD;
    bool reader = context == (CONTEXT_CUSTOM | CONTEXT_CUSTOM2 | CONTEXT_STD);
    int action = accessibility_default_button_action(button |
        (slot == ACCESSIBILITY_BUTTON_HOLD ? BUTTON_REPEAT : BUTTON_REL), context, false);
    if (slot != ACCESSIBILITY_BUTTON_HOLD && (action == ACTION_NONE || action == ACTION_UNKNOWN))
        action = accessibility_default_button_action(button, context, false);
    switch (action)
    {
        case ACTION_STD_PREV:
        case ACTION_STD_PREVREPEAT:
            return reader ? LANG_ACCESSIBILITY_DEFAULT_TEXT_PREVIOUS : LANG_ACCESSIBILITY_UP;
        case ACTION_STD_NEXT:
        case ACTION_STD_NEXTREPEAT:
            return reader ? LANG_ACCESSIBILITY_DEFAULT_TEXT_NEXT : LANG_ACCESSIBILITY_DOWN;
        case ACTION_STD_OK:
            return reader ? LANG_ACCESSIBILITY_DEFAULT_TEXT_PAUSE : LANG_ACCESSIBILITY_ACTIVATE;
        case ACTION_STD_CANCEL:
            return LANG_BACK;
        case ACTION_STD_MENU:
            return LANG_MAIN_MENU;
        case ACTION_STD_CONTEXT:
            return LANG_ACCESSIBILITY_CONTEXT;
        case ACTION_SETTINGS_DEC:
            return reader ? LANG_ACCESSIBILITY_DEFAULT_RANGE_PREVIOUS : LANG_ACCESSIBILITY_DOWN;
        case ACTION_SETTINGS_INC:
            return reader ? LANG_ACCESSIBILITY_DEFAULT_RANGE_NEXT : LANG_ACCESSIBILITY_UP;
#ifdef HAVE_VOLUME_IN_LIST
        case ACTION_LIST_VOLUP:
#endif
        case ACTION_WPS_VOLUP:
            return LANG_ACCESSIBILITY_VOLUME_UP;
#ifdef HAVE_VOLUME_IN_LIST
        case ACTION_LIST_VOLDOWN:
#endif
        case ACTION_WPS_VOLDOWN:
            return LANG_ACCESSIBILITY_VOLUME_DOWN;
        case ACTION_WPS_PLAY:
            return LANG_ACCESSIBILITY_DEFAULT_MUSIC_PAUSE;
        case ACTION_WPS_SKIPPREV:
            return LANG_ACCESSIBILITY_DEFAULT_TRACK_PREVIOUS;
        case ACTION_WPS_SKIPNEXT:
            return LANG_ACCESSIBILITY_DEFAULT_TRACK_NEXT;
        case ACTION_WPS_SEEKBACK:
            return LANG_ACCESSIBILITY_DEFAULT_SEEK_BACK;
        case ACTION_WPS_SEEKFWD:
            return LANG_ACCESSIBILITY_DEFAULT_SEEK_FORWARD;
        case ACTION_KBD_UP:
            return LANG_ACCESSIBILITY_UP;
        case ACTION_KBD_DOWN:
            return LANG_ACCESSIBILITY_DOWN;
        case ACTION_KBD_LEFT:
            return LANG_ACCESSIBILITY_LEFT;
        case ACTION_KBD_RIGHT:
            return LANG_ACCESSIBILITY_RIGHT;
        case ACTION_KBD_CURSOR_LEFT:
            return LANG_ACCESSIBILITY_DEFAULT_CARET_LEFT;
        case ACTION_KBD_CURSOR_RIGHT:
            return LANG_ACCESSIBILITY_DEFAULT_CARET_RIGHT;
        case ACTION_KBD_SELECT:
            return LANG_ACCESSIBILITY_DEFAULT_INSERT;
        case ACTION_KBD_DONE:
            return LANG_ACCESSIBILITY_DEFAULT_FINISH;
        default:
            return LANG_ACCESSIBILITY_DEFAULT_NO_ACTION;
    }
}

static bool button_uses_default(unsigned int mapping, unsigned int slot)
{
    return mapping == ACCESSIBILITY_ACTION_SYSTEM || (mapping == ACCESSIBILITY_ACTION_NONE &&
        slot != ACCESSIBILITY_BUTTON_DOUBLE && slot != ACCESSIBILITY_BUTTON_TRIPLE);
}

/* Some target headers expose several names for the same physical key. Keep
 * stable stored indices, but only offer the first effective binding in UI. */
static int physical_visible_button(int selected)
{
    for (int button = 0; button < ACCESSIBILITY_BUTTON_COUNT; ++button)
    {
        bool duplicate = false;
        for (int previous = 0; previous < button; ++previous)
            if (physical_controls[previous].button == physical_controls[button].button)
                duplicate = true;
        if (!duplicate && selected-- == 0)
            return button;
    }
    return -1;
}

static int physical_visible_rows(void)
{
    int count = 0;
    while (physical_visible_button(count) >= 0)
        ++count;
    return count * ACCESSIBILITY_BUTTON_SLOT_COUNT;
}

static const char *button_guide_name(int selected, void *data, char *buffer, size_t length)
{
    if (selected < 0 || selected >= physical_visible_rows())
    {
        if (length)
            buffer[0] = '\0';
        return buffer;
    }
    unsigned int button = physical_visible_button(selected / ACCESSIBILITY_BUTTON_SLOT_COUNT);
    unsigned int slot = selected % ACCESSIBILITY_BUTTON_SLOT_COUNT;
    int label = button_default_label(physical_controls[button].button, slot, (int)(intptr_t)data, false);
    snprintf(buffer, length, "%s, %s: %s%s%s", str(physical_controls[button].label),
        str(press_labels[slot]),
        slot == ACCESSIBILITY_BUTTON_DOUBLE || slot == ACCESSIBILITY_BUTTON_TRIPLE ?
            (const char *)str(LANG_ACCESSIBILITY_DEFAULT_MULTICLICK) : "",
        slot == ACCESSIBILITY_BUTTON_DOUBLE || slot == ACCESSIBILITY_BUTTON_TRIPLE ? ": " : "",
        str(label));
    return buffer;
}

static int button_guide_speak(int selected, void *data)
{
    if (selected < 0 || selected >= physical_visible_rows())
        return 0;
    unsigned int button = physical_visible_button(selected / ACCESSIBILITY_BUTTON_SLOT_COUNT);
    unsigned int slot = selected % ACCESSIBILITY_BUTTON_SLOT_COUNT;
    talk_id(physical_controls[button].label, false);
    talk_id(press_labels[slot], true);
    if (slot == ACCESSIBILITY_BUTTON_DOUBLE || slot == ACCESSIBILITY_BUTTON_TRIPLE)
        talk_id(LANG_ACCESSIBILITY_DEFAULT_MULTICLICK, true);
    talk_id(button_default_label(physical_controls[button].button, slot, (int)(intptr_t)data, false), true);
    return 0;
}

static const int button_guide_context_labels[] = {
    LANG_ACCESSIBILITY_DEFAULT_MENUS, LANG_ACCESSIBILITY_DEFAULT_MUSIC,
    LANG_ACCESSIBILITY_DEFAULT_TEXT, LANG_ACCESSIBILITY_DEFAULT_KEYBOARD
};

static const char *button_guide_context_name(int selected, void *data, char *buffer, size_t length)
{
    (void)data;
    (void)buffer;
    (void)length;
    return str(button_guide_context_labels[selected]);
}

static int button_guide_context_speak(int selected, void *data)
{
    (void)data;
    talk_id(button_guide_context_labels[selected], false);
    return 0;
}

static int button_controls_guide(void)
{
    static const int contexts[] = {
        CONTEXT_STD, CONTEXT_WPS, CONTEXT_CUSTOM | CONTEXT_CUSTOM2 | CONTEXT_STD,
        CONTEXT_KEYBOARD
    };
    struct simplelist_info list;
    simplelist_info_init(&list, str(LANG_ACCESSIBILITY_CONTROLS_GUIDE),
        ARRAYLEN(contexts), NULL);
    list.get_name = button_guide_context_name;
    list.get_talk = button_guide_context_speak;
    if (simplelist_show_list(&list))
        return MENU_ATTACHED_USB;
    if (list.selection < 0 || (unsigned int)list.selection >= ARRAYLEN(contexts))
        return 0;
    int choice = list.selection;
    simplelist_info_init(&list, str(button_guide_context_labels[choice]),
        physical_visible_rows(),
        (void *)(intptr_t)contexts[choice]);
    list.get_name = button_guide_name;
    list.get_talk = button_guide_speak;
    return simplelist_show_list(&list) ? MENU_ATTACHED_USB : 0;
}

static const char *button_get_name(int selected, void *data, char *buffer, size_t length)
{
    if (!length)
        return buffer;
    int context = (int)(intptr_t)data;
    if (selected == physical_visible_rows())
        return str(LANG_RESET);
    unsigned int button = physical_visible_button(selected / ACCESSIBILITY_BUTTON_SLOT_COUNT);
    unsigned int slot = selected % ACCESSIBILITY_BUTTON_SLOT_COUNT;
    struct accessibility_binding binding = editor->binding(context, button, slot);
    unsigned int mapping = binding.action;
    unsigned int target = binding.target;
    snprintf(buffer, length, "%s, %s: %s", str(physical_controls[button].label),
        str(press_labels[slot]), str(physical_label(mapping)));
    if (button_uses_default(mapping, slot))
    {
        size_t used = strlen(buffer);
        snprintf(buffer + used, length - used, ", %s: %s",
            str(accessibility_playback_context(context) ? LANG_ACCESSIBILITY_DEFAULT_MUSIC :
                LANG_ACCESSIBILITY_DEFAULT_IN_MENU),
            str(button_default_label(physical_controls[button].button, slot, context,
                mapping == ACCESSIBILITY_ACTION_NONE)));
    }
    if (mapping == ACCESSIBILITY_ACTION_LAUNCH)
    {
        size_t used = strlen(buffer);
        snprintf(buffer + used, length - used, ", %s",
            accessibility_launch_name(target));
    }
    return buffer;
}

static int button_speak(int selected, void *data)
{
    int context = (int)(intptr_t)data;
    if (selected == physical_visible_rows())
        talk_id(LANG_RESET, false);
    else
    {
        unsigned int button = physical_visible_button(selected / ACCESSIBILITY_BUTTON_SLOT_COUNT);
        unsigned int slot = selected % ACCESSIBILITY_BUTTON_SLOT_COUNT;
        struct accessibility_binding binding = editor->binding(context, button, slot);
        unsigned int mapping = binding.action;
        talk_id(physical_controls[button].label, false);
        talk_id(press_labels[slot], true);
        talk_id(physical_label(mapping), true);
        if (button_uses_default(mapping, slot))
        {
            talk_id(accessibility_playback_context(context) ? LANG_ACCESSIBILITY_DEFAULT_MUSIC :
                LANG_ACCESSIBILITY_DEFAULT_IN_MENU, true);
            if (slot == ACCESSIBILITY_BUTTON_DOUBLE || slot == ACCESSIBILITY_BUTTON_TRIPLE)
                talk_id(LANG_ACCESSIBILITY_DEFAULT_MULTICLICK, true);
            talk_id(button_default_label(physical_controls[button].button, slot, context,
                mapping == ACCESSIBILITY_ACTION_NONE), true);
        }
        if (mapping == ACCESSIBILITY_ACTION_LAUNCH)
            editor->speak_launch(binding.target);
    }
    return 0;
}

static int accessibility_button_profile_menu(int context)
{
    int selection = 0;
    while (true)
    {
        struct simplelist_info list;
        simplelist_info_init(&list, str(accessibility_playback_context(context) ?
            LANG_ACCESSIBILITY_PLAYBACK_ACTIONS : LANG_ACCESSIBILITY_INTERFACE_ACTIONS),
            physical_visible_rows() + 1,
            (void *)(intptr_t)context);
        list.selection = selection;
        list.get_name = button_get_name;
        list.get_talk = button_speak;
        if (simplelist_show_list(&list))
            return MENU_ATTACHED_USB;
        selection = list.selection;
        if (selection < 0)
            return 0;
        int result;
        if (selection == physical_visible_rows())
            result = editor->reset(context);
        else
        {
            unsigned int button = physical_visible_button(selection / ACCESSIBILITY_BUTTON_SLOT_COUNT);
            unsigned int slot = selection % ACCESSIBILITY_BUTTON_SLOT_COUNT;
            unsigned int action_count = accessibility_selectable_actions();
            struct opt_items options[ACCESSIBILITY_ACTION_COUNT + 1];
            for (unsigned int action = 0; action < action_count; ++action)
            {
                int label = physical_label(accessibility_action_at(action));
                options[action] = (struct opt_items){
                    (const unsigned char *)str(label), label
                };
            }
            options[action_count] = (struct opt_items){
                (const unsigned char *)str(LANG_ACCESSIBILITY_SYSTEM_DEFAULT),
                LANG_ACCESSIBILITY_SYSTEM_DEFAULT
            };
            int choice = accessibility_action_index(editor->binding(context, button, slot).action);
            if ((unsigned int)choice >= action_count)
                choice = action_count;
            if (editor->choose(str(physical_controls[button].label), &choice, options,
                action_count + 1))
                return MENU_ATTACHED_USB;
            if ((unsigned int)choice == action_count)
                choice = ACCESSIBILITY_ACTION_SYSTEM;
            else
                choice = accessibility_action_at(choice);
            result = editor->apply(context, button, slot, choice);
        }
        if (result == MENU_ATTACHED_USB)
            return result;
    }
}

static const int button_root_labels[] = {
    LANG_ACCESSIBILITY_INTERFACE_ACTIONS, LANG_ACCESSIBILITY_PLAYBACK_ACTIONS,
    LANG_ACCESSIBILITY_HOLD_TIME, LANG_RESET, LANG_ACCESSIBILITY_CONTROLS_GUIDE
};

static const char *button_root_name(int selected, void *data, char *buffer, size_t length)
{
    (void)data;
    if (selected == 2)
    {
        snprintf(buffer, length, "%s: %u ms", str(button_root_labels[selected]),
                 editor->hold_time());
        return buffer;
    }
    return str(button_root_labels[selected]);
}

static int button_root_speak(int selected, void *data)
{
    (void)data;
    talk_id(button_root_labels[selected], false);
    if (selected == 2)
        talk_value(editor->hold_time(), UNIT_MS, true);
    return 0;
}

static int button_editor_menu(void)
{
    int selection = 0;
    while (true)
    {
        struct simplelist_info list;
        simplelist_info_init(&list, str(LANG_ACCESSIBILITY_BUTTONS), ARRAYLEN(button_root_labels), NULL);
        list.selection = selection;
        list.get_name = button_root_name;
        list.get_talk = button_root_speak;
        if (simplelist_show_list(&list))
            return MENU_ATTACHED_USB;
        selection = list.selection;
        if (selection < 0)
            return 0;
        int result = 0;
        if (selection == 0 || selection == 1)
            result = accessibility_button_profile_menu(selection ? CONTEXT_WPS : CONTEXT_STD);
        else if (selection == 4)
            result = button_controls_guide();
        else if (selection == 2)
            result = editor->edit_hold_time();
        else if (selection == 3)
            result = editor->reset(-1);
        if (result == MENU_ATTACHED_USB)
            return result;
    }
}

int accessibility_controls_ui(const struct accessibility_button_editor *service)
{
    if (!service || service->version != ACCESSIBILITY_BUTTON_EDITOR_VERSION ||
        service->size != sizeof(*service))
        return 0;
    editor = service;
    editor->session(true);
    int result = button_editor_menu();
    editor->session(false);
    editor = NULL;
    return result;
}

#undef physical_controls
#undef ACCESSIBILITY_BUTTON_COUNT
#undef str
#undef talk_id
#undef talk_value
#undef snprintf
#undef strlen
#undef simplelist_info_init
#undef simplelist_show_list
#undef accessibility_default_button_action
#undef accessibility_selectable_actions
#undef accessibility_action_index
#undef accessibility_action_at
#undef accessibility_launch_name
#undef accessibility_playback_context
