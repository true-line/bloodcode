#ifdef __linux__
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <unistd.h>
#include "window.h"

static bool name_of(const uint8_t *path, size_t len, char name[PATH_MAX]) {
    if (len == 0 || len >= PATH_MAX || memchr(path, 0, len)) return false;
    memcpy(name, path, len);
    name[len] = 0;
    return true;
}

// For disks that can't rename without replacing. It takes the name first, with something empty that nobody else made.
static int move_over_own(const char *old, const char *new) {
    int fd = open(new, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (fd < 0) return errno;
    close(fd);
    if (rename(old, new) == 0) return 0;
    int bad = errno;
    unlink(new);
    if (bad != ENOTDIR) return bad;
    // A folder only goes over an empty folder.
    if (mkdir(new, 0700) != 0) return errno;
    if (rename(old, new) == 0) return 0;
    bad = errno;
    rmdir(new);
    return bad;
}

int32_t bloodcode_move_new(const uint8_t *from, size_t from_len, const uint8_t *to, size_t to_len) {
    char old[PATH_MAX], new[PATH_MAX];
    if (!name_of(from, from_len, old) || !name_of(to, to_len, new)) return EINVAL;
#ifdef __APPLE__
    if (renamex_np(old, new, RENAME_EXCL) == 0) return 0;
#else
    if (renameat2(AT_FDCWD, old, AT_FDCWD, new, RENAME_NOREPLACE) == 0) return 0;
#endif
    if (errno != ENOTSUP && errno != EINVAL && errno != ENOSYS) return errno;
    return move_over_own(old, new);
}

bool bloodcode_is_within(const uint8_t *path, size_t path_len, const uint8_t *folder, size_t folder_len) {
    char name[PATH_MAX], root[PATH_MAX], real[PATH_MAX];
    struct stat want, s;
    if (!name_of(path, path_len, name) || !name_of(folder, folder_len, root) || stat(root, &want) != 0) return false;
    while (!realpath(name, real)) {
        char *end = strrchr(name, '/');
        if (!end || end == name) return false;
        *end = 0;
    }
    for (;;) {
        if (stat(real, &s) == 0 && s.st_dev == want.st_dev && s.st_ino == want.st_ino) return true;
        char *end = strrchr(real, '/');
        if (!end || end[1] == 0) return false;
        // The last step is the root itself.
        end[end == real ? 1 : 0] = 0;
    }
}

// Writes all of a file that is open, and closes it.
static int32_t fill(int fd, const uint8_t *text, size_t len) {
    int bad = 0;
    size_t done = 0;
    while (done < len && !bad) {
        // A Mac refuses to write 2 GB or more at once.
        size_t part = len - done < (1u << 30) ? len - done : 1u << 30;
        ssize_t n = write(fd, text + done, part);
        if (n >= 0) done += (size_t)n;
        else if (errno != EINTR) bad = errno;
    }
    // The old end goes last, so that a full disk leaves as much as it can.
    if (!bad && ftruncate(fd, (off_t)len) != 0) bad = errno;
    if (!bad && fsync(fd) != 0 && errno != EINVAL && errno != ENOTSUP) bad = errno;
    if (close(fd) != 0 && !bad) bad = errno;
    return bad;
}

int32_t bloodcode_write_into(const uint8_t *path, size_t path_len, const uint8_t *text, size_t len) {
    char name[PATH_MAX];
    if (!name_of(path, path_len, name)) return EINVAL;
    int fd = open(name, O_WRONLY | O_CLOEXEC | O_NONBLOCK);
    if (fd < 0) return errno;
    return fill(fd, text, len);
}

// Whether the open folder `dir` is `want` or in it. It goes up from there, so links that change meanwhile don't matter.
static bool leads_up_to(int dir, const struct stat *want) {
    int at = dup(dir);
    for (;;) {
        struct stat s, above;
        if (at < 0 || fstat(at, &s) != 0) break;
        if (s.st_dev == want->st_dev && s.st_ino == want->st_ino) { close(at); return true; }
        int up = openat(at, "..", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
        close(at);
        at = up;
        // Above the root is the root.
        if (at < 0 || fstat(at, &above) != 0 || (above.st_dev == s.st_dev && above.st_ino == s.st_ino)) break;
    }
    if (at >= 0) close(at);
    return false;
}

int32_t bloodcode_write_within(const uint8_t *path, size_t path_len, const uint8_t *folder, size_t folder_len, const uint8_t *text, size_t len) {
    char name[PATH_MAX], root[PATH_MAX], real[PATH_MAX];
    struct stat want, s;
    if (!name_of(path, path_len, name) || !name_of(folder, folder_len, root)) return EINVAL;
    if (stat(root, &want) != 0) return errno;
    // A link in the folder that stays in it is fine. What comes after this is checked again below.
    if (realpath(name, real)) strcpy(name, real);
    else if (errno != ENOENT || lstat(name, &s) == 0) return EACCES;
    char *end = strrchr(name, '/');
    if (!end || !end[1]) return EINVAL;
    *end = 0;
    int dir = open(end == name ? "/" : name, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dir < 0) return errno;
    if (!leads_up_to(dir, &want)) { close(dir); return EACCES; }
    int fd = openat(dir, end + 1, O_WRONLY | O_CREAT | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK, 0666);
    int bad = errno;
    close(dir);
    if (fd < 0) return bad == ELOOP ? EACCES : bad;
    if (fstat(fd, &s) != 0 || !S_ISREG(s.st_mode)) { close(fd); return EACCES; }
    return fill(fd, text, len);
}

bool bloodcode_is_marked(const uint8_t *path, size_t path_len) {
    char name[PATH_MAX], list[4096];
    struct stat s;
    if (!name_of(path, path_len, name) || stat(name, &s) != 0) return false;
    // A new file would be this person's, whoever the old one belongs to.
    if (s.st_nlink > 1 || s.st_uid != geteuid()) return true;
#ifdef __APPLE__
    ssize_t n = listxattr(name, list, sizeof list, 0);
#else
    ssize_t n = listxattr(name, list, sizeof list);
#endif
    if (n < 0) return errno == ERANGE;
    for (ssize_t i = 0; i < n; i += (ssize_t)strlen(list + i) + 1) {
        // A Mac puts this on nearly every file, and on the new one too. Linux adds its own label.
        if (strcmp(list + i, "com.apple.provenance") != 0 && strncmp(list + i, "security.", 9) != 0) return true;
    }
    return false;
}
