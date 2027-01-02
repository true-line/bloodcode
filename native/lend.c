// The terminal that this program was started in, and who started a program.
#ifdef __linux__
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
#ifdef __APPLE__
#include <sys/sysctl.h>
#include <sys/types.h>
#endif
#include "window.h"

static struct termios usual;
static volatile sig_atomic_t is_raw;
// While the person is asked something, Control-C calls that off and not the shell that we hold.
static volatile sig_atomic_t asks, called_off;
static int told[2] = {-1, -1};

static void put_back(int sig) {
    if (asks && (sig == SIGINT || sig == SIGQUIT)) { called_off = 1; return; }
    if (is_raw) tcsetattr(0, TCSANOW, &usual);
    _exit(128 + sig);
}

static void resized(int sig) {
    (void)sig;
    int was = errno;
    ssize_t n = write(told[1], "", 1);
    (void)n;
    errno = was;
}

// From now on every key comes as it is. Gives a descriptor that can be read when the size changed, or -1 when this is no terminal.
int32_t bloodcode_tty_raw(void) {
    if (!isatty(0) || !isatty(1) || tcgetattr(0, &usual) != 0) return -1;
    if (told[0] < 0) {
        if (pipe(told) != 0) return -1;
        for (int i = 0; i < 2; i++) { fcntl(told[i], F_SETFD, FD_CLOEXEC); fcntl(told[i], F_SETFL, O_NONBLOCK); }
    }
    struct sigaction now;
    memset(&now, 0, sizeof now);
    now.sa_handler = put_back;
    sigaction(SIGTERM, &now, NULL);
    sigaction(SIGHUP, &now, NULL);
    sigaction(SIGINT, &now, NULL);
    sigaction(SIGQUIT, &now, NULL);
    now.sa_handler = resized;
    now.sa_flags = SA_RESTART;
    sigaction(SIGWINCH, &now, NULL);
    signal(SIGPIPE, SIG_IGN);
    struct termios raw = usual;
    cfmakeraw(&raw);
    if (tcsetattr(0, TCSADRAIN, &raw) != 0) return -1;
    is_raw = 1;
    return told[0];
}

void bloodcode_tty_usual(void) {
    if (is_raw) tcsetattr(0, TCSADRAIN, &usual);
    is_raw = 0;
}

void bloodcode_tty_asks(bool now) {
    called_off = 0;
    asks = now;
}

bool bloodcode_tty_called_off(void) { return called_off; }

bool bloodcode_tty_size(uint64_t *columns, uint64_t *rows) {
    struct winsize w;
    if (ioctl(1, TIOCGWINSZ, &w) != 0 || w.ws_col == 0 || w.ws_row == 0) return false;
    *columns = w.ws_col;
    *rows = w.ws_row;
    return true;
}

// Who started the program `pid`, the terminal it is in (0 for none), when it started, and its name. False when there is none.
bool bloodcode_program(int32_t pid, int32_t *parent, uint64_t *tty, uint64_t *born, uint8_t *name, size_t room, size_t *len) {
    *len = 0;
#ifdef __APPLE__
    struct kinfo_proc k;
    size_t size = sizeof k;
    int which[4] = {CTL_KERN, KERN_PROC, KERN_PROC_PID, pid};
    if (pid <= 0 || sysctl(which, 4, &k, &size, NULL, 0) != 0 || size == 0) return false;
    *parent = k.kp_eproc.e_ppid;
    *tty = k.kp_eproc.e_tdev == NODEV ? 0 : (uint64_t)(uint32_t)k.kp_eproc.e_tdev;
    *born = (uint64_t)k.kp_proc.p_starttime.tv_sec * 1000000u + (uint64_t)k.kp_proc.p_starttime.tv_usec;
    const char *from = k.kp_proc.p_comm;
    size_t n = strnlen(from, sizeof k.kp_proc.p_comm);
#else
    char path[64], text[1024];
    snprintf(path, sizeof path, "/proc/%d/stat", (int)pid);
    int fd = pid > 0 ? open(path, O_RDONLY | O_CLOEXEC) : -1;
    if (fd < 0) return false;
    ssize_t got = read(fd, text, sizeof text - 1);
    close(fd);
    if (got <= 0) return false;
    text[got] = 0;
    // The name can have any character in it, also a bracket.
    char *from = strchr(text, '('), *end = strrchr(text, ')');
    if (!from || !end || end < from) return false;
    from++;
    size_t n = (size_t)(end - from);
    int up, group, session, dev;
    unsigned long long start;
    if (sscanf(end + 1, " %*c %d %d %d %d %*d %*u %*u %*u %*u %*u %*u %*u %*d %*d %*d %*d %*d %*d %llu", &up, &group, &session, &dev, &start) != 5) return false;
    *parent = up;
    *tty = (uint64_t)(uint32_t)dev;
    *born = start;
#endif
    *len = n < room ? n : room;
    memcpy(name, from, *len);
    return true;
}
