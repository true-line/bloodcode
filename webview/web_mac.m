#import <AppKit/AppKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <WebKit/WebKit.h>
#include <fcntl.h>
#include <limits.h>
#include <sys/stat.h>
#include <unistd.h>
#include "web.h"

// Where a page's own files come from. tools/exthost/bundle.mjs gives extensions the same address.
static NSString *const SCHEME = @"bloodcode-file";
static NSString *const HOME = @"bloodcode-file://file%2B.vscode-resource.vscode-cdn.net/";
// A page may not fill the memory with one file.
static const off_t MOST_FILE = 256 << 20;
// Nor may a page that talks without end. What it says past this is lost.
static const NSUInteger MOST_EVENTS = 10000;

@interface BloodcodeWebEvent : NSObject
@property uint32_t kind, from;
@property(strong) NSData *text;
@end
@implementation BloodcodeWebEvent
@end

static NSMutableArray<BloodcodeWebEvent *> *events;
static int ends[2] = {-1, -1};

static void ready(void) {
    if (events) return;
    events = [NSMutableArray new];
    if (pipe(ends) != 0) { ends[0] = ends[1] = -1; return; }
    for (int i = 0; i < 2; i++) {
        fcntl(ends[i], F_SETFL, O_NONBLOCK);
        fcntl(ends[i], F_SETFD, FD_CLOEXEC);
    }
}

static void tell(uint32_t kind, uint32_t from, NSString *text) {
    ready();
    if (events.count >= MOST_EVENTS) return;
    BloodcodeWebEvent *event = [BloodcodeWebEvent new];
    event.kind = kind;
    event.from = from;
    event.text = [text dataUsingEncoding:NSUTF8StringEncoding allowLossyConversion:YES] ?: [NSData data];
    [events addObject:event];
    // A full pipe already wakes the reader.
    if (ends[1] >= 0) (void)!write(ends[1], "", 1);
}

static NSString *text_of(const uint8_t *bytes, size_t len) {
    return [[NSString alloc] initWithBytes:bytes length:len encoding:NSUTF8StringEncoding] ?: @"";
}

@interface BloodcodeWebView : WKWebView
@property uint32_t from;
// The window is handing it the keyboard.
@property bool given;
// Undo and Redo are the window's, because the page is the editor of a file.
@property bool steps;
@end

// Gives the keyboard to the window's own view, which is the lowest one that takes keys.
static void take_back(NSWindow *window) {
    for (NSView *v in window.contentView.subviews) if (![v isKindOfClass:WKWebView.class] && v.acceptsFirstResponder) { [window makeFirstResponder:v]; return; }
}

@implementation BloodcodeWebView
// The page sees every key. The window also hears of the ones that can be a shortcut, except those
// that edit text here.
- (BOOL)performKeyEquivalent:(NSEvent *)event {
    NSView *has = [self.window.firstResponder isKindOfClass:NSView.class] ? (NSView *)self.window.firstResponder : nil;
    if (![has isDescendantOf:self]) return NO;
    NSEventModifierFlags held = event.modifierFlags & NSEventModifierFlagDeviceIndependentFlagsMask;
    NSString *key = event.charactersIgnoringModifiers.lowercaseString ?: @"";
    bool edits = !(held & (NSEventModifierFlagControl | NSEventModifierFlagOption)) && key.length == 1 && [@"acvxz" containsString:key];
    bool steps = self.steps && edits && [key isEqualToString:@"z"] && (held & NSEventModifierFlagCommand);
    if ((!edits || steps) && (held & (NSEventModifierFlagCommand | NSEventModifierFlagControl))) {
        tell(BLOODCODE_WEB_KEY, self.from, [NSString stringWithFormat:@"%c%c%c%c%@",
            held & NSEventModifierFlagCommand ? 'M' : '-', held & NSEventModifierFlagShift ? 'S' : '-',
            held & NSEventModifierFlagOption ? 'A' : '-', held & NSEventModifierFlagControl ? 'C' : '-', key]);
    }
    if (steps) return YES;
    // The menu would close the whole window with this one, also after the page is gone.
    if ((held & NSEventModifierFlagCommand) && [key isEqualToString:@"w"]) return YES;
    return [super performKeyEquivalent:event];
}
// WebKit hands the keyboard to a page whose script or `autofocus` asks for it. Here only the window or a click does.
- (BOOL)becomeFirstResponder {
    NSEvent *now = NSApp.currentEvent;
    bool clicked = now.type == NSEventTypeLeftMouseDown && now.window == self.window
        && NSPointInRect([self convertPoint:now.locationInWindow fromView:nil], self.bounds);
    if (self.given || clicked) return [super becomeFirstResponder];
    // The view that had it has let go of it by now.
    NSWindow *window = self.window;
    dispatch_async(dispatch_get_main_queue(), ^{ if (window.firstResponder == window) take_back(window); });
    return NO;
}
- (BOOL)acceptsFirstMouse:(NSEvent *)event { (void)event; return YES; }
@end

