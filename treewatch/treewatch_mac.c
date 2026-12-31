#include <CoreServices/CoreServices.h>
#include <dispatch/dispatch.h>
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include "treewatch.h"

struct watch {
    FSEventStreamRef stream;
    dispatch_queue_t queue;
    // A byte in this pipe says that `bytes` has something.
    int from, to;
    pthread_mutex_t lock;
    uint8_t *bytes;
    size_t len;
    // The folder as it was given, and its real place, which is what the system names.
    char *given;
    char real[PATH_MAX];
};

// More than this is not kept for a reader that is late.
enum { MOST = 1 << 20 };

// The system puts several events of a file into one, so what happened is read from the file as well.
static char kind_of(const char *path, FSEventStreamEventFlags flags) {
    struct stat about;
    if (lstat(path, &about) != 0) return '-';
    if (flags & kFSEventStreamEventFlagItemRenamed) return '*';
    if ((flags & kFSEventStreamEventFlagItemCreated) && time(NULL) - about.st_birthtime <= 2) return '+';
    return '~';
}

static void heard(ConstFSEventStreamRef stream, void *info, size_t count, void *paths, const FSEventStreamEventFlags *flags, const FSEventStreamEventId *ids) {
    (void)stream, (void)ids;
    struct watch *w = info;
    size_t skip = strlen(w->real), given = strlen(w->given);
    pthread_mutex_lock(&w->lock);
    size_t before = w->len;
    for (size_t i = 0; i < count; i++) {
        const char *path = ((char **)paths)[i];
        size_t len = strlen(path);
        // Without this flag it is about the stream itself, such as that events were lost.
        FSEventStreamEventFlags items = kFSEventStreamEventFlagItemIsFile | kFSEventStreamEventFlagItemIsDir | kFSEventStreamEventFlagItemIsSymlink;
        if (!(flags[i] & items) || len < skip || memcmp(path, w->real, skip) != 0) continue;
        char kind = kind_of(path, flags[i]);
        // A folder changes with everything in it, which has its own entries.
        if (kind == '~' && (flags[i] & kFSEventStreamEventFlagItemIsDir)) continue;
        size_t rest = len - skip + 1;
        if (w->len + 1 + given + rest > MOST) break;
        w->bytes[w->len++] = (uint8_t)kind;
        memcpy(w->bytes + w->len, w->given, given);
        memcpy(w->bytes + w->len + given, path + skip, rest);
        w->len += given + rest;
    }
    if (w->len > before) (void)!write(w->to, "", 1);
    pthread_mutex_unlock(&w->lock);
}

static void release(struct watch *w) {
    pthread_mutex_destroy(&w->lock);
    free(w->bytes);
    free(w->given);
    free(w);
}

int32_t bloodcode_treewatch_start(const uint8_t *path, size_t len, uint64_t *watch) {
    int ends[2];
    if (pipe(ends) != 0) return -1;
    for (int i = 0; i < 2; i++) {
        fcntl(ends[i], F_SETFD, FD_CLOEXEC);
        fcntl(ends[i], F_SETFL, O_NONBLOCK);
    }
    struct watch *w = calloc(1, sizeof *w);
    CFStringRef name = NULL;
    if (w) {
        pthread_mutex_init(&w->lock, NULL);
        w->bytes = malloc(MOST);
        w->given = strndup((const char *)path, len);
        if (w->bytes && w->given && realpath(w->given, w->real)) name = CFStringCreateWithCString(NULL, w->real, kCFStringEncodingUTF8);
    }
    if (name) {
        CFArrayRef names = CFArrayCreate(NULL, (const void **)&name, 1, &kCFTypeArrayCallBacks);
        FSEventStreamContext about = {.info = w};
        w->from = ends[0];
        w->to = ends[1];
        w->queue = dispatch_queue_create("bloodcode.treewatch", DISPATCH_QUEUE_SERIAL);
        w->stream = FSEventStreamCreate(NULL, heard, &about, names, kFSEventStreamEventIdSinceNow, 0.1,
                                        kFSEventStreamCreateFlagFileEvents | kFSEventStreamCreateFlagNoDefer);
        CFRelease(names);
    }
    if (name) CFRelease(name);
    if (w && w->stream) {
        FSEventStreamSetDispatchQueue(w->stream, w->queue);
        if (FSEventStreamStart(w->stream)) {
            *watch = (uint64_t)(uintptr_t)w;
            return ends[0];
        }
        FSEventStreamInvalidate(w->stream);
        FSEventStreamRelease(w->stream);
    }
    if (w && w->queue) dispatch_release(w->queue);
    if (w) release(w);
    close(ends[0]);
    close(ends[1]);
    return -1;
}

size_t bloodcode_treewatch_read(uint64_t watch, uint8_t *into, size_t room) {
    struct watch *w = (struct watch *)(uintptr_t)watch;
    // Empty the pipe first: what comes after that puts a new byte in it.
    char calls[64];
    while (read(w->from, calls, sizeof calls) > 0) {}
    pthread_mutex_lock(&w->lock);
    size_t n = w->len < room ? w->len : room;
    memcpy(into, w->bytes, n);
    memmove(w->bytes, w->bytes + n, w->len - n);
    w->len -= n;
    pthread_mutex_unlock(&w->lock);
    return n;
}

void bloodcode_treewatch_stop(uint64_t watch) {
    struct watch *w = (struct watch *)(uintptr_t)watch;
    FSEventStreamStop(w->stream);
    FSEventStreamInvalidate(w->stream);
    // An event may still be under way on the queue.
    dispatch_sync(w->queue, ^{});
    FSEventStreamRelease(w->stream);
    dispatch_release(w->queue);
    close(w->from);
    close(w->to);
    release(w);
}
