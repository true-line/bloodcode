// What a screen reader needs and `ui` does not do: reading a text by line and by part, hearing of a caret that moved, and
// what the person set for all apps.
#import <AppKit/AppKit.h>
#import <objc/runtime.h>
#include "window.h"

// The elements that `ui` makes. Only what is used here.
@interface NSObject (BloodcodeSpoken)
@property(readonly) uint8_t roleRaw;
@property(readonly) uint8_t flagsRaw;
@property(readonly) NSString *valueText;
@property(readonly) id store;
@property(readonly) NSView *hostView;
@end

// A text field of `ui`, and our own mark for one with many lines (`textview.MANY_LINES`).
enum { FIELD = 8, MANY_LINES = 64 };

static bool is_text(id self) { return [self roleRaw] == FIELD && ([self flagsRaw] & MANY_LINES); }

static NSString *text_of(id self) { NSString *text = [self valueText]; return text ? text : @""; }

static NSAccessibilityRole (*plain_role)(id, SEL);

static NSAccessibilityRole role(id self, SEL op) { return is_text(self) ? NSAccessibilityTextAreaRole : plain_role(self, op); }

static NSRange inside(NSString *text, NSRange r) {
    if (r.location > text.length) return NSMakeRange(text.length, 0);
    return NSMakeRange(r.location, MIN(r.length, text.length - r.location));
}

static NSString *string_for(id self, SEL op, NSRange r) { (void)op; NSString *text = text_of(self); return [text substringWithRange:inside(text, r)]; }

static NSAttributedString *rich_for(id self, SEL op, NSRange r) { return [[NSAttributedString alloc] initWithString:string_for(self, op, r)]; }

static NSInteger line_for(id self, SEL op, NSInteger index) {
    (void)op;
    NSString *text = text_of(self);
    NSInteger line = 0, end = MIN(index, (NSInteger)text.length);
    for (NSInteger i = 0; i < end; i++) line += [text characterAtIndex:(NSUInteger)i] == '\n';
    return line;
}

static NSRange range_for_line(id self, SEL op, NSInteger line) {
    (void)op;
    NSString *text = text_of(self);
    NSUInteger from = 0;
    for (; line > 0; line--) {
        NSRange end = [text rangeOfString:@"\n" options:NSLiteralSearch range:NSMakeRange(from, text.length - from)];
        if (end.location == NSNotFound) return NSMakeRange(NSNotFound, 0);
        from = end.location + 1;
    }
    NSRange end = [text rangeOfString:@"\n" options:NSLiteralSearch range:NSMakeRange(from, text.length - from)];
    return NSMakeRange(from, (end.location == NSNotFound ? text.length : end.location + 1) - from);
}

static NSRange range_for_index(id self, SEL op, NSInteger index) {
    (void)op;
    NSString *text = text_of(self);
    if (index < 0 || (NSUInteger)index >= text.length) return NSMakeRange(text.length, 0);
    return [text rangeOfComposedCharacterSequenceAtIndex:(NSUInteger)index];
}

static NSRange all_of(id self, SEL op) { (void)op; return NSMakeRange(0, text_of(self).length); }

static NSInteger caret_line(id self, SEL op) {
    NSRange r = [self accessibilitySelectedTextRange];
    return r.location == NSNotFound ? 0 : line_for(self, op, (NSInteger)r.location);
}

// Only the place of the caret is known here. Other parts get the frame of the whole text.
static NSRect frame_for(id self, SEL op, NSRange r) {
    (void)op;
    NSRange caret = [self accessibilitySelectedTextRange];
    NSView *view = [[self store] hostView];
    if (caret.location != NSNotFound && caret.location >= r.location && caret.location <= NSMaxRange(r) && [view conformsToProtocol:@protocol(NSTextInputClient)]) {
        NSRect rect = [(id<NSTextInputClient>)view firstRectForCharacterRange:caret actualRange:NULL];
        // A line is marked from the edge of the text.
        NSRect frame = [self accessibilityFrame];
        if (r.length > 1) { rect.origin.x = frame.origin.x; rect.size.width = frame.size.width; }
        return rect;
    }
    return [self accessibilityFrame];
}