@interface BloodcodePanel : NSObject <WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler, WKURLSchemeHandler>
@property uint32_t from;
@property(strong) BloodcodeWebView *view;
@property(strong) NSArray<NSString *> *roots;
@property bool scripts, here;
// The page that is on its way, until it takes the old one's place.
@property(strong) WKNavigation *coming;
@property(strong) NSString *html;
// Something else asked to go elsewhere since then. That can end the way of the new page without a word.
@property bool disturbed;
@property(strong) NSMutableArray<NSString *> *waiting;
@property(strong) NSMutableSet<id<WKURLSchemeTask>> *tasks;
@end

// The file's real path when it is inside one of the folders. A link can't lead out of them.
static NSString *inside(NSArray<NSString *> *roots, NSString *path) {
    char real[PATH_MAX], root[PATH_MAX];
    if (!path.length || !realpath(path.fileSystemRepresentation, real)) return nil;
    for (NSString *one in roots) {
        if (!one.length || !realpath(one.fileSystemRepresentation, root)) continue;
        size_t len = strlen(root);
        if (len == 1 || (strncmp(real, root, len) == 0 && real[len] == '/')) return @(real);
    }
    return nil;
}

// A folder on the way can be another one by now. So it asks where the open file is.
static NSData *contents(NSArray<NSString *> *roots, NSString *path) {
    int fd = open(path.fileSystemRepresentation, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return nil;
    struct stat s;
    NSData *data = nil;
    char at[PATH_MAX];
    bool same = fcntl(fd, F_GETPATH, at) == 0 && inside(roots, @(at));
    if (same && fstat(fd, &s) == 0 && S_ISREG(s.st_mode) && s.st_size <= MOST_FILE) {
        data = [[[NSFileHandle alloc] initWithFileDescriptor:fd closeOnDealloc:NO] readDataUpToLength:(NSUInteger)s.st_size error:nil];
    }
    close(fd);
    return data;
}

static NSString *kind_of(NSString *path) {
    NSString *end = path.pathExtension.lowercaseString;
    NSString *known = @{@"js" : @"text/javascript", @"mjs" : @"text/javascript", @"cjs" : @"text/javascript", @"css" : @"text/css", @"json" : @"application/json",
        @"map" : @"application/json", @"html" : @"text/html", @"svg" : @"image/svg+xml", @"wasm" : @"application/wasm", @"woff" : @"font/woff", @"woff2" : @"font/woff2",
        @"ttf" : @"font/ttf", @"txt" : @"text/plain", @"md" : @"text/markdown"}[end];
    return known ?: [UTType typeWithFilenameExtension:end].preferredMIMEType ?: @"application/octet-stream";
}

// WebKit also calls it a click when a script presses a link, or a website in a frame. This only hears the person, in the
// page's own document. It runs apart from the page's scripts, which can't reach `link`.
static NSString *const CLICKS =
    @"document.addEventListener('click', e => {"
     "  if (!e.isTrusted) return;"
     "  const link = e.composedPath().find(x => x.tagName && x.tagName.toLowerCase() === 'a' && x.href);"
     "  if (!link || (link.getAttribute('href') || '').startsWith('#')) return;"
     "  e.preventDefault();"
     "  webkit.messageHandlers.link.postMessage(String(link.href.baseVal || link.href));"
     "});";

static WKContentWorld *apart(void) { return [WKContentWorld worldWithName:@"bloodcode"]; }

@implementation BloodcodePanel

- (void)load {
    self.disturbed = false;
    self.coming = [self.view loadHTMLString:self.html baseURL:[NSURL URLWithString:HOME]];
    [self check:self.coming];
}

// The old page may ask to go elsewhere at any time, and WebKit then forgets the new one. So it is sent again until it is there.
- (void)check:(WKNavigation *)navigation {
    __weak BloodcodePanel *panel = self;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 250 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
        if (!navigation || panel.coming != navigation) return;
        if (panel.disturbed) [panel load];
        else [panel check:navigation];
    });
}

