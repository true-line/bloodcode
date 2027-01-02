#!/usr/bin/env python3
"""Opens BloodCode's real window on a Mac, and clicks and types in it with the system's own events.

usage: mac_window.py BLOODCODE [PICTURE.png [SHELL_NAME]]

It needs a logged-in Mac that lets this program press keys. Leave the keyboard and mouse alone while it runs.
The picture is of the window, or of the whole screen when a check fails. SHELL_NAME is the program that
the terminal should be running."""
import base64, json, pathlib, shutil, subprocess, sys, tempfile, time

bloodcode = sys.argv[1]
picture = sys.argv[2] if len(sys.argv) > 2 else None
shell = sys.argv[3] if len(sys.argv) > 3 else "zsh"
# With a process id it lists that process's windows. With two numbers it clicks there. With two
# numbers and a path it drags that file there, from a small window of its own. With four numbers it
# drags what is at the first two to the other two. With a fifth it presses Escape before it lets go.
# With "less" it says whether macOS asks for less transparency.
HELPER = """
import AppKit
let given = CommandLine.arguments.dropFirst().compactMap { Double($0) }
if CommandLine.arguments.last == "less" {
    print(NSWorkspace.shared.accessibilityDisplayShouldReduceTransparency)
    exit(0)
}
if CommandLine.arguments.count == 3 {
    let at = CGPoint(x: given[0], y: given[1])
    for kind in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
        CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(100_000)
    }
    exit(0)
}
if CommandLine.arguments.count >= 5 {
    func post(_ kind: CGEventType, _ part: Double) {
        let at = CGPoint(x: given[0] + (given[2] - given[0]) * part, y: given[1] + (given[3] - given[1]) * part)
        CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(30_000)
    }
    post(.mouseMoved, 0)
    post(.leftMouseDown, 0)
    for i in 1...20 { post(.leftMouseDragged, Double(i) / 20) }
    if given.count > 4 {
        for down in [true, false] { CGEvent(keyboardEventSource: nil, virtualKey: 53, keyDown: down)?.post(tap: .cghidEventTap); usleep(200_000) }
    }
    post(.leftMouseUp, 1)
    exit(0)
}
if CommandLine.arguments.count == 4 {
    class Source: NSView, NSDraggingSource {
        func draggingSession(_ s: NSDraggingSession, sourceOperationMaskFor c: NSDraggingContext) -> NSDragOperation { .copy }
        func draggingSession(_ s: NSDraggingSession, endedAt p: NSPoint, operation: NSDragOperation) { print(operation == [] ? "refused" : "taken"); exit(0) }
        override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
        override func mouseDown(with event: NSEvent) {
            let item = NSDraggingItem(pasteboardWriter: NSURL(fileURLWithPath: CommandLine.arguments[3]))
            item.setDraggingFrame(bounds, contents: NSImage(named: NSImage.applicationIconName))
            beginDraggingSession(with: [item], event: event, source: self)
        }
    }
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    let top = NSScreen.screens[0].frame.height
    let window = NSWindow(contentRect: NSRect(x: 20, y: top - 140, width: 80, height: 80), styleMask: .borderless, backing: .buffered, defer: false)
    window.level = .floating
    window.contentView = Source()
    window.orderFrontRegardless()
    Thread.detachNewThread {
        let from = CGPoint(x: 60, y: 100), to = CGPoint(x: given[0], y: given[1])
        func post(_ kind: CGEventType, _ at: CGPoint) {
            CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap)
            usleep(50_000)
        }
        sleep(1)
        post(.mouseMoved, from)
        post(.leftMouseDown, from)
        for i in 1...20 { post(.leftMouseDragged, CGPoint(x: from.x + (to.x - from.x) * Double(i) / 20, y: from.y + (to.y - from.y) * Double(i) / 20)) }
        usleep(500_000)
        post(.leftMouseUp, to)
        sleep(10)
        print("no answer")
        exit(1)
    }
    app.run()
}
let all = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
for w in all where w["kCGWindowOwnerPID"] as? Int == Int(given[0]) && w["kCGWindowLayer"] as? Int ?? 99 < 10 {
    let b = w["kCGWindowBounds"] as? [String: Any] ?? [:]
    print(w["kCGWindowNumber"] ?? 0, b["X"] ?? 0, b["Y"] ?? 0, b["Width"] ?? 0, b["Height"] ?? 0)
}
"""

