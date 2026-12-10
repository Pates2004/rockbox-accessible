/* Spoken system integration; the console OS remains the hardware owner.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include <stdbool.h>
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "config.h"
#include "action.h"
#include "gui/list.h"
#include "kernel.h"
#include "keyboard.h"
#include "lang.h"
#include "menu.h"
#include "misc.h"
#include "rg35xxh.h"
#include "settings.h"
#include "splash.h"
#include "talk.h"
#include "tree.h"
#ifdef HAVE_ESPEAK
#include "tts.h"
#include "voice_thread.h"
#endif
#include "yesno.h"

#define RG_ROWS 64
static struct rg35xxh_command command;
static struct { char label[256]; char value[RG35XXH_PATH_MAX]; } rows[RG_ROWS];
static int row_count;
static bool rows_truncated;
static struct rg35xxh_media media[RG35XXH_MAX_MEDIA];

static void rows_reset(void)
{
    row_count = 0;
    rows_truncated = false;
}

static void result_message(int id)
{
    talk_id(id, false);
    splashf_silent(HZ, "%s", str(id));
#ifdef HAVE_ESPEAK
    /* A following list redraw must not cut off the result announcement.
     * Keep dismissal responsive even at a slow synthesis rate. */
    long deadline = current_tick + 10 * HZ;
    while (tts_output_uses_synthesis() && TIME_BEFORE(current_tick, deadline))
    {
        struct voice_pcm_progress progress;
        voice_pcm_get_progress(&progress);
        if (!tts_is_busy() && progress.elapsed_us >= progress.end_us)
            break;
        int action = get_action(CONTEXT_STD, HZ / 10);
        if (action == ACTION_STD_CANCEL || action == ACTION_STD_MENU || action == SYS_USB_CONNECTED)
            break;
        default_event_handler(action);
    }
#endif
}

static const char *service(const char *current, const char *legacy)
{
    char path[RG35XXH_PATH_MAX];
    if (rg35xxh_find_command(current, path, sizeof(path))) return current;
    if (legacy && rg35xxh_find_command(legacy, path, sizeof(path))) return legacy;
    return NULL;
}

static bool run_mode(const char *const *argv, unsigned timeout, bool announce, bool report_error)
{
    if (!command.active) memset(&command, 0, sizeof(command));
    if (!argv[0] || !rg35xxh_command_start(&command, argv, timeout))
    {
        if (report_error) result_message(LANG_RG_UNAVAILABLE);
        return false;
    }
    talk_id(LANG_WAIT, false);
    splashf_silent(0, "%s", str(LANG_WAIT));
    int deferred_system_event = 0;
    while (!rg35xxh_command_poll(&command))
    {
        int action = get_action(CONTEXT_STD, HZ / 10);
        if (action == ACTION_STD_CANCEL || action == ACTION_STD_MENU || action == SYS_USB_CONNECTED)
            rg35xxh_command_cancel(&command);
        else if (action == SYS_POWEROFF)
        {
            /* Reap the short-lived command before shutting down the app. */
            deferred_system_event = action;
            rg35xxh_command_cancel(&command);
        }
        else default_event_handler(action);
    }
    if (deferred_system_event) default_event_handler(deferred_system_event);
    bool ok = !command.cancelled && !command.overflow && !command.io_error && command.reaped && command.exit_code == 0;
    if (!ok && (report_error || command.cancelled || command.overflow || command.io_error))
        result_message(command.timed_out ? LANG_RG_TIMEOUT : command.overflow || command.io_error ? LANG_RG_FAILED : command.cancelled ? LANG_RG_CANCELLED : LANG_RG_FAILED);
    else if (announce) result_message(LANG_RG_DONE);
    return ok;
}

static bool run(const char *const *argv, unsigned timeout, bool announce)
{
    return run_mode(argv, timeout, announce, true);
}

static bool query(const char *const *argv, unsigned timeout)
{
    return run_mode(argv, timeout, false, false);
}