- (void)userContentController:(WKUserContentController *)c didReceiveScriptMessage:(WKScriptMessage *)message {
    (void)c;
    if (![message.body isKindOfClass:NSString.class] || !message.frameInfo.isMainFrame) return;
    if ([message.name isEqual:@"link"]) { tell(BLOODCODE_WEB_LINK, self.from, message.body); return; }
    if ([message.body isEqual:@"ready"]) {
        if (self.coming) return;
        self.here = true;
        NSArray<NSString *> *all = self.waiting;
        self.waiting = [NSMutableArray new];
        for (NSString *script in all) [self.view evaluateJavaScript:script completionHandler:nil];
        return;
    }
    tell(BLOODCODE_WEB_SAID, self.from, message.body);
}

// A page stays where it is. `CLICKS` tells the window about the links that the person clicks.
- (void)webView:(WKWebView *)view decidePolicyForNavigationAction:(WKNavigationAction *)action preferences:(WKWebpagePreferences *)preferences
                                                  decisionHandler:(void (^)(WKNavigationActionPolicy, WKWebpagePreferences *))decide {
    (void)view;
    preferences.allowsContentJavaScript = self.scripts;
    NSURL *url = action.request.URL;
    if (action.targetFrame && !action.targetFrame.isMainFrame) {
        bool fine = [@[ @"http", @"https", @"about", @"data", @"blob" ] containsObject:url.scheme.lowercaseString ?: @""];
        decide(fine ? WKNavigationActionPolicyAllow : WKNavigationActionPolicyCancel, preferences);
        return;
    }
    NSString *text = url.absoluteString ?: @"";
    // The old page still runs while a new one is coming, and may not put another address in its place.
    if (self.coming && [text isEqual:HOME]) { decide(WKNavigationActionPolicyAllow, preferences); return; }
    if ([text hasPrefix:[HOME stringByAppendingString:@"#"]]) { decide(WKNavigationActionPolicyAllow, preferences); return; }
    self.disturbed = true;
    decide(WKNavigationActionPolicyCancel, preferences);
}

- (void)webView:(WKWebView *)view didCommitNavigation:(WKNavigation *)navigation {
    (void)view;
    if (navigation != self.coming) { self.disturbed = true; return; }
    self.coming = nil;
    self.html = nil;
}

- (WKWebView *)webView:(WKWebView *)view createWebViewWithConfiguration:(WKWebViewConfiguration *)configuration
                                                    forNavigationAction:(WKNavigationAction *)action windowFeatures:(WKWindowFeatures *)features {
    (void)view, (void)configuration, (void)action, (void)features;
    return nil;
}

- (void)webViewWebContentProcessDidTerminate:(WKWebView *)view {
    (void)view;
    self.here = false;
    tell(BLOODCODE_WEB_ENDED, self.from, @"");
}

