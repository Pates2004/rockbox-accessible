/* Hosted hardware services for RG35XX H. No raw device register accesses.
 * Copyright (C) 2026 Patryk (Pates2004)
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#define _POSIX_C_SOURCE 200809L
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "rg35xxh.h"
extern char **environ;

int rg35xxh_process_id(void) { return (int)getpid(); }

static const char *sysfs_root(void)
{
#ifdef RG35XXH_PLATFORM_TEST
    const char *root = getenv("RG35XXH_TEST_SYSFS");
    if (root) return root;
#endif
    return "/sys";
}

static bool read_text(const char *path, char *text, size_t size)
{
    FILE *file = fopen(path, "r");
    if (!file) return false;
    bool ok = fgets(text, size, file) != NULL;
    if (ok && !strchr(text, '\n') && !feof(file)) ok = false;
    fclose(file);
    if (ok) text[strcspn(text, "\r\n")] = '\0';
    return ok;
}

static int read_number(const char *path, int maximum)
{
    char text[64], *end;
    if (!read_text(path, text, sizeof(text))) return -1;
    errno = 0;
    long value = strtol(text, &end, 10);
    if (errno || end == text || *end || value < 0 || value > maximum) return -1;
    return (int)value;
}

static bool find_attribute(const char *directory, const char *attribute,
                           const char *type, char *path, size_t size)
{
    char pattern[RG35XXH_PATH_MAX], kind[64], candidate[RG35XXH_PATH_MAX];
    glob_t matches = {0};
    snprintf(pattern, sizeof(pattern), "%s/class/%s/*", sysfs_root(), directory);
    bool found = false;
    if (glob(pattern, 0, NULL, &matches) == 0)
        for (size_t i = 0; i < matches.gl_pathc; ++i)
        {
            if (type)
            {
                snprintf(candidate, sizeof(candidate), "%s/type", matches.gl_pathv[i]);
                if (!read_text(candidate, kind, sizeof(kind)) || strcmp(type, kind)) continue;
                if (!strcmp(type, "Battery"))
                {
                    snprintf(candidate, sizeof(candidate), "%s/scope", matches.gl_pathv[i]);
                    if (read_text(candidate, kind, sizeof(kind)) && !strcmp(kind, "Device")) continue;
                }
            }
            int length = snprintf(candidate, sizeof(candidate), "%s/%s", matches.gl_pathv[i], attribute);
            if (length < 0 || (size_t)length >= sizeof(candidate) || access(candidate, R_OK)) continue;
            length = snprintf(path, size, "%s", candidate);
            found = length >= 0 && (size_t)length < size;
            if (found) break;
        }
    globfree(&matches);
    return found;
}

static int batteryplus_percent(bool *available)
{
    const char *path = "/tmp/battery.percent";
#ifdef RG35XXH_PLATFORM_TEST
    const char *test_path = getenv("RG35XXH_TEST_BATTERYPLUS");
    if (test_path) path = test_path;
#endif
    *available = false;
    int fd = open(path, O_RDONLY | O_NONBLOCK);
    if (fd < 0)
    {
        *available = errno != ENOENT && errno != ENOTDIR;
        return -1;
    }
    struct stat information;
    if (fstat(fd, &information) || !S_ISREG(information.st_mode))
    {
        close(fd);
        return -1;
    }
    *available = true;
    FILE *file = fdopen(fd, "r");
    if (!file)
    {
        close(fd);
        return -1;
    }
    char text[64];
    size_t length = fread(text, 1, sizeof(text), file);
    bool complete = !ferror(file) && feof(file) && length < sizeof(text);
    fclose(file);
    if (!complete) return -1;
    while (length && isspace((unsigned char)text[length - 1])) --length;
    if (!length) return -1;
    int value = 0;
    for (size_t i = 0; i < length; ++i)
    {
        if (text[i] < '0' || text[i] > '9') return -1;
        value = value * 10 + text[i] - '0';
        if (value > 100) return -1;
    }
    return value;
}

int rg35xxh_battery_percent(void)
{
    static int last_batteryplus = -1;
    bool available;
    int percent = batteryplus_percent(&available);
    if (percent >= 0)
    {
        __atomic_store_n(&last_batteryplus, percent, __ATOMIC_RELAXED);
        return percent;
    }
    /* Match Knulli: do not jump to the raw gauge during a partial rewrite. */
    if (available)
    {
        percent = __atomic_load_n(&last_batteryplus, __ATOMIC_RELAXED);
        if (percent >= 0) return percent;
    }
    else
        __atomic_store_n(&last_batteryplus, -1, __ATOMIC_RELAXED);
    char path[RG35XXH_PATH_MAX];
    return find_attribute("power_supply", "capacity", "Battery", path, sizeof(path))
        ? read_number(path, 100) : -1;
}

