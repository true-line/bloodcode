#ifdef __linux__
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "window.h"

extern char **environ;

static int two(int ends[2]) {
    if (pipe(ends) != 0) return errno;
    for (int i = 0; i < 2; i++) fcntl(ends[i], F_SETFD, FD_CLOEXEC);
    return 0;
}

int32_t bloodcode_start(const uint8_t *words, size_t len, int32_t *pid, int32_t *to, int32_t *from) {
    *pid = *to = *from = -1;
    if (len == 0 || words[len - 1] != 0) return EINVAL;
    size_t count = 0;
    for (size_t i = 0; i < len; i++) count += words[i] == 0;
    char **args = calloc(count + 1, sizeof *args);
    if (!args) return ENOMEM;
    const char *at = (const char *)words;
    for (size_t i = 0; i < count; i++, at += strlen(at) + 1) args[i] = (char *)at;
    int in[2] = {-1, -1}, out[2] = {-1, -1};
    int bad = two(in);
    if (!bad) bad = two(out);
    if (!bad) {
        // A server that has gone shows as an error of `write`, and does not end this program.
        signal(SIGPIPE, SIG_IGN);
        posix_spawn_file_actions_t files;
        posix_spawnattr_t how;
        sigset_t usual;
        sigemptyset(&usual);
        sigaddset(&usual, SIGPIPE);
        posix_spawn_file_actions_init(&files);
        posix_spawnattr_init(&how);
        posix_spawn_file_actions_adddup2(&files, in[0], 0);
        posix_spawn_file_actions_adddup2(&files, out[1], 1);
        posix_spawnattr_setsigdefault(&how, &usual);
        posix_spawnattr_setpgroup(&how, 0);
        posix_spawnattr_setflags(&how, POSIX_SPAWN_SETSIGDEF | POSIX_SPAWN_SETPGROUP);
        pid_t made;
        bad = posix_spawnp(&made, args[0], &files, &how, args, environ);
        posix_spawnattr_destroy(&how);
        posix_spawn_file_actions_destroy(&files);
        if (!bad) *pid = (int32_t)made;
    }
    free(args);
    if (in[0] >= 0) close(in[0]);
    if (out[1] >= 0) close(out[1]);
    if (bad) {
        if (in[1] >= 0) close(in[1]);
        if (out[0] >= 0) close(out[0]);
        return bad;
    }
    *to = in[1];
    *from = out[0];
    return 0;
}

void bloodcode_shut(int32_t fd) { if (fd > 2) close(fd); }

// The programs that end with this one. 0 is a free place.
enum { MOST_ENDS = 64 };
static volatile sig_atomic_t ends_too[MOST_ENDS];

// Asks it to end, and makes it end when it does not. It leads a group, so what it started goes too.
static void end_one(int32_t pid) {
    kill(-pid, SIGTERM);
    for (int i = 0; i < 100; i++) {
        int how;
        pid_t done = waitpid(pid, &how, WNOHANG);
        if (done == pid || (done < 0 && errno == ECHILD)) { kill(-pid, SIGKILL); return; }
        nanosleep(&(struct timespec){.tv_nsec = 10000000}, NULL);
    }
    kill(-pid, SIGKILL);
    waitpid(pid, NULL, 0);
}

// Whether there is a program with this number, also one of someone else.
bool bloodcode_runs(int32_t pid) { return pid > 0 && (kill(pid, 0) == 0 || errno != ESRCH); }

void bloodcode_end(int32_t pid) {
    if (pid <= 1) return;
    end_one(pid);
    // Its number can go to another program now.
    for (int i = 0; i < MOST_ENDS; i++) if (ends_too[i] == pid) ends_too[i] = 0;
}

// Only calls that a signal may interrupt.
static void end_both(int sig) {
    for (int i = 0; i < MOST_ENDS; i++) if (ends_too[i] > 1) kill(-(pid_t)ends_too[i], SIGTERM);
    for (int i = 0; i < MOST_ENDS; i++) if (ends_too[i] > 1) end_one((int32_t)ends_too[i]);
    _exit(128 + sig);
}

// From now on, a signal that ends this program ends that one first. One that is ignored stays so.
void bloodcode_ends_with_us(int32_t pid) {
    for (int i = 0; i < MOST_ENDS; i++) if (ends_too[i] == 0) { ends_too[i] = pid; break; }
    struct sigaction now, before;
    memset(&now, 0, sizeof now);
    now.sa_handler = end_both;
    sigemptyset(&now.sa_mask);
    static const int all[] = {SIGTERM, SIGINT, SIGHUP};
    for (int i = 0; i < 3; i++) sigaddset(&now.sa_mask, all[i]);
    for (int i = 0; i < 3; i++) {
        if (sigaction(all[i], NULL, &before) == 0 && before.sa_handler != SIG_IGN) sigaction(all[i], &now, NULL);
    }
}
