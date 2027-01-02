#ifdef __linux__
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <iconv.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <time.h>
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
    int fd = openat(dir, end + 1, O_WRONLY | O_CREAT | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK, 0644);
    int bad = errno;
    close(dir);
    if (fd < 0) return bad == ELOOP ? EACCES : bad;
    if (fstat(fd, &s) != 0 || !S_ISREG(s.st_mode)) { close(fd); return EACCES; }
    return fill(fd, text, len);
}

static _Thread_local uint8_t *read_bytes;
static _Thread_local size_t read_len;

int64_t bloodcode_read_within(const uint8_t *path, size_t path_len, const uint8_t *folder, size_t folder_len, size_t most) {
    char name[PATH_MAX], root[PATH_MAX], real[PATH_MAX];
    struct stat want, s;
    if (!name_of(path, path_len, name) || !name_of(folder, folder_len, root)) return -EINVAL;
    // What comes after this is checked again below.
    if (stat(root, &want) != 0 || !realpath(name, real)) return -errno;
    char *end = strrchr(real, '/');
    if (!end || !end[1]) return -EINVAL;
    *end = 0;
    int dir = open(end == real ? "/" : real, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dir < 0) return -errno;
    if (!leads_up_to(dir, &want)) { close(dir); return -EACCES; }
    int fd = openat(dir, end + 1, O_RDONLY | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK);
    int bad = fd < 0 ? errno : 0;
    close(dir);
    if (fd < 0) return bad == ELOOP ? -EACCES : -bad;
    if (fstat(fd, &s) != 0 || !S_ISREG(s.st_mode)) { close(fd); return -EINVAL; }
    if ((uint64_t)s.st_size > most) { close(fd); return -EFBIG; }
    free(read_bytes);
    read_len = 0;
    read_bytes = malloc((size_t)s.st_size + 1);
    if (!read_bytes) { close(fd); return -ENOMEM; }
    while (read_len < (size_t)s.st_size) {
        size_t part = (size_t)s.st_size - read_len;
        ssize_t n = read(fd, read_bytes + read_len, part < (1u << 30) ? part : 1u << 30);
        if (n > 0) read_len += (size_t)n;
        else if (n == 0) break;
        else if (errno != EINTR) { bad = errno; break; }
    }
    close(fd);
    return bad ? -bad : (int64_t)read_len;
}

void bloodcode_read_take(uint8_t *into, size_t room) {
    if (read_bytes) memcpy(into, read_bytes, room < read_len ? room : read_len);
    free(read_bytes);
    read_bytes = NULL;
    read_len = 0;
}

// Opens the folder that a path is in, when that is `folder` or in it, and cuts the path there. `last` is the name in it.
static int parent_within(char *name, const char *root, char **last) {
    struct stat want;
    if (stat(root, &want) != 0) return -1;
    char *end = strrchr(name, '/');
    if (!end || !end[1] || strcmp(end, "/.") == 0 || strcmp(end, "/..") == 0) { errno = EINVAL; return -1; }
    *end = 0;
    *last = end + 1;
    int dir = open(end == name ? "/" : name, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dir >= 0 && !leads_up_to(dir, &want)) { close(dir); errno = EACCES; return -1; }
    return dir;
}

int32_t bloodcode_move_within(const uint8_t *from, size_t from_len, const uint8_t *in, size_t in_len, const uint8_t *to, size_t to_len, const uint8_t *into, size_t into_len, bool over) {
    char old[PATH_MAX], new[PATH_MAX], root[PATH_MAX], goal[PATH_MAX], *was, *now;
    if (!name_of(from, from_len, old) || !name_of(in, in_len, root) || !name_of(to, to_len, new) || !name_of(into, into_len, goal)) return EINVAL;
    int a = parent_within(old, root, &was);
    if (a < 0) return errno;
    int b = parent_within(new, goal, &now);
    if (b < 0) { int bad = errno; close(a); return bad; }
    int done;
    if (over) done = renameat(a, was, b, now);
#ifdef __APPLE__
    else done = renameatx_np(a, was, b, now, RENAME_EXCL);
#else
    else done = renameat2(a, was, b, now, RENAME_NOREPLACE);
#endif
    int bad = done == 0 ? 0 : errno;
    close(a);
    close(b);
    return bad;
}