- (void)webView:(WKWebView *)view startURLSchemeTask:(id<WKURLSchemeTask>)task {
    (void)view;
    NSURL *url = task.request.URL;
    NSString *host = [url.host.lowercaseString stringByRemovingPercentEncoding] ?: @"";
    // A website in a frame of the page may not have these files, only the page itself.
    bool own = true;
    for (NSString *name in @[ @"Origin", @"Referer" ]) {
        NSString *asks = [task.request valueForHTTPHeaderField:name].lowercaseString;
        if (asks && ![[asks stringByAppendingString:@"/"] hasPrefix:HOME.lowercaseString]) own = false;
    }
    NSString *path = own && [host hasPrefix:@"file+."] ? url.path : @"";
    NSArray<NSString *> *roots = self.roots;
    [self.tasks addObject:task];
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        NSString *real = inside(roots, path);
        NSData *data = real ? contents(roots, real) : nil;
        dispatch_async(dispatch_get_main_queue(), ^{
            // One that was stopped must not be answered.
            if (![self.tasks containsObject:task]) return;
            [self.tasks removeObject:task];
            NSDictionary *about = @{@"Content-Type" : data ? kind_of(real) : @"text/plain", @"Content-Length" : @(data.length).stringValue,
                @"Access-Control-Allow-Origin" : [HOME substringToIndex:HOME.length - 1], @"Cache-Control" : @"no-cache"};
            [task didReceiveResponse:[[NSHTTPURLResponse alloc] initWithURL:url statusCode:data ? 200 : 404 HTTPVersion:@"HTTP/1.1" headerFields:about]];
            if (data) [task didReceiveData:data];
            [task didFinish];
        });
    });
}

- (void)webView:(WKWebView *)view stopURLSchemeTask:(id<WKURLSchemeTask>)task {
    (void)view;
    [self.tasks removeObject:task];
}
@end

// The page's messages reach its panel through this, because a page keeps what it sends to alive.
@interface BloodcodeEar : NSObject <WKScriptMessageHandler>
@property(weak) BloodcodePanel *panel;
@end
@implementation BloodcodeEar
- (void)userContentController:(WKUserContentController *)c didReceiveScriptMessage:(WKScriptMessage *)message { [self.panel userContentController:c didReceiveScriptMessage:message]; }
@end

static NSMutableDictionary<NSNumber *, BloodcodePanel *> *panels;

bool bloodcode_web_open(uint32_t id) {
    ready();
    if (!panels) panels = [NSMutableDictionary new];
    NSWindow *window = nil;
    for (NSWindow *w in NSApp.windows) if ((w.styleMask & NSWindowStyleMaskTitled) && ![w isKindOfClass:NSPanel.class]) { window = w; break; }
    if (!window || panels[@(id)]) return false;
    BloodcodePanel *panel = [BloodcodePanel new];
    panel.from = id;
    panel.roots = @[];
    panel.waiting = [NSMutableArray new];
    panel.tasks = [NSMutableSet new];
    WKWebViewConfiguration *how = [WKWebViewConfiguration new];
    // Nothing a page keeps outlives it, and no page sees another's. What must last goes through `setState`.
    how.websiteDataStore = [WKWebsiteDataStore nonPersistentDataStore];
    [how setURLSchemeHandler:panel forURLScheme:SCHEME];
    BloodcodeEar *ear = [BloodcodeEar new];
    ear.panel = panel;
    [how.userContentController addScriptMessageHandler:ear name:@"bloodcode"];
    [how.userContentController addScriptMessageHandler:ear contentWorld:apart() name:@"link"];
    panel.view = [[BloodcodeWebView alloc] initWithFrame:NSZeroRect configuration:how];
    panel.view.from = id;
    panel.view.navigationDelegate = panel;
    panel.view.UIDelegate = panel;
    panel.view.hidden = YES;
    // Without this a new page flashes white.
    @try { [panel.view setValue:@NO forKey:@"drawsBackground"]; } @catch (NSException *e) { (void)e; }
    // `ui` looks for other views above its own, and draws its menus over them.
    [window.contentView addSubview:panel.view positioned:NSWindowAbove relativeTo:nil];
    panels[@(id)] = panel;
    return true;
}

void bloodcode_web_rules(uint32_t id, bool scripts, bool steps, const uint8_t *roots, size_t roots_len) {
    BloodcodePanel *panel = panels[@(id)];
    NSMutableArray<NSString *> *all = [NSMutableArray new];
    for (NSString *one in [text_of(roots, roots_len) componentsSeparatedByString:@"\0"]) if (one.length) [all addObject:one];
    panel.scripts = scripts;
    panel.view.steps = steps;
    panel.roots = all;
}