static char brightness_path[RG35XXH_PATH_MAX];
static char backlight_power_path[RG35XXH_PATH_MAX];
static int maximum_brightness = -1, saved_brightness = -1, saved_power = -1;
static int requested_brightness = 60;
static bool backlight_probed;
static enum { BACKLIGHT_SYSFS, BACKLIGHT_SUNXI, BACKLIGHT_DEBUG } backlight_backend;

/* H700 BSP display API, also used by Knulli's board brightness helper.
 * Screen 0, unsigned-long arguments; ioctl returns the measured brightness.
 * This is a kernel device interface, not a physical-register mapping. */
static int sunxi_brightness(int value)
{
    const char *path = "/dev/disp";
#ifdef RG35XXH_PLATFORM_TEST
    char owned[RG35XXH_PATH_MAX];
    snprintf(owned, sizeof(owned), "%s/dev/disp", sysfs_root());
    path = owned;
#endif
    int fd = open(path, O_RDWR | O_CLOEXEC);
    if (fd < 0) return -1;
    unsigned long arguments[4] = {0, value < 0 ? 0 : (unsigned long)value, 0, 0};
    int result = ioctl(fd, value < 0 ? 0x103 : 0x102, arguments);
    close(fd);
    return result;
}

static bool debug_write(const char *attribute, const char *value)
{
    char path[RG35XXH_PATH_MAX];
    snprintf(path, sizeof(path), "%s/kernel/debug/dispdbg/%s", sysfs_root(), attribute);
    FILE *file = fopen(path, "w");
    if (!file) return false;
    bool ok = fputs(value, file) >= 0;
    if (fclose(file)) ok = false;
    return ok;
}

static int legacy_brightness(void)
{
    char path[RG35XXH_PATH_MAX];
    snprintf(path, sizeof(path), "%s/kernel/debug/dispdbg/info", sysfs_root());
    if (!debug_write("name", "lcd0") || !debug_write("command", "getbl") ||
        !debug_write("start", "1\n")) return -1;
    return read_number(path, 255);
}

static bool write_number(const char *path, int value)
{
    if (!*path) return false;
    FILE *file = fopen(path, "w");
    if (!file) return false;
    bool ok = fprintf(file, "%d\n", value) > 0;
    if (fclose(file)) ok = false;
    return ok;
}

static bool write_brightness(int value)
{
    if (backlight_backend == BACKLIGHT_SUNXI)
        return sunxi_brightness(value) >= 0;
    if (backlight_backend == BACKLIGHT_DEBUG)
    {
        char text[16]; snprintf(text, sizeof(text), "%d", value);
        return debug_write("name", "lcd0") && debug_write("command", "setbl") &&
            debug_write("param", text) && debug_write("start", "1\n");
    }
    return write_number(brightness_path, value);
}

static void restore_backlight(void)
{
    if (saved_brightness >= 0) write_brightness(saved_brightness);
    if (saved_power >= 0) write_number(backlight_power_path, saved_power);
}

