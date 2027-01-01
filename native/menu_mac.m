#import <AppKit/AppKit.h>
#include "window.h"

// A row of the bar that BloodCode acts on.
@interface BloodcodePicker : NSObject <NSMenuItemValidation>
@end
@implementation BloodcodePicker
- (void)pick:(NSMenuItem *)row { bloodcode_window_tell(BLOODCODE_PICKED, [row.representedObject UTF8String]); }
- (BOOL)validateMenuItem:(NSMenuItem *)row { return (row.tag & 1) != 0; }
@end

static BloodcodePicker *picker;
// Everything that was put into the bar, the rows that `mark` counts, and the key that each of these shows.
static NSMutableArray<NSMenuItem *> *added, *rows;
static NSMutableArray<NSString *> *signs;
static bool is_open;
static NSData *next_text, *next_marks;
static NSMenuItem *full;

// `ui` offers keys to the bar before the window. There they would do what the row does, wherever the keyboard is, and
// the person's own shortcuts and their conditions would not count. So the rows only have keys while the bar is in use.
static void show_keys(bool on) {
    for (NSUInteger i = 0; i < rows.count; i++) if (rows[i].target == picker) rows[i].keyEquivalent = on ? signs[i] : @"";
}

static void mark(NSData *marks) {
    const uint8_t *each = marks.bytes;
    for (NSUInteger i = 0; i < rows.count && i < marks.length; i++) {
        if (rows[i].target != picker) continue;
        rows[i].tag = each[i] & 1;
        // The Mac asks `validateMenuItem` only when a menu opens, and other programs, such as VoiceOver, look before that.
        rows[i].enabled = each[i] & 1;
        rows[i].state = each[i] & 2 ? NSControlStateValueOn : NSControlStateValueOff;
    }
}

static NSMenu *menu_of(NSMenu *bar, NSString *name) {
    for (NSMenuItem *item in bar.itemArray) if ([item.submenu.title isEqualToString:name]) return item.submenu;
    return nil;
}

// Where our rows start in a menu that was there before.
static NSInteger start_in(NSMenu *menu, bool is_first) {
    if (is_first) return 0;
    NSInteger all = [menu indexOfItemWithTarget:nil andAction:@selector(selectAll:)];
    return all < 0 ? menu.numberOfItems : all + 1;
}

static NSMenuItem *put(NSMenu *menu, NSInteger at, NSMenuItem *item) {
    [menu insertItem:item atIndex:at];
    [added addObject:item];
    return item;
}