failed = []

def wait(what, look, seconds=30, go_on=False):
    end = time.time() + seconds
    while time.time() < end:
        if (got := look()):
            print("ok  ", what)
            return got
        time.sleep(0.3)
    print("FAIL", what)
    if picture:
        subprocess.run(["screencapture", "-x", picture])
        # A small copy in the log, for whoever can read only that.
        small = picture + ".jpg"
        subprocess.run(["sips", "-Z", "900", "-s", "format", "jpeg", "-s", "formatOptions", "35", picture, "--out", small], capture_output=True)
        print("     picture:", base64.b64encode(pathlib.Path(small).read_bytes()).decode())
    failed.append(what)
    if not go_on:
        sys.exit(1)
    return None

def who_asked():
    """Prints which programs looked up a name when the question came."""
    def log(what):
        ran = subprocess.run(["sudo", "-n", "log", "show", "--last", "12m", "--style", "compact", "--info", "--debug", "--predicate", what], capture_output=True, text=True)
        return ran.stdout.splitlines()
    seen = log('process == "mDNSResponder" AND (eventMessage CONTAINS "start" OR eventMessage CONTAINS[c] "local network")')
    first = next((k for k, line in enumerate(seen) if "Local network access" in line), None)
    if first is not None:
        # The time in the log tells the case of tests/window.py, which prints when each one ran.
        for line in seen[max(0, first - 8):first + 2]: print("     log:", line[:300])
        here = log('eventMessage CONTAINS "getaddrinfo" OR eventMessage CONTAINS "gethost" OR process IN {"git", "Python", "zsh", "bash", "bloodcode", "ssh", "node"}')
        for line in [x for x in here if x[:19] == seen[first][:19]][:30]: print("     near:", line[:200])

# macOS can ask over the window whether Python may find devices on the local network. The answer is no.
REFUSE = """
tell application "System Events"
    if not (exists process "UserNotificationCenter") then return ""
    tell process "UserNotificationCenter"
        repeat with w in windows
            repeat with b in buttons of w
                if name of b starts with "Don" then
                    click b
                    return "refused"
                end if
            end repeat
        end repeat
    end tell
end tell
return ""
"""

def refuse():
    try:
        if "refused" in subprocess.run(["osascript", "-e", REFUSE], capture_output=True, text=True, timeout=20).stdout:
            print("     a question of macOS was in the way, and was refused")
            time.sleep(1)
            who_asked()
    except subprocess.TimeoutExpired:
        print("     macOS did not say whether a question is in the way")

def point(command, **more):
    refuse()
    return subprocess.run(command, **more)

def press(*lines):
    refuse()
    script = "\n".join(['tell application "System Events"', *lines, "end tell"])
    subprocess.run(["osascript", "-e", script], check=True, timeout=60)