static bool probe_backlight(void)
{
    if (backlight_probed) return maximum_brightness > 0;
    backlight_probed = true;
    if (!find_attribute("backlight", "brightness", NULL, brightness_path, sizeof(brightness_path)))
    {
        int value = sunxi_brightness(-1);
        if (value >= 0 && value <= 255)
        {
            backlight_backend = BACKLIGHT_SUNXI;
            saved_brightness = value;
            maximum_brightness = 255;
            atexit(restore_backlight);
            return true;
        }
        char path[RG35XXH_PATH_MAX];
        const char *attributes[] = {"name", "command", "param", "start", "info"};
        for (size_t i = 0; i < sizeof(attributes) / sizeof(attributes[0]); ++i)
        {
            snprintf(path, sizeof(path), "%s/kernel/debug/dispdbg/%s", sysfs_root(), attributes[i]);
            if (access(path, i == 4 ? R_OK : W_OK)) return false;
        }
        saved_brightness = legacy_brightness();
        if (saved_brightness < 0) return false;
        backlight_backend = BACKLIGHT_DEBUG;
        maximum_brightness = 255;
        atexit(restore_backlight);
        return true;
    }
    char path[RG35XXH_PATH_MAX];
    size_t directory_length = (size_t)(strrchr(brightness_path, '/') - brightness_path);
    snprintf(path, sizeof(path), "%.*s/max_brightness", (int)directory_length, brightness_path);
    maximum_brightness = read_number(path, INT_MAX);
    if (maximum_brightness <= 0) return false;
    saved_brightness = read_number(brightness_path, maximum_brightness);
    if (saved_brightness < 0) { maximum_brightness = -1; return false; }
    snprintf(backlight_power_path, sizeof(backlight_power_path), "%.*s/bl_power", (int)directory_length, brightness_path);
    saved_power = read_number(backlight_power_path, 4);
    atexit(restore_backlight);
    return true;
}

int rg35xxh_brightness_percent(void)
{
    if (!probe_backlight()) return -1;
    int value = backlight_backend == BACKLIGHT_DEBUG ? legacy_brightness() :
        backlight_backend == BACKLIGHT_SUNXI ? sunxi_brightness(-1) : read_number(brightness_path, maximum_brightness);
    return value < 0 || value > maximum_brightness ? -1 : (int)((long long)value * 100 / maximum_brightness);
}

bool rg35xxh_set_brightness(int percent)
{
    if (percent < 0 || percent > 100 || !probe_backlight()) return false;
    int value = (int)(((long long)maximum_brightness * percent + 50) / 100);
    if (percent && !value) value = 1;
    if (!write_brightness(value)) return false;
    requested_brightness = percent;
    return true;
}

bool rg35xxh_data_directory(char *path, size_t size)
{
    char executable[RG35XXH_PATH_MAX];
    ssize_t length = readlink("/proc/self/exe", executable, sizeof(executable) - 1);
    if (length <= 0 || (size_t)length >= sizeof(executable) - 1) return false;
    executable[length] = '\0';
    char *last = strrchr(executable, '/');
    if (!last) return false;
    *last = '\0';
    int written = snprintf(path, size, "%s/.rockbox", executable);
    return written >= 0 && (size_t)written < size;
}

static bool mount_path(const char *encoded, char *decoded, size_t size)
{
    size_t offset = 0;
    while (*encoded)
    {
        unsigned value = (unsigned char)*encoded++;
        if (value == '\\')
        {
            if (strlen(encoded) < 3 || encoded[0] < '0' || encoded[0] > '7' ||
                encoded[1] < '0' || encoded[1] > '7' || encoded[2] < '0' || encoded[2] > '7') return false;
            value = (unsigned)(encoded[0] - '0') * 64 + (unsigned)(encoded[1] - '0') * 8 + (unsigned)(encoded[2] - '0');
            encoded += 3;
        }
        if (!value || offset + 1 >= size) return false;
        decoded[offset++] = (char)value;
    }
    decoded[offset] = '\0';
    return true;
}

int rg35xxh_mounted_media(struct rg35xxh_media *media, int count)
{
    const char *table = "/proc/self/mounts";
#ifdef RG35XXH_PLATFORM_TEST
    if (getenv("RG35XXH_TEST_MOUNTS")) table = getenv("RG35XXH_TEST_MOUNTS");
#endif
    FILE *file = fopen(table, "r");
    if (!file) return -1;
    int found = 0;
    char line[2048], device[512], mount[1024];
    while (fgets(line, sizeof(line), file))
    {
        if (!strchr(line, '\n') && !feof(file))
        {
            int c;
            while ((c = fgetc(file)) != '\n' && c != EOF) {}
            continue;
        }
        if (sscanf(line, "%511s %1023s", device, mount) != 2) continue;
        int kind = !strncmp(device, "/dev/mmcblk0p", 13) ? 1 :
                   !strncmp(device, "/dev/mmcblk1p", 13) ? 2 :
                   !strncmp(device, "/dev/sd", 7) ? 3 : 0;
        if (!kind || found >= count) continue;
        char path[RG35XXH_PATH_MAX];
        if (!mount_path(mount, path, sizeof(path))) continue;
        if (!strcmp(path, "/") || !strcmp(path, "/boot") || !strcmp(path, "/boot/efi")) continue;
        bool duplicate = false;
        for (int i = 0; i < found; ++i) if (!strcmp(media[i].path, path)) duplicate = true;
        if (duplicate) continue;
        memcpy(media[found].path, path, strlen(path) + 1);
        media[found++].kind = kind;
    }
    bool error = ferror(file);
    fclose(file);
    return error ? -1 : found;
}

