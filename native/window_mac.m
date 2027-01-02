#import <AppKit/AppKit.h>
#import <objc/runtime.h>
#include <fcntl.h>
#include <unistd.h>
#include "window.h"

@interface BloodcodeEvent : NSObject
@property uint32_t kind;
@property NSPoint at;
@property uint64_t window;
@property(strong) NSData *paths;
@end
@implementation BloodcodeEvent
@end

static NSMutableArray<BloodcodeEvent *> *events;
// The system ties its permission to read a dropped file to these.
static NSMutableArray<NSURL *> *given;
static int ends[2] = {-1, -1};
static bool choosing;

static void ready(void) {
    if (events) return;
    events = [NSMutableArray new];
    given = [NSMutableArray new];
    if (pipe(ends) != 0) { ends[0] = ends[1] = -1; return; }
    for (int i = 0; i < 2; i++) {
        fcntl(ends[i], F_SETFL, O_NONBLOCK);
        fcntl(ends[i], F_SETFD, FD_CLOEXEC);
    }
}

// The key under which a window keeps its number.
static char number_key;

static NSNumber *number_of(NSWindow *window) { return window ? objc_getAssociatedObject(window, &number_key) : nil; }

static NSWindow *numbered(uint64_t number) {
    for (NSWindow *w in NSApp.windows) if ([number_of(w) isEqualToNumber:@(number)]) return w;
    return nil;
}

static void tell_in(uint64_t window, uint32_t kind, NSPoint at, NSArray<NSURL *> *urls) {
    ready();
    // Only the newest place of the pointer matters.
    if (events.lastObject.kind == BLOODCODE_OVER && kind <= BLOODCODE_DROPPED) [events removeLastObject];
    NSMutableData *paths = [NSMutableData new];
    for (NSURL *url in urls) {
        const char *path = url.fileSystemRepresentation;
        [paths appendBytes:path length:strlen(path) + 1];
        [given addObject:url];
    }
    BloodcodeEvent *event = [BloodcodeEvent new];
    event.kind = kind;
    event.at = at;
    event.window = window;
    event.paths = paths;
    [events addObject:event];
    // A full pipe already wakes the reader.
    if (ends[1] >= 0) (void)!write(ends[1], "", 1);
}

void bloodcode_window_tell(uint32_t kind, const char *text) {
    ready();
    BloodcodeEvent *event = [BloodcodeEvent new];
    event.kind = kind;
    event.paths = [NSData dataWithBytes:text length:strlen(text) + 1];
    [events addObject:event];
    if (ends[1] >= 0) (void)!write(ends[1], "", 1);
}

static void tell(uint32_t kind, NSPoint at, NSArray<NSURL *> *urls) { tell_in(0, kind, at, urls); }

static uint64_t window_of(id<NSDraggingInfo> drag) { return number_of(drag.draggingDestinationWindow).unsignedLongLongValue; }

static NSPoint from_top(id<NSDraggingInfo> drag) {
    NSPoint at = drag.draggingLocation;
    at.y = drag.draggingDestinationWindow.contentView.bounds.size.height - at.y;
    return at;
}

static NSDragOperation over(id self, SEL op, id<NSDraggingInfo> drag) {
    (void)self, (void)op;
    tell_in(window_of(drag), BLOODCODE_OVER, from_top(drag), nil);
    return NSDragOperationCopy;
}

static void left(id self, SEL op, id<NSDraggingInfo> drag) {
    (void)self, (void)op, (void)drag;
    tell(BLOODCODE_LEFT, NSZeroPoint, nil);
}

static BOOL yes(id self, SEL op, id<NSDraggingInfo> drag) {
    (void)self, (void)op, (void)drag;
    return YES;
}

static BOOL drop(id self, SEL op, id<NSDraggingInfo> drag) {
    (void)self, (void)op;
    NSArray<NSURL *> *urls = [drag.draggingPasteboard readObjectsForClasses:@[ NSURL.class ]
                                                                    options:@{NSPasteboardURLReadingFileURLsOnlyKey : @YES}];
    // Typing goes on where the files went.
    [NSApp activateIgnoringOtherApps:YES];
    [drag.draggingDestinationWindow makeKeyAndOrderFront:nil];
    tell_in(window_of(drag), urls.count ? BLOODCODE_DROPPED : BLOODCODE_LEFT, from_top(drag), urls);
    return urls.count > 0;
}

static uint8_t shortcuts[256];
static size_t shortcuts_len;

void bloodcode_option_keys(const uint8_t *keys, size_t len) {
    shortcuts_len = len < sizeof shortcuts ? len : sizeof shortcuts;
    memcpy(shortcuts, keys, shortcuts_len);
}

