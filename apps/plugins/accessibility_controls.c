/* Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "plugin.h"
#include "menu.h"
#include "accessibility_button_editor.h"

enum plugin_status plugin_start(const void *parameter)
{
    (void)parameter;
    const struct accessibility_button_editor *service = rb->accessibility_button_editor_get();
    if (!service || service->version != ACCESSIBILITY_BUTTON_EDITOR_VERSION ||
        service->size != sizeof(*service))
        return PLUGIN_ERROR;
    return accessibility_controls_ui(service) == MENU_ATTACHED_USB ? PLUGIN_USB_CONNECTED : PLUGIN_OK;
}