guarded = pathlib.Path.home() / "Library/Group Containers/example.bloodcode.test"
with tempfile.TemporaryDirectory() as place, tempfile.TemporaryDirectory() as other:
    folder, away = pathlib.Path(place).resolve(), pathlib.Path(other).resolve()
    file = folder / "hello.txt"
    file.write_text("world\n")
    (folder / "zebra.txt").write_text("stripes\n")
    source, helper = folder.parent / "bloodcode-helper.swift", folder.parent / "bloodcode-helper"
    source.write_text(HELPER)
    subprocess.run(["swiftc", str(source), "-o", str(helper)], check=True)
    app = subprocess.Popen([bloodcode, "hello.txt"], cwd=folder)
    try:
        listed = lambda: app.poll() is None and subprocess.run([str(helper), str(app.pid)], capture_output=True, text=True).stdout.split()
        number, x, y, width, height = wait("a window is on screen", listed)[:5]
        print("     its size is", width, "by", height)
        front = f"set frontmost of (first process whose unix id is {app.pid}) to true"
        press(front, "delay 2", 'keystroke "hello "', "delay 1", 'keystroke "s" using command down')
        wait("text typed before any click is saved", lambda: "hello " in file.read_text() and "world" in file.read_text())
        point([str(helper), str(float(x) + float(width) * 0.6), str(float(y) + float(height) * 0.3)], check=True)
        press("delay 1", 'keystroke "again"', "delay 1", 'keystroke "s" using command down')
        wait("text typed after a click is saved", lambda: "again" in file.read_text())
        # With Option the keyboard makes other letters, some from two keys: Option-8, and Option-E and then E.
        press(front, "key code 28 using option down", "delay 1", "key code 14 using option down", "delay 1", "key code 14", "delay 1", 'keystroke "s" using command down')
        wait("letters typed with Option are saved", lambda: "again\u2022\u00e9" in file.read_text(), go_on=True)
        # Control and the key above Tab puts the keyboard in the terminal.
        press(front, "key code 50 using control down", "delay 1", 'keystroke "echo $TERM_PROGRAM $(ps -o comm= -p $$) > said"', "key code 36")
        said = folder / "said"
        wait("the terminal runs a typed command", lambda: said.exists() and said.read_text().startswith("bloodcode "))
        print("     it said", said.read_text().strip())
        wait(f"the terminal's shell is {shell}", lambda: said.read_text().strip().endswith("/" + shell), 1)
        # Files from elsewhere, dropped on the text and on the terminal.
        def drag(across, down, path):
            ran = point([str(helper), str(float(x) + float(width) * across), str(float(y) + float(height) * down), str(path)], capture_output=True, text=True, timeout=60)
            print("     the drop was", ran.stdout.strip(), ran.stderr.strip())
        dropped = away / "it's dropped.txt"
        dropped.write_text("outside\n")
        drag(0.6, 0.3, dropped)
        press("delay 1", 'keystroke "new "', "delay 1", 'keystroke "s" using command down')
        wait("a file dropped on the text opens, and can be typed in and saved", lambda: dropped.read_text() == "new outside\n", go_on=True)
        press(front, "key code 50 using control down", "delay 1", 'keystroke "cp "')
        drag(0.6, 0.85, dropped)
        press("delay 1", 'keystroke "copied"', "key code 36")
        copied = folder / "copied"
        wait("a file dropped on the terminal types its path", lambda: copied.exists() and copied.read_text() == "new outside\n", go_on=True)
        # A settings folder behind a link, in a place that macOS guards.
        guarded.mkdir(parents=True, exist_ok=True)
        settings = guarded / "settings.json"
        settings.write_text("{}\n")
        (away / "linked").symlink_to(guarded)
        drag(0.6, 0.3, settings)
        marks = lambda: subprocess.run(["xattr", str(settings)], capture_output=True, text=True).stdout.split()
        before = marks()
        press("delay 1", 'keystroke " "', "delay 1", 'keystroke "s" using command down')
        wait("a dropped file in a guarded folder is saved", lambda: settings.read_text() == " {}\n", go_on=True)
        print("     its marks were", before, "and are", marks())
        # Code goes on the clipboard as text, and as a page with its colours beside it.
        press('keystroke "a" using command down', "delay 1", 'keystroke "c" using command down', "delay 1", "key code 124")
        board = lambda *what: subprocess.run(["osascript", "-e", *what], capture_output=True, text=True, timeout=60).stdout
        wait("copied code has its colours with it", lambda: "HTML" in board("clipboard info") and board("the clipboard as text").strip() == "{}", go_on=True)
        chosen = away / "chosen.txt"
        chosen.write_text("chosen\n")
        press(front, 'keystroke "o" using command down', "delay 2", 'keystroke "g" using {command down, shift down}', "delay 2", f'keystroke "{chosen}"', "delay 1", "key code 36", "delay 3")
        # The dialog is the largest other window, and Open is in its lower right corner.
        rows = (lambda all: [all[i:i + 5] for i in range(0, len(all), 5)])(listed() or [])
        others = sorted((float(r[3]) * float(r[4]), r) for r in rows if r[0] != number)
        print("     the windows were", rows)
        if others:
            at = [float(n) for n in others[-1][1][1:]]
            point([str(helper), str(at[0] + at[2] - 56), str(at[1] + at[3] - 30)], check=True)
        press("delay 2", 'keystroke "was "', "delay 1", 'keystroke "s" using command down')
        wait("a file chosen with Command-O opens", lambda: chosen.read_text() == "was chosen\n", go_on=True)
        # A new file gets its name in the Save dialog, which starts in the folder with the name chosen.
        press(front, 'keystroke "n" using command down', "delay 1", 'keystroke "fresh"', "delay 1", 'keystroke "s" using command down', "delay 3", 'keystroke "noted"', "delay 1", "key code 36")
        noted = folder / "noted"
        wait("a new file is saved with the name from the dialog", lambda: noted.exists() and noted.read_text() == "fresh", go_on=True)
        # In the list of files: another name, then the Trash, which asks first.
        named = folder / "horse.txt"
        press(front, 'keystroke "e" using {command down, shift down}', "delay 1", 'keystroke "z"', "delay 1", "key code 36", "delay 1", 'keystroke "horse"', "delay 1", "key code 36")
        wait("a file gets another name in the list", lambda: named.exists() and named.read_text() == "stripes\n" and not (folder / "zebra.txt").exists(), go_on=True)
        press(front, "key code 51 using command down", "delay 1", "key code 36")
        wait("a file goes to the Trash", lambda: not named.exists(), go_on=True)
        # A picture on the clipboard goes with a prompt, and is kept as a file.
        shown = away / "shown.png"
        subprocess.run(["screencapture", "-x", "-R0,0,40,40", str(shown)], check=True)
        subprocess.run(["osascript", "-e", f'set the clipboard to (read (POSIX file "{shown}") as «class PNGf»)'], check=True, timeout=60)
        kept = pathlib.Path.home() / ".config/bloodcode/pictures"
        had = set(kept.glob("pasted-*"))
        press(front, 'keystroke "i" using {control down, command down}', "delay 1", 'keystroke "v" using command down')
        wait("a picture pasted into the prompt is kept", lambda: [p for p in set(kept.glob("pasted-*")) - had if p.read_bytes()[:4] == b"\x89PNG"], go_on=True)
        # The line beside the list of files, and hiding parts. What the window writes down for the next start tells.
        layout = pathlib.Path.home() / ".config/bloodcode/layout"
        told = lambda: layout.read_text() if layout.exists() else ""
        def slide(start, end):
            point([str(helper), *(str(n) for n in (float(x) + start, float(y) + 300, float(x) + end, float(y) + 300))], check=True)
        # The strip of icons is 48 points wide.
        slide(268, 348)
        wait("the side bar gets wider with its line", lambda: told().startswith("( across 300 side"), go_on=True)
        slide(348, 64)
        wait("the side bar shuts when it is dragged too small", lambda: "hidden side" in told(), go_on=True)
        press(front, 'keystroke "b" using command down')
        wait("Command-B brings it back as wide as it was", lambda: "hidden side" not in told() and told().startswith("( across 300 side"), go_on=True)
        press(front, 'keystroke "j" using command down')
        wait("Command-J hides the terminal", lambda: "hidden terminal" in told(), go_on=True)
        press(front, 'keystroke "j" using command down')
        wait("Command-J shows it again", lambda: "terminal" in told() and "hidden terminal" not in told(), go_on=True)
        # The buttons at the right of the title bar, which are there when the parts are not.
        def button(from_right):
            point([str(helper), str(float(x) + float(width) - from_right), str(float(y) + 16)], check=True)
            time.sleep(1)
        button(46)
        wait("a button in the title bar hides the terminal", lambda: "hidden terminal" in told(), go_on=True)
        button(46)
        wait("the button shows it again", lambda: "hidden terminal" not in told(), go_on=True)
        # The path in the middle of the title bar, whose list has "Copy Path" first.
        subprocess.run(["pbcopy"], input=b"before", check=True)
        button(float(width) / 2 - 60)
        press("key code 36")
        wait("the path in the title bar can be clicked and copied", lambda: subprocess.run(["pbpaste"], capture_output=True, text=True).stdout == str(folder), go_on=True)
        # The strip of icons, by the empty part under them, to the right edge and back.
        def move_strip(start, end):
            point([str(helper), *(str(n) for n in (float(x) + start, float(y) + 400, float(x) + end, float(y) + 400))], check=True)
            time.sleep(1)
        wide = float(width)
        move_strip(22, wide - 5)
        wait("the strip of icons moves to the right edge", lambda: "strip window right" in told(), go_on=True)
        point([str(helper), str(float(x) + wide - 22), str(float(y) + 32 + 20)], check=True)
        wait("the icon of the open list hides the side bar", lambda: "hidden side" in told(), go_on=True)
        point([str(helper), str(float(x) + wide - 22), str(float(y) + 32 + 20)], check=True)
        wait("and shows it again", lambda: "hidden side" not in told(), go_on=True)
        move_strip(wide - 22, 5)
        wait("the strip goes back beside the side bar", lambda: "strip home home" in told(), go_on=True)
        # The box of the palette moves by its upper edge, and typing goes on in it. Near its usual place it jumps there.
        # Some of the name comes first, because a long list has no room further down.
        def move_box(start, end):
            press(front, 'keystroke "p" using {command down, shift down}', "delay 1", 'keystroke "show or hide side "', "delay 1")
            point([str(helper), *(str(n) for n in (float(x) + wide / 2 - 100, float(y) + start, float(x) + wide / 2 - 100, float(y) + end))], check=True)
            press("delay 1", 'keystroke "bar"', "delay 1", "key code 36")
            time.sleep(1)
        move_box(67, 267)
        wait("the palette is dragged by its edge, and its place is kept", lambda: "\nlist " in told(), go_on=True)
        wait("and what is typed next goes into it", lambda: "hidden side" in told(), go_on=True)
        move_box(267, 70)
        wait("and it goes back to its usual place", lambda: "\nlist " not in told() and "hidden side" not in told(), go_on=True)
        # The first tab by its name out of the window at the top, which opens one of its own, and then back.
        def windows():
            lines = subprocess.run([str(helper), str(app.pid)], capture_output=True, text=True).stdout.splitlines()
            return {one[0]: [float(n) for n in one[1:]] for one in (line.split() for line in lines) if float(one[3]) > 300}
        def pull(*points):
            point([str(helper), *(str(n) for n in points)], check=True)
            time.sleep(2)
        left, top = float(x), float(y)
        pull(left + 378, top + 48, left + 700, 3)
        more = wait("a tab dragged out of the window gets one of its own", lambda: [at for n, at in windows().items() if n != number], go_on=True)
        if more:
            press('keystroke "apart "', "delay 1", 'keystroke "s" using command down')
            # The row of tabs may have moved on, so the first one can be any of these.
            opened = [file, dropped, settings, chosen, noted]
            having = lambda word: [one for one in opened if one.exists() and word in one.read_text()]
            moved = wait("typing goes on in the new window", lambda: having("apart"), go_on=True)
            print("     the tab was", moved)
            other = away / "beside.txt"
            other.write_text("beside\n")
            point([str(helper), str(more[0][0] + 400), str(more[0][1] + 300), str(other)], check=True, timeout=60)
            press("delay 1", 'keystroke "also "', "delay 1", 'keystroke "s" using command down')
            wait("a file dropped on the new window opens there", lambda: other.read_text() == "also beside\n", go_on=True)
            # The new window goes aside, as it can cover the whole text of the main one on a small screen.
            press(f"set position of window 1 of (first process whose unix id is {app.pid}) to {{{int(left) + 700}, {int(top) + 60}}}", "delay 1")
            now = [at for n, at in windows().items() if n != number] or more
            print("     the windows are", windows())
            pull(now[0][0] + 30, now[0][1] + 48, left + 450, top + 300)
            press('keystroke "home "', "delay 1", 'keystroke "s" using command down')
            wait("a tab goes back when it is dragged there, and typing with it", lambda: moved and having("home") == moved and len(windows()) == 2, go_on=True)
            # The main window came to the front and covers the whole screen, so it gets narrower for a while. A click in the
            # other window, and then Shift-Command-W, closes only that one.
            def resize(wide):
                press(f"set size of window 1 of (first process whose unix id is {app.pid}) to {{{wide}, {int(float(height))}}}", "delay 1")
            resize(660)
            print("     the windows are", windows())
            pull(now[0][0] + 150, now[0][1] + 300, now[0][0] + 151, now[0][1] + 300)
            press('keystroke "w" using {command down, shift down}')
            wait("a window with only editors closes by itself", lambda: list(windows()) == [number] and app.poll() is None, go_on=True)
            resize(int(float(width)))
        # The menu bar. Its rows do what they say, and keys still go to the window first.
        bar = f"menu bar 1 of (first process whose unix id is {app.pid})"
        def ask(line):
            ran = subprocess.run(["osascript", "-e", f'tell application "System Events" to {line}'], capture_output=True, text=True, timeout=60)
            return ran.stdout.strip() or ran.stderr.strip()
        names = ask(f"get name of every menu of {bar}")
        print("     the menus are", names)
        wait("the menu bar has VS Code's menus in order", lambda: names.endswith("File, Edit, Selection, View, Go, Run, Terminal, Window, Help"), 1, go_on=True)
        print("     File has", ask(f'get name of every menu item of menu "File" of {bar}'))
        print("     Edit has", ask(f'get name of every menu item of menu "Edit" of {bar}'))
        side = f'menu item "Primary Side Bar" of menu 1 of menu item "Appearance" of menu "View" of {bar}'
        ticked = lambda: ask(f'get value of attribute "AXMenuItemMarkChar" of {side}')
        wait("a part on screen has a tick", lambda: ticked() == "\u2713", 5, go_on=True)
        ask(f"click {side}")
        wait("a row of the menu bar hides the side bar", lambda: "hidden side" in told(), go_on=True)
        wait("and has no tick then", lambda: ticked() != "\u2713", 5, go_on=True)
        press(front, 'keystroke "b" using command down')
        wait("its shortcut brings the side bar back once", lambda: "hidden side" not in told(), go_on=True)
        time.sleep(1)
        wait("and only once", lambda: "hidden side" not in told(), 1, go_on=True)
        # As many are on as there are groups, and one more, which makes the next.
        groups = lambda: [ask(f'get enabled of menu item "Group {n}" of menu 1 of menu item "Switch Group" of menu "Go" of {bar}') for n in (1, 2, 3)]
        grid = lambda name: ask(f'click menu item "{name}" of menu 1 of menu item "Editor Layout" of menu "View" of {bar}')
        grid("Single")
        wait("a layout of the menu puts the groups together, and a row that can't do anything is grey", lambda: groups() == ["true", "true", "false"], 5, go_on=True)
        grid("Two Columns")
        wait("and another makes a second group", lambda: groups() == ["true", "true", "true"], 5, go_on=True)
        grid("Single")
        wait("and back to one", lambda: groups() == ["true", "true", "false"], 5, go_on=True)
        print("     the first three groups are on:", groups(), "and the layout is", told())
        wait("full screen is in Appearance", lambda: "Full Screen" in ask(f'get name of menu item 1 of menu 1 of menu item "Appearance" of menu "View" of {bar}'), 5, go_on=True)
        # Zen Mode fills the screen, and ends when the window stops doing so by other means. The system takes a moment for both.
        whole = lambda: ask(f'get value of attribute "AXFullScreen" of window 1 of (first process whose unix id is {app.pid})')
        # Another size than at the start, which is the one that the system goes back to on a small screen.
        def put_at(*spot):
            for name, pair in (("position", spot[:2]), ("size", spot[2:])): ask(f'set {name} of window 1 of (first process whose unix id is {app.pid}) to {{{pair[0]}, {pair[1]}}}')
        fits = ["12", "40", "1000", "640"]
        put_at(*fits)
        wait("the window takes a size that fits", lambda: (listed() or [])[1:5] == fits, 5, go_on=True)
        seen, since = [], time.time()
        def zen():
            now = [whole(), "zen" in told().split(), *(listed() or [])[1:5]]
            if not seen or seen[-1][1:] != now: seen.append([round(time.time() - since, 1), *now])
            return now[:2] == ["true", True]
        # A shortcut of two keys is part of the row's name.
        clicked = ask(f'click (first menu item of menu 1 of menu item "Appearance" of menu "View" of {bar} whose name starts with "Zen Mode")')
        wait("Zen Mode fills the screen", zen, go_on=True)
        print("     the row said", clicked, "and then it went", seen)
        time.sleep(3)
        print("     the layout is", told())
        ask(f'set value of attribute "AXFullScreen" of window 1 of (first process whose unix id is {app.pid}) to false')
        since, path = time.time(), []
        while time.time() < since + 4:
            now = (listed() or [])[:5]
            if not path or path[-1][1:] != now: path.append([round(time.time() - since, 1), *now])
            time.sleep(0.1)
        print("     on the way back the window was at", path)
        wait("leaving the full screen ends Zen Mode", lambda: whole() == "false" and "zen" not in told().split(), go_on=True)
        wait("and the panels are back", lambda: "hidden side" not in told() and fits == (listed() or [])[1:5], go_on=True)
        print("     the window is at", (listed() or [])[1:5])
        put_at(x, y, width, height)
        press(front, "delay 1")
        if picture:
            # A click on the bar itself, because the shortcuts only show while a person has it open.
            spot = ask(f'get position of menu bar item "Selection" of {bar}').split(", ")
            if len(spot) == 2:
                point([str(helper), str(int(spot[0]) + 10), str(int(spot[1]) + 10)], check=True)
                time.sleep(1)
                subprocess.run(["screencapture", "-x", picture.replace(".png", "-menu.png")])
                press("key code 53", "delay 1")
        # A click on a name in the bar below shows what it says. What is typed into the output goes nowhere.
        def name(across, file):
            point([str(helper), str(float(x) + across), str(float(y) + float(height) - 270)], check=True)
            press("delay 1", f'keystroke "touch {file}"', "key code 36", "delay 1")
        name(443, "unheard")
        name(500, "clicked")
        wait("a click on a name in the bar below shows that, and the terminal comes back", lambda: (folder / "clicked").exists() and not (folder / "unheard").exists(), go_on=True)
        # The terminal by its name in the bar out of the window at the top, which gives it a window of its own, and then back to the bottom.
        afloat = lambda: [at for n, at in windows().items() if n != number]
        def drag_out():
            pull(float(x) + 500, float(y) + float(height) - 270, float(x) + 600, 3)
        drag_out()
        own = wait("the terminal dragged out of the window gets one of its own", afloat, go_on=True)
        if own:
            press('keystroke "touch floated"', "key code 36")
            wait("typing goes to the terminal there", (folder / "floated").exists, go_on=True)
            print("     the windows are", windows())
            own = afloat() or own
            pull(own[0][0] + 200, own[0][1] + 44, float(x) + 500, float(y) + float(height) - 28)
            wait("it goes back where it is dropped", lambda: not afloat() and "\nfloat" not in told() and "hidden terminal" not in told(), go_on=True)
            drag_out()
            wait("and out again", lambda: afloat() and "\nfloat terminal" in told(), go_on=True)
            press('keystroke "w" using {command down, shift down}')
            wait("closing its window puts it back", lambda: not afloat() and "\nfloat" not in told() and "hidden terminal" not in told() and app.poll() is None, go_on=True)
        # The last shell that ends takes the panel along, and the panel comes back with a new one.
        press("key code 50 using control down", "delay 1")
        if "hidden terminal" in told():
            press("key code 50 using control down", "delay 1")
        for _ in range(6):
            if "hidden terminal" in told():
                break
            press('keystroke "exit"', "key code 36", "delay 2")
        wait("the panel goes with the last terminal", lambda: "hidden terminal" in told(), go_on=True)
        press("key code 50 using control down", "delay 3", 'keystroke "touch anew"', "key code 36")
        wait("and comes back with a new one that has the keyboard", (folder / "anew").exists, go_on=True)
        # The terminal by its bar to the left edge of the window, first with Escape before the end.
        def carry(*more):
            bar = float(y) + float(height) - 270
            point([str(helper), *(str(n) for n in (float(x) + 500, bar, float(x) + 5, float(y) + 300, *more))], check=True)
            time.sleep(2)
        before = told()
        carry(1)
        wait("Escape ends the drag of a panel", lambda: told() == before, go_on=True)
        carry()
        wait("a panel moves to the edge it is dragged to", lambda: told().startswith("( across") and told().split()[3] == "terminal", go_on=True)
        time.sleep(1)
        if picture:
            subprocess.run(["screencapture", "-x", "-o", "-l", number, picture], check=True)
        mine = f"window 1 of (first process whose unix id is {app.pid})"
        press(f"set size of {mine} to {{800, 500}}", f"set position of {mine} to {{90, 70}}", "delay 1")
        put = (listed() or [])[1:5]
        press(front, 'keystroke "q" using command down')
        wait("Command-Q closes it", lambda: app.poll() is not None)
        if app.returncode:
            sys.exit(f"it ended with status {app.returncode}")
        # It opens again where it was.
        app = subprocess.Popen([bloodcode, "hello.txt"], cwd=folder)
        wait("after a restart the window is where it was", lambda: (listed() or [])[1:5] == put, go_on=True)
        print("     it was at", put, "and is at", (listed() or [])[1:5])
        # A file from the command line goes to this window, which comes to the front with it.
        press('set frontmost of process "Finder" to true', "delay 2")
        (folder / "later.txt").write_text("world\n")
        def give():
            try: return subprocess.run([bloodcode, "later.txt"], cwd=folder, timeout=20).returncode == 0
            except subprocess.TimeoutExpired: return False
        gave = give()
        wait("a second bloodcode gives its file to the window that is open", lambda: gave, 1, go_on=True)
        ahead = ["osascript", "-e", 'tell application "System Events" to get unix id of first process whose frontmost is true']
        wait("and that window comes to the front", lambda: subprocess.run(ahead, capture_output=True, text=True).stdout.strip() == str(app.pid), 10, go_on=True)
        press(f"set frontmost of (first process whose unix id is {app.pid}) to true", "delay 1", 'keystroke "brave "', "delay 1", 'keystroke "s" using command down')
        wait("and has the file open, with the keyboard in it", lambda: (folder / "later.txt").read_text() == "brave world\n", go_on=True)
        # A page behind the window shows through the terminal's ground, and only there.
        page = folder / "page.txt"
        page.write_text("\n".join(f"Step {n}: this page is behind the terminal, and can be read through it." for n in range(1, 40)))
        subprocess.run(["open", "-a", "TextEdit", str(page)], check=True)
        time.sleep(4)
        left, top, wide, high = (int(float(n)) for n in put)
        press(f'set position of window 1 of process "TextEdit" to {{{left - 30}, {top - 20}}}', f'set size of window 1 of process "TextEdit" to {{{wide + 60}, {high + 60}}}', "delay 1")
        def to_terminal():
            press(f"set frontmost of (first process whose unix id is {app.pid}) to true", "delay 1", "key code 50 using control down", "delay 1")
        to_terminal()
        own = pathlib.Path.home() / ".config/bloodcode/settings.json"
        before = own.read_text() if own.exists() else None
        def light(name, solid, blurs):
            own.write_text(json.dumps({"bloodcode.terminal.opacity": solid, "bloodcode.terminal.blur": blurs}))
            # It reads its settings again when it comes back to the front.
            press('set frontmost of process "TextEdit" to true', "delay 1")
            press(f"set frontmost of (first process whose unix id is {app.pid}) to true")
            time.sleep(2)
            shot = away / "see.bmp"
            subprocess.run(["screencapture", "-x", "-t", "bmp", f"-R{left},{top},{wide},{high}", str(shot)], check=True)
            if picture:
                subprocess.run(["screencapture", "-x", f"-R{left - 30},{top - 20},{wide + 60},{high + 60}", picture.replace(".png", f"-{name}.png")])
            data = shot.read_bytes()[int.from_bytes(shot.read_bytes()[10:14], "little"):]
            return sum(data[::97]) / len(data[::97])
        # The Macs of GitHub ask for less transparency, and that counts more than our setting.
        less = ["com.apple.universalaccess", "reduceTransparency"]
        asks = lambda: "true" in subprocess.run([str(helper), "less"], capture_output=True, text=True).stdout
        asked = asks()
        print("     macOS asks for less transparency:", asked)
        if asked:
            usual, kept = light("usual", 100, False), light("kept", 50, False)
            wait("the terminal stays solid while macOS asks for less transparency", lambda: abs(usual - kept) < 2, 1, go_on=True)
            subprocess.run(["defaults", "write", *less, "-bool", "false"])
            wait("macOS no longer asks for it", lambda: not asks(), 5, go_on=True)
            press('keystroke "q" using command down')
            wait("it closes once more", lambda: app.poll() is not None)
            app = subprocess.Popen([bloodcode, "hello.txt"], cwd=folder)
            wait("and opens again", lambda: (listed() or [])[1:5] == put, go_on=True)
            to_terminal()
        solid, clear, soft = light("solid", 100, False), light("clear", 70, False), light("blur", 70, True)
        print("     how light the window is when it is solid, see-through and blurred:", round(solid), round(clear), round(soft))
        wait("a page behind the window shows through the terminal", lambda: clear > solid + 3, 1, go_on=True)
        wait("and blurred", lambda: soft > solid + 3, 1, go_on=True)
        wait("and not when it is solid again", lambda: abs(light("again", 100, False) - solid) < 2, 1, go_on=True)
        press('keystroke "p" using {command down, shift down}', "delay 1", 'keystroke "make terminal more see"', "delay 1", "key code 36")
        wait("a command makes it see-through by a step", lambda: '"bloodcode.terminal.opacity": 90' in own.read_text(), 10, go_on=True)
        if before is None:
            own.unlink()
        else:
            own.write_text(before)
        if asked:
            subprocess.run(["defaults", "write", *less, "-bool", "true"])
        subprocess.run(["pkill", "-x", "TextEdit"])
        sys.exit(len(failed) > 0)
    finally:
        app.kill()
        source.unlink()
        helper.unlink()
        shutil.rmtree(guarded, ignore_errors=True)