bool rg35xxh_find_command(const char *name, char *path, size_t size)
{
    if (!name || !*name) return false;
    if (strchr(name, '/'))
    {
        struct stat info;
        int length = snprintf(path, size, "%s", name);
        return name[0] == '/' && length >= 0 && (size_t)length < size &&
            !stat(path, &info) && S_ISREG(info.st_mode) && !access(path, X_OK);
    }
    const char *search = getenv("PATH");
    if (!search) search = "/usr/bin:/bin:/usr/sbin:/sbin";
    while (*search)
    {
        const char *end = strchr(search, ':');
        size_t length = end ? (size_t)(end - search) : strlen(search);
        if (length && search[0] == '/' && length < RG35XXH_PATH_MAX)
        {
            int written = snprintf(path, size, "%.*s/%s", (int)length, search, name);
            if (written >= 0 && (size_t)written < size && !access(path, X_OK)) return true;
        }
        if (!end) break;
        search = end + 1;
    }
    return false;
}

static unsigned long long now_ms(void)
{
    struct timespec time;
    clock_gettime(CLOCK_MONOTONIC, &time);
    return (unsigned long long)time.tv_sec * 1000 + (unsigned long long)time.tv_nsec / 1000000;
}

bool rg35xxh_command_start(struct rg35xxh_command *command,
                          const char *const *argv, unsigned timeout_ms)
{
    if (!command || command->active || !argv || !argv[0] || !timeout_ms || timeout_ms > 120000) return false;
    char executable[RG35XXH_PATH_MAX];
    if (!rg35xxh_find_command(argv[0], executable, sizeof(executable))) return false;
    int descriptors[2];
    size_t variables = 0;
    while (environ[variables]) ++variables;
    char **environment = calloc(variables + 3, sizeof(*environment));
    if (!environment) return false;
    size_t entries = 0;
    for (size_t i = 0; i < variables; ++i)
        if (strncmp(environ[i], "LC_ALL=", 7) && strncmp(environ[i], "LANG=", 5)) environment[entries++] = environ[i];
    environment[entries++] = "LC_ALL=C";
    environment[entries] = "LANG=C";
    if (pipe(descriptors)) { free(environment); return false; }
    if (fcntl(descriptors[0], F_SETFL, O_NONBLOCK) < 0 ||
        fcntl(descriptors[0], F_SETFD, FD_CLOEXEC) < 0 ||
        fcntl(descriptors[1], F_SETFD, FD_CLOEXEC) < 0)
    { close(descriptors[0]); close(descriptors[1]); free(environment); return false; }
    pid_t pid = fork();
    if (pid < 0) { close(descriptors[0]); close(descriptors[1]); free(environment); return false; }
    if (!pid)
    {
        setpgid(0, 0);
        int input = open("/dev/null", O_RDONLY);
        if (input < 0 || dup2(input, STDIN_FILENO) < 0 ||
            dup2(descriptors[1], STDOUT_FILENO) < 0 || dup2(descriptors[1], STDERR_FILENO) < 0) _exit(126);
        close(input); close(descriptors[0]); close(descriptors[1]);
        execve(executable, (char *const *)argv, environment);
        _exit(127);
    }
    setpgid(pid, pid);
    free(environment);
    close(descriptors[1]);
    memset(command, 0, sizeof(*command));
    command->pid = (int)pid; command->fd = descriptors[0]; command->active = true;
    command->deadline_ms = now_ms() + timeout_ms;
    command->exit_code = -1;
    return true;
}

void rg35xxh_command_cancel(struct rg35xxh_command *command)
{
    if (!command->active || command->cancel_ms) return;
    command->cancelled = true;
    command->cancel_ms = now_ms();
    kill(-command->pid, SIGTERM);
}

