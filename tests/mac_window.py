#!/usr/bin/env python3
"""Opens BloodCode's real window on a Mac and types into it with the system's keyboard events.

usage: mac_window.py BLOODCODE [PICTURE.png]

It needs a logged-in Mac that lets this program press keys. Don't touch the keyboard while it runs."""
import pathlib, subprocess, sys, tempfile, time

bloodcode = sys.argv[1]
picture = sys.argv[2] if len(sys.argv) > 2 else None
WINDOWS = """
import CoreGraphics
let all = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
for w in all where w["kCGWindowOwnerPID"] as? Int == Int(CommandLine.arguments[1]) && w["kCGWindowLayer"] as? Int == 0 {
    let b = w["kCGWindowBounds"] as? [String: Any] ?? [:]
    print(w["kCGWindowNumber"] ?? 0, b["Width"] ?? 0, b["Height"] ?? 0)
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
    sys.exit(1)

def press(*lines):
    script = "\n".join(['tell application "System Events"', *lines, "end tell"])
    subprocess.run(["osascript", "-e", script], check=True, timeout=60)

with tempfile.TemporaryDirectory() as place:
    folder = pathlib.Path(place).resolve()
    file = folder / "hello.txt"
    file.write_text("world\n")
    lister = folder.parent / "bloodcode-windows.swift"
    lister.write_text(WINDOWS)
    app = subprocess.Popen([bloodcode, "hello.txt"], cwd=folder)
    try:
        listed = lambda: app.poll() is None and subprocess.run(["swift", str(lister), str(app.pid)], capture_output=True, text=True).stdout.split()
        number, width, height = wait("a window is on screen", listed, 90)[:3]
        print("     its size is", width, "by", height)
        front = f"set frontmost of (first process whose unix id is {app.pid}) to true"
        press(front, "delay 2", 'keystroke "hello "', "delay 1", 'keystroke "s" using command down')
        wait("typed text is saved", lambda: file.read_text() == "hello world\n")
        # Control and the key above Tab puts the keyboard in the terminal.
        press(front, "key code 50 using control down", "delay 1", 'keystroke "echo $TERM_PROGRAM $ZSH_NAME > said"', "key code 36")
        said = folder / "said"
        wait("the terminal runs a typed command", lambda: said.exists() and said.read_text().startswith("bloodcode "))
        print("     it said", said.read_text().strip())
        time.sleep(1)
        if picture:
            subprocess.run(["screencapture", "-x", "-o", "-l", number, picture], check=True)
        press(front, 'keystroke "q" using command down')
        wait("Command-Q closes it", lambda: app.poll() is not None)
        if app.returncode:
            sys.exit(f"it ended with status {app.returncode}")
    finally:
        app.kill()
        lister.unlink()