static void row_add(const char *label, const char *value)
{
    if (row_count == RG_ROWS || (value && strlen(value) >= sizeof(rows[0].value)))
    { rows_truncated = true; return; }
    size_t length = strlen(label);
    if (length >= sizeof(rows[0].label))
    {
        length = sizeof(rows[0].label) - 1;
        while (length && ((unsigned char)label[length] & 0xc0) == 0x80) --length;
    }
    memcpy(rows[row_count].label, label, length);
    rows[row_count].label[length] = '\0';
    snprintf(rows[row_count].value, sizeof(rows[row_count].value), "%s", value ? value : label);
    ++row_count;
}

static const char *row_name(int selected, void *data, char *buffer, size_t size)
{
    (void)data; (void)buffer; (void)size;
    return selected >= 0 && selected < row_count ? rows[selected].label : "";
}

static int row_talk(int selected, void *data)
{
    (void)data;
    if (selected < 0 || selected >= row_count) return 0;
#ifdef HAVE_ESPEAK
    if (tts_output_uses_synthesis()) return tts_speak(rows[selected].label, strlen(rows[selected].label), false);
#endif
    return talk_spell(rows[selected].label, false);
}

static int choose_at(int title, int initial)
{
    if (!row_count)
    {
        result_message(rows_truncated ? LANG_RG_TRUNCATED : LANG_RG_EMPTY);
        rows_truncated = false;
        return -1;
    }
    if (rows_truncated) result_message(LANG_RG_TRUNCATED);
    rows_truncated = false;
    struct simplelist_info info;
    simplelist_info_init(&info, str(title), row_count, NULL);
    info.get_name = row_name;
    info.get_talk = row_talk;
    info.scroll_all = true;
    info.selection = initial >= 0 && initial < row_count ? initial : 0;
    return simplelist_show_list(&info) ? -1 : info.selection;
}

static int choose(int title) { return choose_at(title, 0); }

static int choose_labels(int title, const int *labels, int count, int initial)
{
    rows_reset();
    for (int i = 0; i < count; ++i) row_add(str(labels[i]), NULL);
    return choose_at(title, initial);
}

static void system_info(void)
{
    rows_reset();
    char text[256];
    const char *os = getenv("ROCKBOX_CFW");
    snprintf(text, sizeof(text), "%s: %s", str(LANG_RG_OS), os ? os : (const char *)str(LANG_RG_UNAVAILABLE));
    row_add(text, NULL);
    int battery = rg35xxh_battery_percent();
    if (battery >= 0) snprintf(text, sizeof(text), "%s: %d%%", str(LANG_RG_BATTERY), battery);
    else snprintf(text, sizeof(text), "%s: %s", str(LANG_RG_BATTERY), str(LANG_RG_UNAVAILABLE));
    row_add(text, NULL);
    int brightness = rg35xxh_brightness_percent();
    if (brightness >= 0) snprintf(text, sizeof(text), "%s: %d%%", str(LANG_RG_BRIGHTNESS), brightness);
    else snprintf(text, sizeof(text), "%s: %s", str(LANG_RG_BRIGHTNESS), str(LANG_RG_UNAVAILABLE));
    row_add(text, NULL);
    choose(LANG_RG_INFO);
}

static int bluetooth_state(void)
{
    const char *argv[] = {"bluetoothctl", "show", NULL};
    if (query(argv, 10000))
        return strstr(command.output, "Powered: yes") ? 1 : strstr(command.output, "Powered: no") ? 0 : -1;
    if (command.cancelled) return -1;
    /* A CFW can stop bluetoothd when turning Bluetooth off. HCI flags remain
     * observable without that daemon; absent/unknown hardware is not fake Off. */
    const char *hci[] = {"hciconfig", "hci0", NULL};
    if (!query(hci, 10000)) return -1;
    return strstr(command.output, "DOWN") ? 0 : strstr(command.output, "UP RUNNING") ? 1 : -1;
}

static void power_message(int state)
{
    if (!command.cancelled)
        result_message(state == 1 ? LANG_ON : state == 0 ? LANG_OFF : LANG_RG_UNAVAILABLE);
}

static void bluetooth_status(void) { power_message(bluetooth_state()); }