void bloodcode_web_page(uint32_t id, const uint8_t *script, size_t script_len, const uint8_t *html, size_t html_len) {
    BloodcodePanel *panel = panels[@(id)];
    if (!panel) return;
    WKUserContentController *c = panel.view.configuration.userContentController;
    [c removeAllUserScripts];
    [c addUserScript:[[WKUserScript alloc] initWithSource:text_of(script, script_len) injectionTime:WKUserScriptInjectionTimeAtDocumentStart forMainFrameOnly:YES]];
    [c addUserScript:[[WKUserScript alloc] initWithSource:CLICKS injectionTime:WKUserScriptInjectionTimeAtDocumentStart forMainFrameOnly:YES inContentWorld:apart()]];
    panel.here = false;
    panel.html = text_of(html, html_len);
    [panel load];
}

void bloodcode_web_run(uint32_t id, const uint8_t *script, size_t script_len) {
    BloodcodePanel *panel = panels[@(id)];
    if (panel.here) [panel.view evaluateJavaScript:text_of(script, script_len) completionHandler:nil];
    else [panel.waiting addObject:text_of(script, script_len)];
}

void bloodcode_web_place(uint32_t id, int64_t window, float x, float y, float w, float h, bool shown) {
    BloodcodePanel *panel = panels[@(id)];
    NSWindow *there = window > 0 ? [NSApp windowWithWindowNumber:window] : nil;
    if (panel && there && there != panel.view.window) {
        bloodcode_web_focus(id, false);
        [there.contentView addSubview:panel.view positioned:NSWindowAbove relativeTo:nil];
    }
    NSView *root = panel.view.superview;
    if (!root) return;
    if (!shown) bloodcode_web_focus(id, false);
    CGFloat top = root.isFlipped ? y : root.bounds.size.height - y - h;
    NSRect place = NSMakeRect(x, top, w, h);
    if (!NSEqualRects(place, panel.view.frame)) panel.view.frame = place;
    if (panel.view.hidden == shown) panel.view.hidden = !shown;
}

void bloodcode_web_focus(uint32_t id, bool on) {
    BloodcodeWebView *view = panels[@(id)].view;
    NSWindow *window = view.window;
    if (!window) return;
    NSView *has = [window.firstResponder isKindOfClass:NSView.class] ? (NSView *)window.firstResponder : nil;
    bool now = [has isDescendantOf:view];
    if (now == on) return;
    if (!on) { take_back(window); return; }
    view.given = true;
    [window makeFirstResponder:view];
    view.given = false;
}

void bloodcode_web_close(uint32_t id) {
    BloodcodePanel *panel = panels[@(id)];
    if (!panel) return;
    bloodcode_web_focus(id, false);
    panel.coming = nil;
    [panel.tasks removeAllObjects];
    [panel.view stopLoading];
    [panel.view.configuration.userContentController removeAllScriptMessageHandlers];
    panel.view.navigationDelegate = nil;
    panel.view.UIDelegate = nil;
    [panel.view removeFromSuperview];
    [panels removeObjectForKey:@(id)];
}

int32_t bloodcode_web_fd(void) {
    ready();
    return ends[0];
}

uint32_t bloodcode_web_next(uint32_t *id, uint64_t *len) {
    ready();
    char seen[64];
    while (ends[0] >= 0 && read(ends[0], seen, sizeof seen) > 0) {}
    BloodcodeWebEvent *event = events.firstObject;
    if (!event) return BLOODCODE_WEB_NOTHING;
    *id = event.from;
    *len = event.text.length;
    return event.kind;
}

void bloodcode_web_take(uint8_t *into, size_t room) {
    ready();
    NSData *text = events.firstObject.text;
    if (!events.count) return;
    if (text.length && text.length <= room) [text getBytes:into length:text.length];
    [events removeObjectAtIndex:0];
}