int32_t bloodcode_folder_within(const uint8_t *path, size_t path_len, const uint8_t *folder, size_t folder_len) {
    char name[PATH_MAX], root[PATH_MAX];
    struct stat want;
    if (!name_of(path, path_len, name) || !name_of(folder, folder_len, root)) return EINVAL;
    size_t n = strlen(root);
    if (strncmp(name, root, n) != 0 || (name[n] && name[n] != '/')) return EACCES;
    int dir = open(root, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dir < 0 || fstat(dir, &want) != 0) { int bad = errno; if (dir >= 0) close(dir); return bad; }
    char *rest = NULL;
    for (char *step = strtok_r(name + n, "/", &rest); step; step = strtok_r(NULL, "/", &rest)) {
        int bad = mkdirat(dir, step, 0777) != 0 && errno != EEXIST ? errno : 0;
        int next = bad ? -1 : openat(dir, step, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
        if (!bad && next < 0) bad = errno;
        close(dir);
        // A link may lead to another folder in there.
        if (!bad && !leads_up_to(next, &want)) { close(next); bad = EACCES; }
        if (bad) return bad;
        dir = next;
    }
    close(dir);
    return 0;
}

// A new file from somewhere outside. It never replaces or follows anything, and a Mac asks before it opens such a file as a program.
int32_t bloodcode_save_new(const uint8_t *path, size_t path_len, const uint8_t *text, size_t len) {
    char name[PATH_MAX];
    if (!name_of(path, path_len, name)) return EINVAL;
    int fd = open(name, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0644);
    if (fd < 0) return errno;
    int bad = 0;
#ifdef __APPLE__
    char mark[64];
    snprintf(mark, sizeof mark, "0081;%08lx;BloodCode;", (unsigned long)time(NULL));
    if (fsetxattr(fd, "com.apple.quarantine", mark, strlen(mark), 0, 0) != 0) bad = errno;
#endif
    size_t done = 0;
    while (done < len && !bad) {
        size_t part = len - done < (1u << 30) ? len - done : 1u << 30;
        ssize_t n = write(fd, text + done, part);
        if (n >= 0) done += (size_t)n;
        else if (errno != EINTR) bad = errno;
    }
    if (close(fd) != 0 && !bad) bad = errno;
    if (bad) unlink(name);
    return bad;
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

// Text in another encoding. What makes no sense in `from` becomes U+FFFD when `lossy`, and is an error otherwise. The result is
// for `bloodcode_read_take`. It gives how long that is, or -1.
int64_t bloodcode_recode(const uint8_t *text, size_t len, const uint8_t *from, size_t from_len, const uint8_t *to, size_t to_len, bool lossy) {
    char a[64], b[64];
    if (from_len >= sizeof a || to_len >= sizeof b) return -1;
    memcpy(a, from, from_len);
    a[from_len] = 0;
    memcpy(b, to, to_len);
    b[to_len] = 0;
    iconv_t how = iconv_open(b, a);
    if (how == (iconv_t)-1) return -1;
    free(read_bytes);
    read_len = 0;
    size_t room = len + len / 2 + 64;
    read_bytes = malloc(room);
    char *in = (char *)text;
    size_t left = len;
    bool bad = !read_bytes, last = false;
    // What makes no sense is passed over by its smallest part, or all after it would be read shifted.
    size_t step = strncmp(a, "UTF-16", 6) == 0 ? 2 : 1;
    while (!bad) {
        char *out = (char *)read_bytes + read_len;
        size_t space = room - read_len;
        size_t n = last ? iconv(how, NULL, NULL, &out, &space) : iconv(how, &in, &left, &out, &space);
        int why = errno;
        read_len = room - space;
        if (n != (size_t)-1) {
            // Some systems put another letter for one that isn't there, and only count it.
            if (n > 0 && !lossy) bad = true;
            else if (last) break;
            else last = true;
        } else if (why == E2BIG || room - read_len < 8) {
            uint8_t *more = realloc(read_bytes, room * 2);
            if (!more) bad = true;
            else { read_bytes = more; room *= 2; }
        } else if (!lossy || !left) bad = true;
        else {
            memcpy(read_bytes + read_len, "\xef\xbf\xbd", 3);
            read_len += 3;
            size_t over = left < step ? left : step;
            in += over;
            left -= over;
        }
    }
    iconv_close(how);
    return bad ? -1 : (int64_t)read_len;
}

bool bloodcode_is_program(const uint8_t *path, size_t path_len) {
    char name[PATH_MAX];
    struct stat s;
    return name_of(path, path_len, name) && stat(name, &s) == 0 && S_ISREG(s.st_mode) && access(name, X_OK) == 0;
}

void bloodcode_use_git(const uint8_t *path, size_t path_len) {
    char name[PATH_MAX];
    if (name_of(path, path_len, name)) setenv("BLOODCODE_GIT", name, 1); else unsetenv("BLOODCODE_GIT");
}