static bool is_shortcut(NSEvent *key) {
    NSEventModifierFlags flags = key.modifierFlags;
    if (!(flags & NSEventModifierFlagOption) || flags & (NSEventModifierFlagCommand | NSEventModifierFlagControl)) return false;
    NSString *plain = [key charactersByApplyingModifiers:0].lowercaseString;
    if (plain.length != 1) return false;
    for (size_t i = 0; i + 1 < shortcuts_len; i += 2)
        if (shortcuts[i] == !!(flags & NSEventModifierFlagShift) && shortcuts[i + 1] == [plain characterAtIndex:0]) return true;
    return false;
}

static void (*read_keys)(id, SEL, NSArray<NSEvent *> *);

// `ui` gives each key to the input method first, which would make a letter of a shortcut with Option.
static void read_most_keys(NSView<NSTextInputClient> *self, SEL op, NSArray<NSEvent *> *keys) {
    // This is how `ui` hears that a key was not for the input method.
    if (keys.count == 1 && !self.hasMarkedText && is_shortcut(keys[0])) [self doCommandBySelector:@selector(noop:)];
    else read_keys(self, op, keys);
}

static void watch_keys(void) {
    if (read_keys) return;
    // A key that is held down repeats, as in a terminal, unless the person chose the menu of accents for all apps.
    [NSUserDefaults.standardUserDefaults registerDefaults:@{@"ApplePressAndHoldEnabled" : @NO}];
    Class view = NSClassFromString(@"UiMetalView");
    Method own = class_getInstanceMethod(view, @selector(interpretKeyEvents:));
    // Not when it is the one of every view.
    if (!own || own == class_getInstanceMethod(NSView.class, @selector(interpretKeyEvents:))) return;
    read_keys = (void (*)(id, SEL, NSArray<NSEvent *> *))method_getImplementation(own);
    method_setImplementation(own, (IMP)read_most_keys);
}

static void watch_apps(void) {
    static bool watched;
    if (watched) return;
    watched = true;
    NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
    [center addObserverForName:NSApplicationDidResignActiveNotification object:nil queue:nil usingBlock:^(NSNotification *note) { (void)note; tell(BLOODCODE_AWAY, NSZeroPoint, nil); }];
    [center addObserverForName:NSApplicationDidBecomeActiveNotification object:nil queue:nil usingBlock:^(NSNotification *note) { (void)note; tell(BLOODCODE_BACK, NSZeroPoint, nil); }];
}

// Whether the main window fills the screen or is about to. While it moves there, its style can say either.
static bool full;
// Whether it stopped doing so since that was asked last.
static bool left_full;
// Where it was before.
static NSRect before_full;

// The window's loop looks again. It finds no event, but asks for the state.
static void wake(void) {
    if (ends[1] >= 0) (void)!write(ends[1], "", 1);
}

// When the screen cut off the frame that the window was made with, the system goes back to that one after the full screen,
// not to the last, and it can do so after it said that it was done. So this looks again for a second, unless the person
// has taken hold of something or the next full screen begins.
static void put_back(NSWindow *window, int more) {
    NSRect was = before_full;
    if (NSIsEmptyRect(was) || NSEvent.pressedMouseButtons) return;
    if (!NSEqualRects(was, window.frame) && bloodcode_window_fits(was.origin.x, was.origin.y, was.size.width, was.size.height)) [window setFrame:was display:YES];
    if (more == 0) return;
    __weak NSWindow *same = window;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC / 10), dispatch_get_main_queue(), ^{ if (same && !full) put_back(same, more - 1); });
}

static void watch_full(NSWindow *window) {
    full = (window.styleMask & NSWindowStyleMaskFullScreen) != 0;
    NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
    [center addObserverForName:NSWindowWillEnterFullScreenNotification object:window queue:nil usingBlock:^(NSNotification *note) { before_full = ((NSWindow *)note.object).frame; full = true; left_full = false; wake(); }];
    [center addObserverForName:NSWindowDidExitFullScreenNotification object:window queue:nil usingBlock:^(NSNotification *note) {
        put_back(note.object, 10);
        full = false;
        left_full = true;
        wake();
    }];
    // `ui` posts this one when the system refuses. Nothing was left then.
    [center addObserverForName:@"BloodUiWindowDidFailToEnterFullScreenNotification" object:window queue:nil usingBlock:^(NSNotification *note) { (void)note; full = false; wake(); }];
}