static void bluetooth_power(bool enabled)
{
    const char *helper = service("knulli-bluetooth", "batocera-bluetooth");
    if (!helper) helper = service("rocknix-bluetooth", NULL);
    const char *muos = service("/opt/muos/script/init/S75bluetooth.sh", NULL);
    bool stopped = false;
    if (!helper && muos)
    {
        const char *start[] = {muos, enabled ? "start" : "stop", NULL};
        if (!run(start, 60000, false)) return;
        stopped = !enabled;
    }
    const char *argv[] = {helper ? helper : "bluetoothctl",
        helper ? (enabled ? "enable" : "disable") : "power",
        helper ? NULL : (enabled ? "on" : "off"), NULL};
    if (stopped || run(argv, 30000, false))
    {
        int state = bluetooth_state();
        if (command.cancelled) return;
        if (state < 0) result_message(LANG_RG_UNAVAILABLE);
        else if (state != (int)enabled) result_message(LANG_RG_FAILED);
        else power_message(state);
    }
}

static bool valid_address(const char *text)
{
    if (strlen(text) != 17) return false;
    for (int i = 0; i < 17; ++i)
        if (i % 3 == 2 ? text[i] != ':' : !((text[i] >= '0' && text[i] <= '9') ||
            (text[i] >= 'A' && text[i] <= 'F') || (text[i] >= 'a' && text[i] <= 'f'))) return false;
    return true;
}

static void bluetooth_devices(void)
{
    const char *query[] = {"bluetoothctl", "devices", NULL};
    if (!run(query, 10000, false)) return;
    rows_reset();
    char *save, *line = strtok_r(command.output, "\r\n", &save);
    while (line)
    {
        if (!strncmp(line, "Device ", 7) && strlen(line) >= 25)
        {
            char address[18]; memcpy(address, line + 7, 17); address[17] = '\0';
            if (valid_address(address)) row_add(line[24] == ' ' && line[25] ? line + 25 : address, address);
        }
        line = strtok_r(NULL, "\r\n", &save);
    }
    int selected = choose(LANG_RG_DEVICES);
    if (selected < 0) return;
    char address[18]; snprintf(address, sizeof(address), "%s", rows[selected].value);
    if (!valid_address(address)) return;
    const int labels[] = {LANG_RG_CONNECT, LANG_RG_DISCONNECT, LANG_RG_PAIR, LANG_RG_FORGET};
    int action = choose_labels(LANG_RG_BLUETOOTH, labels, 4, 0);
    if (action < 0 || action > 3) return;
    const char *verbs[] = {"connect", "disconnect", "pair", "remove"};
    if (action == 3)
    {
        const char *lines[] = {str(LANG_RG_FORGET), address};
        struct text_message message = {lines, 2};
        if (gui_syncyesno_run(&message, NULL, NULL) != YESNO_YES) return;
    }
    const char *argv[] = {"bluetoothctl", "--agent=NoInputNoOutput", "--timeout", "30", verbs[action], address, NULL};
    if (!run(argv, 40000, false)) return;
    if (action == 2)
    {
        const char *trust[] = {"bluetoothctl", "trust", address, NULL};
        if (!run(trust, 10000, false)) return;
    }
    if (action < 3)
    {
        const char *info[] = {"bluetoothctl", "info", address, NULL};
        if (!run(info, 10000, false)) return;
        bool confirmed = action == 0 ? strstr(command.output, "Connected: yes") != NULL :
            action == 1 ? strstr(command.output, "Connected: no") != NULL :
            strstr(command.output, "Paired: yes") && strstr(command.output, "Trusted: yes");
        if (!confirmed) { result_message(LANG_RG_FAILED); return; }
    }
    else
    {
        if (!run(query, 10000, false)) return;
        char device[32]; snprintf(device, sizeof(device), "Device %s ", address);
        if (strstr(command.output, device)) { result_message(LANG_RG_FAILED); return; }
    }
    const char *helper = service("knulli-bluetooth", "batocera-bluetooth");
    if (!helper) helper = service("rocknix-bluetooth", NULL);
    if (helper && action >= 2)
    {
        const char *save[] = {helper, "save", NULL};
        if (!run(save, 15000, false)) return;
    }
    result_message(LANG_RG_DONE);
}