bool rg35xxh_command_poll(struct rg35xxh_command *command)
{
    if (!command->active) return true;
    char buffer[1024];
    /* A noisy process must not monopolize the firmware's event loop. */
    for (int reads = 0; command->fd >= 0 && reads < 16; ++reads)
    {
        ssize_t length = read(command->fd, buffer, sizeof(buffer));
        if (!length) { command->eof = true; break; }
        if (length < 0)
        {
            if (errno == EINTR) continue;
            if (errno != EAGAIN && errno != EWOULDBLOCK)
            { command->eof = true; command->io_error = true; }
            break;
        }
        size_t room = sizeof(command->output) - command->length - 1;
        size_t keep = (size_t)length < room ? (size_t)length : room;
        memcpy(command->output + command->length, buffer, keep);
        command->length += keep;
        command->output[command->length] = '\0';
        if (keep < (size_t)length) command->overflow = true;
    }
    /* Keep an exited leader reserved until its pipe closes, so its PID/process
     * group cannot be recycled before a deadline/cancel signal is sent. */
    siginfo_t info = {0};
    if (command->exit_code < 0 && !waitid(P_PID, command->pid, &info, WEXITED | WNOHANG | WNOWAIT) && info.si_pid)
    {
        command->exit_code = info.si_code == CLD_EXITED ? info.si_status : 128 + info.si_status;
    }
    unsigned long long now = now_ms();
    if (!command->cancel_ms && (now >= command->deadline_ms || command->overflow))
    {
        command->timed_out = now >= command->deadline_ms;
        rg35xxh_command_cancel(command);
    }
    if (command->cancel_ms && now - command->cancel_ms >= 500) kill(-command->pid, SIGKILL);
    /* A service may deliberately detach while retaining stdout. Bound pipe
     * draining too; do not kill a daemon in another process group. */
    if (command->cancel_ms && now - command->cancel_ms >= 1000 && command->fd >= 0)
    {
        close(command->fd); command->fd = -1; command->eof = true;
    }
    if (command->exit_code >= 0 && command->eof)
    {
        int status;
        pid_t reaped;
        do { reaped = waitpid(command->pid, &status, 0); } while (reaped < 0 && errno == EINTR);
        command->reaped = reaped == command->pid;
        if (!command->reaped) command->exit_code = -1;
        if (command->fd >= 0) close(command->fd);
        command->fd = -1; command->active = false;
        return true;
    }
    return false;
}

#ifndef RG35XXH_PLATFORM_TEST
#include "config.h"
#include "power.h"
/* The application uses measured OS percentages; the OS handles battery cutoff.
 * Shared diagnostic structures still require these voltage-only ABI objects. */
unsigned short battery_level_disksafe = 0;
unsigned short battery_level_shutoff = 0;
unsigned short percent_to_volt_discharge[11] = {0};
unsigned short percent_to_volt_charge[11] = {0};
int _battery_level(void) { return rg35xxh_battery_percent(); }
bool charging_state(void)
{
    char path[RG35XXH_PATH_MAX], status[32];
    return find_attribute("power_supply", "status", "Battery", path, sizeof(path)) &&
        read_text(path, status, sizeof(status)) && !strcmp(status, "Charging");
}
unsigned int power_input_status(void)
{
    char path[RG35XXH_PATH_MAX];
    return charging_state() ||
        (find_attribute("power_supply", "online", "USB", path, sizeof(path)) && read_number(path, 1) == 1) ||
        (find_attribute("power_supply", "online", "Mains", path, sizeof(path)) && read_number(path, 1) == 1)
        ? POWER_INPUT_USB_CHARGER : POWER_INPUT_NONE;
}
#endif

bool backlight_hw_init(void) { return probe_backlight(); }
void backlight_hw_brightness(int value) { rg35xxh_set_brightness(value); }
void backlight_hw_on(void)
{
    if (!probe_backlight()) return;
    if (saved_power >= 0) write_number(backlight_power_path, 0);
    rg35xxh_set_brightness(requested_brightness ? requested_brightness : 1);
}
void backlight_hw_off(void)
{
    if (!probe_backlight()) return;
    if (saved_power >= 0) write_number(backlight_power_path, 4);
    else
    {
        int previous = requested_brightness;
        rg35xxh_set_brightness(0);
        requested_brightness = previous;
    }
}