bool bloodcode_window_watch(uint64_t number) {
    ready();
    NSWindow *window = nil;
    for (NSWindow *w in NSApp.windows) {
        if (!w.delegate || !(w.styleMask & NSWindowStyleMaskTitled) || [w isKindOfClass:NSPanel.class] || number_of(w) || w.windowNumber <= 0) continue;
        if (!window || w.windowNumber < window.windowNumber) window = w;
    }
    if (!window) return false;
    objc_setAssociatedObject(window, &number_key, @(number), OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    watch_keys();
    watch_apps();
    if (number == 0) watch_full(window);
    // A window passes a drag on to its delegate, which `ui` made without these.
    id<NSWindowDelegate> delegate = window.delegate;
    Class c = object_getClass(delegate);
    NSString *place = [NSString stringWithFormat:@"%s@:@", @encode(NSDragOperation)];
    NSString *answer = [NSString stringWithFormat:@"%s@:@", @encode(BOOL)];
    class_addMethod(c, @selector(draggingEntered:), (IMP)over, place.UTF8String);
    class_addMethod(c, @selector(draggingUpdated:), (IMP)over, place.UTF8String);
    class_addMethod(c, @selector(draggingExited:), (IMP)left, "v@:@");
    class_addMethod(c, @selector(prepareForDragOperation:), (IMP)yes, answer.UTF8String);
    class_addMethod(c, @selector(performDragOperation:), (IMP)drop, answer.UTF8String);
    // Set again, in case the window looked at what it answers to only once.
    window.delegate = nil;
    window.delegate = delegate;
    [window registerForDraggedTypes:@[ NSPasteboardTypeFileURL ]];
    return true;
}

int64_t bloodcode_window_number(uint64_t number) { return numbered(number).windowNumber; }

bool bloodcode_window_raise(uint64_t number) {
    NSWindow *window = numbered(number);
    if (!window) return false;
    if (window.miniaturized) [window deminiaturize:nil];
    [window makeKeyAndOrderFront:nil];
    return true;
}

bool bloodcode_window_front(uint64_t number) {
    [NSApp activateIgnoringOtherApps:YES];
    return bloodcode_window_raise(number);
}

bool bloodcode_screen_room(float *x, float *y, float *w, float *h) {
    NSScreen *screen = NSScreen.mainScreen;
    if (!screen) return false;
    NSRect room = screen.visibleFrame;
    *x = (float)room.origin.x;
    *y = (float)room.origin.y;
    *w = (float)room.size.width;
    *h = (float)room.size.height;
    return true;
}

bool bloodcode_window_under(uint64_t *id, float *x, float *y) {
    NSPoint at = NSEvent.mouseLocation;
    NSWindow *window = [NSApp windowWithWindowNumber:[NSWindow windowNumberAtPoint:at belowWindowWithWindowNumber:0]];
    NSNumber *number = number_of(window);
    if (!number) return false;
    NSPoint in = [window convertPointFromScreen:at];
    *id = number.unsignedLongLongValue;
    *x = (float)in.x;
    *y = (float)(window.contentView.bounds.size.height - in.y);
    return true;
}

bool bloodcode_window_fill(bool on) {
    NSWindow *window = numbered(0);
    if (!window || ((window.styleMask & NSWindowStyleMaskFullScreen) != 0) == on) return false;
    [window toggleFullScreen:nil];
    return true;
}

bool bloodcode_window_full(void) { return full; }

bool bloodcode_keys_down(void) {
    return NSEvent.modifierFlags & (NSEventModifierFlagCommand | NSEventModifierFlagShift | NSEventModifierFlagOption | NSEventModifierFlagControl);
}

bool bloodcode_window_clear(uint64_t number, bool on) {
    NSWindow *window = numbered(number);
    if (!window) return false;
    window.opaque = !on;
    // With nothing at all there, macOS gives each letter a shadow of its own.
    window.backgroundColor = on ? [NSColor.whiteColor colorWithAlphaComponent:0.001] : NSColor.windowBackgroundColor;
    [window invalidateShadow];
    return true;
}

bool bloodcode_window_clears(void) { return true; }

bool bloodcode_window_left_full(void) {
    bool was = left_full;
    left_full = false;
    return was;
}

bool bloodcode_window_fits(float x, float y, float w, float h) {
    NSRect bar = NSMakeRect(x, y + h - 20, w, 20);
    for (NSScreen *screen in NSScreen.screens) {
        NSRect seen = NSIntersectionRect(bar, screen.visibleFrame);
        if (seen.size.width >= 120 && seen.size.height >= 10) return true;
    }
    return false;
}

bool bloodcode_window_place(uint64_t number, float *x, float *y) {
    NSWindow *window = numbered(number);
    if (!window) return false;
    *x = (float)window.frame.origin.x;
    *y = (float)window.frame.origin.y;
    return true;
}

bool bloodcode_window_pointer(float *x, float *y) {
    NSPoint at = NSEvent.mouseLocation;
    *x = (float)at.x;
    *y = (float)at.y;
    return true;
}

int32_t bloodcode_window_fd(void) {
    ready();
    return ends[0];
}

uint32_t bloodcode_window_next(uint64_t *window, float *x, float *y, uint64_t *len) {
    ready();
    char seen[64];
    while (ends[0] >= 0 && read(ends[0], seen, sizeof seen) > 0) {}
    BloodcodeEvent *event = events.firstObject;
    if (!event) return BLOODCODE_NOTHING;
    *window = event.window;
    *x = (float)event.at.x;
    *y = (float)event.at.y;
    *len = event.paths.length;
    return event.kind;
}

void bloodcode_window_take(uint8_t *into, size_t room) {
    ready();
    NSData *paths = events.firstObject.paths;
    if (!events.count) return;
    if (paths.length && paths.length <= room) [paths getBytes:into length:paths.length];
    [events removeObjectAtIndex:0];
}

bool bloodcode_trash(const uint8_t *path, size_t path_len) {
    @autoreleasepool {
        NSString *name = [NSFileManager.defaultManager stringWithFileSystemRepresentation:(const char *)path length:path_len];
        return name.length && [NSFileManager.defaultManager trashItemAtURL:[NSURL fileURLWithPath:name] resultingItemURL:nil error:nil];
    }
}

// The keyboard does not come back by itself. The panel is still closing here, so this waits for that.
static void give_back(NSWindow *before) {
    dispatch_async(dispatch_get_main_queue(), ^{
        [NSApp activateIgnoringOtherApps:YES];
        [before makeKeyAndOrderFront:nil];
    });
}

bool bloodcode_window_choosing(void) { return choosing; }

bool bloodcode_window_name(const uint8_t *path, size_t path_len) {
    if (choosing) return false;
    NSString *name = [NSFileManager.defaultManager stringWithFileSystemRepresentation:(const char *)path length:path_len];
    if (!name.length) return false;
    choosing = true;
    NSWindow *before = NSApp.keyWindow ?: NSApp.mainWindow;
    NSSavePanel *panel = [NSSavePanel savePanel];
    panel.directoryURL = [NSURL fileURLWithPath:name.stringByDeletingLastPathComponent isDirectory:YES];
    panel.nameFieldStringValue = name.lastPathComponent;
    panel.showsHiddenFiles = YES;
    panel.extensionHidden = NO;
    [panel beginWithCompletionHandler:^(NSModalResponse answer) {
        choosing = false;
        tell(BLOODCODE_NAMED, NSZeroPoint, answer == NSModalResponseOK && panel.URL ? @[ panel.URL ] : nil);
        give_back(before);
    }];
    return true;
}

void bloodcode_window_open(void) {
    if (choosing) return;
    choosing = true;
    NSWindow *before = NSApp.keyWindow ?: NSApp.mainWindow;
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.canChooseFiles = YES;
    panel.canChooseDirectories = YES;
    panel.allowsMultipleSelection = YES;
    // Files whose names start with a dot are often the ones to edit.
    panel.showsHiddenFiles = YES;
    [panel beginWithCompletionHandler:^(NSModalResponse answer) {
        choosing = false;
        if (answer == NSModalResponseOK) tell(BLOODCODE_CHOSEN, NSZeroPoint, panel.URLs);
        give_back(before);
    }];
}

static NSData *pasted;

size_t bloodcode_clip_picture(void) {
    @autoreleasepool {
        NSPasteboard *board = NSPasteboard.generalPasteboard;
        pasted = [board dataForType:NSPasteboardTypePNG];
        // A picture copied in some programs is only there as TIFF, which no agent takes. A large one
        // goes as JPEG, because the agents' services refuse more than 5 MB in Base64.
        if (!pasted || pasted.length > 3500000) {
            NSData *raw = pasted ?: [board dataForType:NSPasteboardTypeTIFF];
            NSBitmapImageRep *image = raw ? [NSBitmapImageRep imageRepWithData:raw] : nil;
            NSData *png = pasted ?: [image representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
            if (png.length > 3500000) png = [image representationUsingType:NSBitmapImageFileTypeJPEG properties:@{NSImageCompressionFactor : @0.8}] ?: png;
            pasted = png;
        }
        return pasted.length;
    }
}

void bloodcode_clip_take(uint8_t *into, size_t room) {
    if (pasted.length && pasted.length <= room) [pasted getBytes:into length:pasted.length];
    pasted = nil;
}

bool bloodcode_clip_page(const uint8_t *page, size_t len) {
    @autoreleasepool {
        NSPasteboard *board = NSPasteboard.generalPasteboard;
        NSData *data = [NSData dataWithBytes:page length:len];
        [board addTypes:@[ NSPasteboardTypeHTML ] owner:nil];
        return [board setData:data forType:NSPasteboardTypeHTML];
    }
}