static void bluetooth_menu(void)
{
    const int labels[] = {LANG_RG_STATUS, LANG_RG_ENABLE, LANG_RG_DISABLE, LANG_RG_SCAN, LANG_RG_DEVICES};
    int selected = 0;
    while ((selected = choose_labels(LANG_RG_BLUETOOTH, labels, 5, selected)) >= 0)
    {
        if (selected == 0) bluetooth_status();
        else if (selected == 1 || selected == 2) bluetooth_power(selected == 1);
        else if (selected == 3)
        {
            const char *argv[] = {"bluetoothctl", "--timeout", "12", "scan", "on", NULL};
            if (run(argv, 20000, false)) bluetooth_devices();
        }
        else bluetooth_devices();
    }
}

static int wifi_state(void);

static void wifi_power(bool enabled)
{
    const char *helper = service("knulli-wifi", "batocera-wifi");
    const char *manager = service("nmcli", "connmanctl");
    bool nm = manager && !strcmp(manager, "nmcli");
    const char *argv[] = {helper ? helper : manager,
        helper ? (enabled ? "enable" : "disable") : nm ? "radio" : (enabled ? "enable" : "disable"),
        helper ? NULL : "wifi", helper || !nm ? NULL : (enabled ? "on" : "off"), NULL};
    if (run(argv, 60000, false))
    {
        int state = wifi_state();
        if (command.cancelled) return;
        if (state < 0) result_message(LANG_RG_UNAVAILABLE);
        else if (state != (int)enabled) result_message(LANG_RG_FAILED);
        else power_message(state);
    }
}

static int wifi_state(void)
{
    bool nm = !service("knulli-wifi", "batocera-wifi") && service("nmcli", NULL) != NULL;
    const char *argv[] = {nm ? "nmcli" : "connmanctl", nm ? "radio" : "technologies", nm ? "wifi" : NULL, NULL};
    if (!query(argv, 10000)) return -1;
    if (nm) return strstr(command.output, "enabled") ? 1 : strstr(command.output, "disabled") ? 0 : -1;
    else
    {
        const char *wifi = strstr(command.output, "/wifi");
        const char *next = wifi ? strstr(wifi, "/net/connman/technology/") : NULL;
        const char *on = wifi ? strstr(wifi, "Powered = True") : NULL;
        const char *off = wifi ? strstr(wifi, "Powered = False") : NULL;
        return on && (!next || on < next) ? 1 : off && (!next || off < next) ? 0 : -1;
    }
}

static bool wifi_connected(const char *ssid, bool nm)
{
    const char *argv[] = {nm ? "nmcli" : "connmanctl", nm ? "--escape" : "services",
        nm ? "no" : NULL, nm ? "-t" : NULL, nm ? "-f" : NULL,
        nm ? "ACTIVE,SSID" : NULL, nm ? "device" : NULL, nm ? "wifi" : NULL, nm ? "list" : NULL, NULL};
    if (!query(argv, 10000)) return false;
    char encoded[65];
    size_t length = strlen(ssid);
    if (!length || length > 32) return false;
    for (size_t i = 0; i < length; ++i)
        snprintf(encoded + i * 2, 3, "%02x", (unsigned char)ssid[i]);
    char *save, *line = strtok_r(command.output, "\r\n", &save);
    while (line)
    {
        if (nm)
        {
            if (!strncmp(line, "yes:", 4) && !strcmp(line + 4, ssid)) return true;
        }
        else if (strlen(line) > 3 && (line[2] == 'O' || line[2] == 'R'))
        {
            /* ConnMan's ready/online flags and the exact encoded SSID in the
             * final service identifier, never another interface's IP address. */
            const char *identifier = strrchr(line, ' ');
            if (identifier) ++identifier;
            const char *name = identifier && !strncmp(identifier, "wifi_", 5) ? strchr(identifier + 5, '_') : NULL;
            if (name)
            {
                ++name;
                size_t i = 0;
                while (i < length * 2 && name[i] && tolower((unsigned char)name[i]) == encoded[i]) ++i;
                if (i == length * 2 && name[i] == '_') return true;
            }
        }
        line = strtok_r(NULL, "\r\n", &save);
    }
    return false;
}

