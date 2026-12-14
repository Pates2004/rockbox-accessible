/* Owned-file stand-in for the documented H700 display ioctl contract.
 * Never forwards calls to a device or changes host hardware. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int __wrap_ioctl(int fd, unsigned long request, ...)
{
    char link[64], actual[1024], expected[1024];
    const char *root = getenv("RG35XXH_TEST_SYSFS");
    if (!root) { errno = ENOTTY; return -1; }
    snprintf(link, sizeof(link), "/proc/self/fd/%d", fd);
    ssize_t length = readlink(link, actual, sizeof(actual) - 1);
    if (length < 0) return -1;
    actual[length] = '\0';
    snprintf(expected, sizeof(expected), "%s/dev/disp", root);
    if (strcmp(actual, expected)) { errno = ENOTTY; return -1; }
    va_list ap;
    va_start(ap, request);
    unsigned long *args = va_arg(ap, unsigned long *);
    va_end(ap);
    if (args[0] || args[2] || args[3] ||
        (request != 0x103 && request != 0x102)) abort();
    if (getenv("RG35XXH_TEST_IOCTL_FAIL") && request == 0x102)
    { errno = EIO; return -1; }
    if (request == 0x103)
    {
        char buffer[64], *end;
        ssize_t length = pread(fd, buffer, sizeof(buffer) - 1, 0);
        if (length <= 0) return -1;
        buffer[length] = '\0';
        long value = strtol(buffer, &end, 10);
        return end == buffer ? -1 : (int)value;
    }
    if (args[1] > 255) abort();
    char buffer[32];
    int size = snprintf(buffer, sizeof(buffer), "%lu\n", args[1]);
    return ftruncate(fd, 0) || pwrite(fd, buffer, size, 0) != size ? -1 : 0;
}