static void build(NSMenu *bar, NSString *text) {
    for (NSMenuItem *item in added) if (item != full) [item.menu removeItem:item];
    added = [NSMutableArray new];
    rows = [NSMutableArray new];
    signs = [NSMutableArray new];
    // The menus that are open, the innermost last, and where the next row goes in each.
    NSMutableArray<NSMenu *> *open = [NSMutableArray new];
    NSMutableArray<NSNumber *> *at = [NSMutableArray new];
    NSMenu *window = menu_of(bar, @"Window");
    for (NSString *line in [text componentsSeparatedByString:@"\n"]) {
        NSArray<NSString *> *part = [line componentsSeparatedByString:@"\t"];
        NSMenu *into = open.lastObject;
        NSInteger place = at.lastObject.integerValue;
        if ([part[0] isEqualToString:@"{"] && part.count == 2) {
            NSMenu *menu = nil;
            if (!into) {
                // The first menu is the app's own, whatever its name is.
                bool is_first = [part[1] isEqualToString:@"BloodCode"];
                menu = is_first ? bar.itemArray.firstObject.submenu : menu_of(bar, part[1]);
                if (menu) {
                    [open addObject:menu];
                    [at addObject:@(start_in(menu, is_first))];
                    continue;
                }
            }
            menu = [[NSMenu alloc] initWithTitle:part[1]];
            NSMenuItem *item = [[NSMenuItem alloc] initWithTitle:part[1] action:nil keyEquivalent:@""];
            item.submenu = menu;
            if (into) {
                put(into, place, item);
                at[at.count - 1] = @(place + 1);
            } else {
                // File comes before Edit, and the others before Window, but Help after it.
                NSMenuItem *edit = menu_of(bar, @"Edit") ? bar.itemArray[[bar indexOfItemWithSubmenu:menu_of(bar, @"Edit")]] : nil;
                NSInteger where = bar.numberOfItems;
                if ([part[1] isEqualToString:@"File"] && edit) where = [bar indexOfItem:edit];
                else if ([part[1] isEqualToString:@"Selection"] && edit) where = [bar indexOfItem:edit] + 1;
                else if (![part[1] isEqualToString:@"Help"] && window) where = [bar indexOfItemWithSubmenu:window];
                put(bar, where, item);
                if ([part[1] isEqualToString:@"Help"]) NSApp.helpMenu = menu;
            }
            [open addObject:menu];
            [at addObject:@0];
        } else if ([part[0] isEqualToString:@"}"] && into) {
            [open removeLastObject];
            [at removeLastObject];
        } else if ([part[0] isEqualToString:@"-"] && into) {
            put(into, place, [NSMenuItem separatorItem]);
            at[at.count - 1] = @(place + 1);
        } else if ([part[0] isEqualToString:@"!"] && into) {
            // `ui` made this row, and the Mac changes what it says and its key.
            if (!full) {
                NSMenu *view = menu_of(bar, @"View");
                NSInteger was = [view indexOfItemWithTarget:nil andAction:@selector(toggleFullScreen:)];
                full = was < 0 ? nil : view.itemArray[was];
            }
            NSMenuItem *row = full ?: [[NSMenuItem alloc] initWithTitle:part[2] action:@selector(toggleFullScreen:) keyEquivalent:@""];
            NSMenu *old = row.menu;
            if (old) {
                NSInteger was = [old indexOfItem:row];
                [old removeItem:row];
                if (old == open.firstObject && was < at.firstObject.integerValue) at[0] = @(at.firstObject.integerValue - 1);
            }
            put(into, place, row);
            [rows addObject:row];
            [signs addObject:@""];
            at[at.count - 1] = @(place + 1);
        } else if ([part[0] isEqualToString:@"+"] && part.count == 5 && into) {
            NSMenuItem *row = [[NSMenuItem alloc] initWithTitle:part[2] action:@selector(pick:) keyEquivalent:@""];
            row.target = picker;
            row.representedObject = part[1];
            int mods = part[4].intValue;
            row.keyEquivalentModifierMask = (mods & 1 ? NSEventModifierFlagCommand : 0) | (mods & 2 ? NSEventModifierFlagShift : 0)
                | (mods & 4 ? NSEventModifierFlagOption : 0) | (mods & 8 ? NSEventModifierFlagControl : 0);
            unichar sign = (unichar)part[3].intValue;
            put(into, place, row);
            [rows addObject:row];
            [signs addObject:sign ? [NSString stringWithCharacters:&sign length:1] : @""];
            at[at.count - 1] = @(place + 1);
        }
    }
    // The app's own menu goes on with rows that were there.
    NSMenu *own = bar.itemArray.firstObject.submenu;
    if (own.numberOfItems > 1 && [added containsObject:own.itemArray[0]]) {
        NSMenuItem *about = [[NSMenuItem alloc] initWithTitle:@"About BloodCode" action:@selector(orderFrontStandardAboutPanel:) keyEquivalent:@""];
        put(own, 1, [NSMenuItem separatorItem]);
        put(own, 0, about);
        put(own, 1, [NSMenuItem separatorItem]);
    }
}

// A menu that is on screen stays as it is until it closes.
static void catch_up(void) {
    NSMenu *bar = NSApp.mainMenu;
    if (is_open || !bar) return;
    if (next_text) build(bar, [[NSString alloc] initWithData:next_text encoding:NSUTF8StringEncoding]);
    if (next_marks) mark(next_marks);
    next_text = next_marks = nil;
}

bool bloodcode_menu_set(const uint8_t *text, size_t len) {
    @autoreleasepool {
        NSMenu *bar = NSApp.mainMenu;
        if (!bar.numberOfItems) return false;
        if (!picker) {
            picker = [BloodcodePicker new];
            NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
            [center addObserverForName:NSMenuDidBeginTrackingNotification object:bar queue:nil usingBlock:^(NSNotification *note) { (void)note; is_open = true; show_keys(true); }];
            [center addObserverForName:NSMenuDidEndTrackingNotification object:bar queue:nil usingBlock:^(NSNotification *note) { (void)note; is_open = false; show_keys(false); catch_up(); }];
        }
        next_text = [NSData dataWithBytes:text length:len];
        next_marks = nil;
        catch_up();
        return true;
    }
}

void bloodcode_menu_mark(const uint8_t *marks, size_t len) {
    @autoreleasepool {
        next_marks = [NSData dataWithBytes:marks length:len];
        catch_up();
    }
}