static void wifi_connect(const char *network)
{
    const char *helper = service("knulli-wifi", "batocera-wifi");
    bool nm = !helper && service("nmcli", NULL);
    if (!helper && !nm) { result_message(LANG_RG_UNAVAILABLE); return; }
    char ssid[129] = "", password[129] = "";
    if (network) snprintf(ssid, sizeof(ssid), "%s", network);
    talk_id(LANG_RG_SSID, false); splashf_silent(0, "%s", str(LANG_RG_SSID));
    if (kbd_input(ssid, sizeof(ssid), NULL) < 0 || !ssid[0]) return;
    if (strlen(ssid) > 32) { result_message(LANG_RG_FAILED); return; }
    talk_id(LANG_RG_PASSWORD, false); splashf_silent(0, "%s", str(LANG_RG_PASSWORD));
    if (kbd_input(password, sizeof(password), NULL) >= 0)
    {
        bool configured;
        if (helper)
        {
            const char *argv[] = {helper, "enable", ssid, password, NULL};
            configured = run(argv, 60000, false);
        }
        else
        {
            const char *argv[] = {"nmcli", "--wait", "40", "device", "wifi", "connect", ssid,
                                 password[0] ? "password" : NULL, password[0] ? password : NULL, NULL};
            configured = run(argv, 50000, false);
        }
        if (configured)
        {
            bool connected = wifi_connected(ssid, nm);
            if (!command.cancelled) result_message(connected ? LANG_RG_DONE : LANG_RG_FAILED);
        }
    }
    volatile char *secret = password;
    for (size_t i = 0; i < sizeof(password); ++i) secret[i] = 0;
}

static void wifi_networks(void)
{
    const char *helper = service("knulli-wifi", "batocera-wifi");
    const char *argv[] = {helper ? helper : "nmcli", helper ? "scanlist" : "--escape",
        helper ? NULL : "no", helper ? NULL : "-g", helper ? NULL : "SSID",
        helper ? NULL : "device", helper ? NULL : "wifi", helper ? NULL : "list", NULL};
    if (!run(argv, 30000, false)) return;
    rows_reset();
    char *save, *line = strtok_r(command.output, "\r\n", &save);
    while (line)
    {
        bool duplicate = false;
        for (int i = 0; i < row_count; ++i) if (!strcmp(rows[i].value, line)) duplicate = true;
        if (*line && strlen(line) <= 32 && !duplicate) row_add(line, line);
        line = strtok_r(NULL, "\r\n", &save);
    }
    int selected = choose(LANG_RG_NETWORKS);
    if (selected >= 0)
    {
        char ssid[33]; snprintf(ssid, sizeof(ssid), "%s", rows[selected].value);
        wifi_connect(ssid);
    }
}

static void wifi_menu(void)
{
    const int labels[] = {LANG_RG_STATUS, LANG_RG_ENABLE, LANG_RG_DISABLE, LANG_RG_NETWORKS, LANG_RG_CONNECT};
    int selected = 0;
    while ((selected = choose_labels(LANG_RG_WIFI, labels, 5, selected)) >= 0)
    {
        if (selected == 0) power_message(wifi_state());
        else if (selected == 1 || selected == 2) wifi_power(selected == 1);
        else if (selected == 3) wifi_networks();
        else wifi_connect(NULL);
    }
}