static void select_range(id self, SEL op, NSRange r) {
    (void)op;
    if (![self isAccessibilityFocused]) return;
    r = inside(text_of(self), r);
    bloodcode_window_tell(BLOODCODE_SELECT, [NSString stringWithFormat:@"%lu %lu", (unsigned long)r.location, (unsigned long)r.length].UTF8String);
}

static BOOL (*plain_allowed)(id, SEL, SEL);

// Only a text has the first ones, so that nothing else looks like one.
static BOOL allowed(id self, SEL op, SEL what) {
    if ([self roleRaw] != FIELD && (what == @selector(accessibilityStringForRange:) || what == @selector(accessibilityAttributedStringForRange:) || what == @selector(accessibilityLineForIndex:)
        || what == @selector(accessibilityRangeForLine:) || what == @selector(accessibilityRangeForIndex:) || what == @selector(accessibilityVisibleCharacterRange)
        || what == @selector(accessibilityInsertionPointLineNumber) || what == @selector(accessibilityFrameForRange:) || what == @selector(setAccessibilitySelectedTextRange:))) return NO;
    // `ui` calls everything collapsed that is not expanded, a text too. Our labels say it where it matters.
    if (what == @selector(isAccessibilityExpanded) || what == @selector(setAccessibilityExpanded:)) return NO;
    return plain_allowed(self, op, what);
}

// Before the first element is made, because the system looks only once at what a class answers.
__attribute__((constructor)) static void teach(void) {
    Class c = NSClassFromString(@"UiA11yElement");
    Method own = class_getInstanceMethod(c, @selector(accessibilityRole));
    if (!own || !class_getInstanceMethod(c, @selector(valueText)) || !class_getInstanceMethod(c, @selector(flagsRaw))) return;
    plain_role = (NSAccessibilityRole(*)(id, SEL))method_getImplementation(own);
    method_setImplementation(own, (IMP)role);
    Method asked = class_getInstanceMethod(c, @selector(isAccessibilitySelectorAllowed:));
    if (asked) {
        plain_allowed = (BOOL(*)(id, SEL, SEL))method_getImplementation(asked);
        class_replaceMethod(c, @selector(isAccessibilitySelectorAllowed:), (IMP)allowed, method_getTypeEncoding(asked));
    }
    NSString *range = @(@encode(NSRange)), *rect = @(@encode(NSRect)), *number = @(@encode(NSInteger));
    class_addMethod(c, @selector(accessibilityStringForRange:), (IMP)string_for, [NSString stringWithFormat:@"@@:%@", range].UTF8String);
    class_addMethod(c, @selector(accessibilityAttributedStringForRange:), (IMP)rich_for, [NSString stringWithFormat:@"@@:%@", range].UTF8String);
    class_addMethod(c, @selector(accessibilityLineForIndex:), (IMP)line_for, [NSString stringWithFormat:@"%@@:%@", number, number].UTF8String);
    class_addMethod(c, @selector(accessibilityRangeForLine:), (IMP)range_for_line, [NSString stringWithFormat:@"%@@:%@", range, number].UTF8String);
    class_addMethod(c, @selector(accessibilityRangeForIndex:), (IMP)range_for_index, [NSString stringWithFormat:@"%@@:%@", range, number].UTF8String);
    class_addMethod(c, @selector(accessibilityVisibleCharacterRange), (IMP)all_of, [NSString stringWithFormat:@"%@@:", range].UTF8String);
    class_addMethod(c, @selector(accessibilityInsertionPointLineNumber), (IMP)caret_line, [NSString stringWithFormat:@"%@@:", number].UTF8String);
    class_addMethod(c, @selector(accessibilityFrameForRange:), (IMP)frame_for, [NSString stringWithFormat:@"%@@:%@", rect, range].UTF8String);
    class_addMethod(c, @selector(setAccessibilitySelectedTextRange:), (IMP)select_range, [NSString stringWithFormat:@"v@:%@", range].UTF8String);
}

void bloodcode_spoken_moved(void) {
    id view = NSApp.keyWindow.firstResponder;
    id at = [view respondsToSelector:@selector(accessibilityFocusedUIElement)] ? [view accessibilityFocusedUIElement] : nil;
    if ([at respondsToSelector:@selector(roleRaw)] && is_text(at)) NSAccessibilityPostNotification(at, NSAccessibilitySelectedTextChangedNotification);
}

