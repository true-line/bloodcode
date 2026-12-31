#!/usr/bin/env python3
"""Opens BloodCode's real window on a Mac, and clicks and types in it with the system's own events.

usage: mac_window.py BLOODCODE [PICTURE.png [SHELL_NAME]]

It needs a logged-in Mac that lets this program press keys. Leave the keyboard and mouse alone while it runs.
The picture is of the window, or of the whole screen when a check fails. SHELL_NAME is the program that
the terminal should be running."""
import pathlib, subprocess, sys, tempfile, time

bloodcode = sys.argv[1]
picture = sys.argv[2] if len(sys.argv) > 2 else None
shell = sys.argv[3] if len(sys.argv) > 3 else "zsh"
# With a process id it lists that process's windows. With two numbers it clicks there.
HELPER = """
import CoreGraphics
import Foundation
let given = CommandLine.arguments.dropFirst().compactMap { Double($0) }
if given.count == 2 {
    let at = CGPoint(x: given[0], y: given[1])
    for kind in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
        CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(100_000)
    }
    exit(0)
}
let all = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
for w in all where w["kCGWindowOwnerPID"] as? Int == Int(given[0]) && w["kCGWindowLayer"] as? Int == 0 {
    let b = w["kCGWindowBounds"] as? [String: Any] ?? [:]
    print(w["kCGWindowNumber"] ?? 0, b["X"] ?? 0, b["Y"] ?? 0, b["Width"] ?? 0, b["Height"] ?? 0)
}
"""

def wait(what, look, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if (got := look()):
            print("ok  ", what)
            return got
        time.sleep(0.3)
    print("FAIL", what)
    if picture:
        subprocess.run(["screencapture", "-x", picture])
    sys.exit(1)

def press(*lines):
    script = "\n".join(['tell application "System Events"', *lines, "end tell"])
    subprocess.run(["osascript", "-e", script], check=True, timeout=60)

with tempfile.TemporaryDirectory() as place:
    folder = pathlib.Path(place).resolve()
    file = folder / "hello.txt"
    file.write_text("world\n")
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
        subprocess.run([str(helper), str(float(x) + float(width) * 0.6), str(float(y) + float(height) * 0.3)], check=True)
        press("delay 1", 'keystroke "again"', "delay 1", 'keystroke "s" using command down')
        wait("text typed after a click is saved", lambda: "again" in file.read_text())
        # Control and the key above Tab puts the keyboard in the terminal.
        press(front, "key code 50 using control down", "delay 1", 'keystroke "echo $TERM_PROGRAM $(ps -o comm= -p $$) > said"', "key code 36")
        said = folder / "said"
        wait("the terminal runs a typed command", lambda: said.exists() and said.read_text().startswith("bloodcode "))
        print("     it said", said.read_text().strip())
        wait(f"the terminal's shell is {shell}", lambda: said.read_text().strip().endswith("/" + shell), 1)
        time.sleep(1)
        if picture:
            subprocess.run(["screencapture", "-x", "-o", "-l", number, picture], check=True)
        press(front, 'keystroke "q" using command down')
        wait("Command-Q closes it", lambda: app.poll() is not None)
        if app.returncode:
            sys.exit(f"it ended with status {app.returncode}")
    finally:
        app.kill()
        source.unlink()
        helper.unlink()