static void audio_output(void)
{
    const char *helper = service("knulli-audio", "batocera-audio");
    const char *argv[] = {helper ? helper : "pactl", "list", helper ? NULL : "short", helper ? NULL : "sinks", NULL};
    if (!run(argv, 10000, false)) return;
    rows_reset();
    char *save, *line = strtok_r(command.output, "\r\n", &save);
    while (line)
    {
        char *tab = strchr(line, '\t');
        if (tab)
        {
            *tab++ = '\0';
            if (helper) row_add(tab, line);
            else
            {
                char *end = strchr(tab, '\t');
                if (end) *end = '\0';
                row_add(tab, tab);
            }
        }
        line = strtok_r(NULL, "\r\n", &save);
    }
    int selected = choose(LANG_RG_OUTPUTS);
    if (selected >= 0)
    {
        char output[RG35XXH_PATH_MAX];
        snprintf(output, sizeof(output), "%s", rows[selected].value);
        const char *set[] = {helper ? helper : "pactl", helper ? "set" : "set-default-sink", rows[selected].value, NULL};
        if (!run(set, 15000, false)) return;
        if (!service("pactl", NULL)) { result_message(LANG_RG_DONE); return; }
        const char *info[] = {"pactl", "info", NULL};
        if (!run(info, 10000, false)) return;
        const char *current = strstr(command.output, "Default Sink: ");
        if (!current) { result_message(LANG_RG_FAILED); return; }
        current += strlen("Default Sink: ");
        size_t length = strcspn(current, "\r\n");
        if (!length || length >= sizeof(output)) { result_message(LANG_RG_FAILED); return; }
        if ((!helper || strcmp(output, "auto")) &&
            (length != strlen(output) || strncmp(output, current, length)))
        { result_message(LANG_RG_FAILED); return; }
        memcpy(output, current, length); output[length] = '\0';
        const char *inputs[] = {"pactl", "list", "sink-inputs", NULL};
        if (!run(inputs, 10000, false)) return;
        /* Move only this application's stream, including its mixed Talkbox.
         * Changing the default alone leaves already playing audio on the old sink. */
        unsigned owned[16], count = 0, index = 0;
        bool have_index = false;
        char *save, *line = strtok_r(command.output, "\r\n", &save);
        while (line)
        {
            if (!strncmp(line, "Sink Input #", 12))
                have_index = sscanf(line + 12, "%u", &index) == 1;
            const char *property = line + strspn(line, " \t");
            char expected[64];
            snprintf(expected, sizeof(expected), "application.process.id = \"%d\"", rg35xxh_process_id());
            if (have_index && !strcmp(property, expected))
            {
                if (count == sizeof(owned) / sizeof(owned[0])) { result_message(LANG_RG_FAILED); return; }
                owned[count++] = index;
                have_index = false;
            }
            line = strtok_r(NULL, "\r\n", &save);
        }
        for (unsigned i = 0; i < count; ++i)
        {
            char identifier[16]; snprintf(identifier, sizeof(identifier), "%u", owned[i]);
            const char *move[] = {"pactl", "move-sink-input", identifier, output, NULL};
            if (!run(move, 10000, false)) return;
        }
        result_message(LANG_RG_DONE);
    }
}

static int mounted_media(void)
{
    int count = rg35xxh_mounted_media(media, RG35XXH_MAX_MEDIA);
    if (count < 0) { result_message(LANG_RG_UNAVAILABLE); return 0; }
    rows_reset();
    for (int i = 0; i < count; ++i)
    {
        char label[256];
        snprintf(label, sizeof(label), "%s: %s", str(media[i].kind == 1 ? LANG_RG_SD1 : media[i].kind == 2 ? LANG_RG_SD2 : LANG_RG_USB), media[i].path);
        row_add(label, media[i].path);
    }
    int selected = choose(LANG_RG_MEDIA);
    if (selected >= 0)
    {
        char path[RG35XXH_PATH_MAX];
        snprintf(path, sizeof(path), "%s", rows[selected].value);
        struct browse_context browse = {.dirfilter = SHOW_ALL, .flags = BROWSE_DIRFILTER, .root = path};
        return rockbox_browse(&browse);
    }
    return 0;
}

int rg35xxh_platform_menu(void)
{
    const int labels[] = {LANG_RG_INFO, LANG_RG_BLUETOOTH, LANG_RG_WIFI, LANG_RG_OUTPUTS, LANG_RG_MEDIA};
    int selected = 0;
    while ((selected = choose_labels(LANG_RG_PLATFORM, labels, 5, selected)) >= 0)
    {
        if (selected == 0) system_info();
        else if (selected == 1) bluetooth_menu();
        else if (selected == 2) wifi_menu();
        else if (selected == 3) audio_output();
        else if (mounted_media() == MENU_ATTACHED_USB) return MENU_ATTACHED_USB;
    }
    return 0;
}