void bloodcode_play(const uint8_t *wav, size_t len, float volume) {
    // A sound that nobody holds stops, so each is kept until it has ended.
    static NSMutableArray<NSSound *> *playing;
    if (!playing) playing = [NSMutableArray new];
    for (NSUInteger i = playing.count; i > 0; i--) if (![playing[i - 1] isPlaying]) [playing removeObjectAtIndex:i - 1];
    NSSound *sound = [[NSSound alloc] initWithData:[NSData dataWithBytes:wav length:len]];
    if (!sound) return;
    sound.volume = volume;
    [playing addObject:sound];
    [sound play];
}

void bloodcode_call(const uint8_t *text, size_t len) {
    @autoreleasepool {
        NSString *said = [[NSString alloc] initWithBytes:text length:len encoding:NSUTF8StringEncoding];
        if (!said.length) return;
        if (!NSApp.active) {
            static bool listens;
            if (!listens) {
                listens = true;
                [NSNotificationCenter.defaultCenter addObserverForName:NSApplicationDidBecomeActiveNotification object:nil queue:nil usingBlock:^(NSNotification *note) { (void)note; NSApp.dockTile.badgeLabel = nil; }];
            }
            NSApp.dockTile.badgeLabel = @"1";
            [NSApp requestUserAttention:NSInformationalRequest];
        }
        // The system's own way needs an app bundle and closes a program without one. The words are an argument and never
        // part of the script, and the title before them keeps them from being read as an option.
        NSTask *task = [NSTask new];
        task.executableURL = [NSURL fileURLWithPath:@"/usr/bin/osascript"];
        task.arguments = @[ @"-e", @"on run argv", @"-e", @"display notification (item 2 of argv) with title (item 1 of argv)", @"-e", @"end run", @"BloodCode", said ];
        task.standardInput = task.standardOutput = task.standardError = NSFileHandle.fileHandleWithNullDevice;
        [task launchAndReturnError:nil];
    }
}

@interface BloodcodeSenses : NSObject
@end
@implementation BloodcodeSenses
- (void)observeValueForKeyPath:(NSString *)path ofObject:(id)object change:(NSDictionary *)change context:(void *)context {
    (void)path, (void)object, (void)change, (void)context;
    dispatch_async(dispatch_get_main_queue(), ^{ bloodcode_window_tell(BLOODCODE_SENSES, ""); });
}
- (void)changed:(NSNotification *)note { (void)note; bloodcode_window_tell(BLOODCODE_SENSES, ""); }
@end

uint32_t bloodcode_senses(void) {
    static BloodcodeSenses *watcher;
    NSWorkspace *all = NSWorkspace.sharedWorkspace;
    if (!watcher) {
        watcher = [BloodcodeSenses new];
        [all addObserver:watcher forKeyPath:@"voiceOverEnabled" options:NSKeyValueObservingOptionNew context:NULL];
        [all.notificationCenter addObserver:watcher selector:@selector(changed:) name:NSWorkspaceAccessibilityDisplayOptionsDidChangeNotification object:nil];
        [NSDistributedNotificationCenter.defaultCenter addObserver:watcher selector:@selector(changed:) name:@"AppleInterfaceThemeChangedNotification" object:nil];
    }
    // The setting itself, because the window's own look follows our theme.
    BOOL dark = [[NSUserDefaults.standardUserDefaults stringForKey:@"AppleInterfaceStyle"] isEqualToString:@"Dark"];
    return (all.voiceOverEnabled ? 1 : 0) | (all.accessibilityDisplayShouldReduceMotion ? 2 : 0)
        // As in VS Code, inverted colours count as more contrast.
        | (all.accessibilityDisplayShouldIncreaseContrast || all.accessibilityDisplayShouldInvertColors ? 4 : 0)
        | (all.accessibilityDisplayShouldDifferentiateWithoutColor ? 8 : 0) | (dark ? 0 : 16)
        | (all.accessibilityDisplayShouldReduceTransparency ? 32 : 0);
}
