"""Opens an extension's HTML page in BloodCode's real window on a Mac, types in it, and closes it with a key.

    python3 tests/mac_pages.py BLOODCODE HOST.mjs EXTPROBE PICTURE.png

It needs a logged-in Mac that lets this program press keys. Leave the keyboard and mouse alone while it runs.
"""
import base64, os, pathlib, shutil, subprocess, sys, tempfile, time

bloodcode, host, extprobe, picture = map(os.path.abspath, sys.argv[1:5])
extension = pathlib.Path(__file__).resolve().parent / "extension"
# With a process id it prints where that process's window is. With two numbers it clicks there.
HELPER = """
import AppKit
let given = CommandLine.arguments.dropFirst().compactMap { Double($0) }
if given.count == 2 {
    for kind in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
        CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: CGPoint(x: given[0], y: given[1]), mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(100_000)
    }
    exit(0)
}
let all = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
for w in all where w["kCGWindowOwnerPID"] as? Int == Int(given[0]) && w["kCGWindowLayer"] as? Int ?? 99 < 10 {
    let b = w["kCGWindowBounds"] as? [String: Any] ?? [:]
    print(b["X"] ?? 0, b["Y"] ?? 0, b["Width"] ?? 0, b["Height"] ?? 0)
}
"""


def show(to):
    subprocess.run(["screencapture", "-x", to])
    subprocess.run(["sips", "-Z", "900", "-s", "format", "jpeg", "-s", "formatOptions", "35", to, "--out", to + ".jpg"], capture_output=True)
    print("     picture:", base64.b64encode(pathlib.Path(to + ".jpg").read_bytes()).decode())


def wait(what, look, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if got := look():
            print("ok  ", what, flush=True)
            return got
        time.sleep(0.3)
    print("FAIL", what, flush=True)
    show(picture)
    print("     the page said", heard())
    sys.exit(1)


def press(*lines):
    subprocess.run(["osascript", "-e", "\n".join(['tell application "System Events"', *lines, "end tell"])], check=True, timeout=60)


with tempfile.TemporaryDirectory() as top:
    top = pathlib.Path(top).resolve()
    root, home, said = top / "root", top / "home", top / "said"
    config = home / ".config/bloodcode"
    root.mkdir()
    config.mkdir(parents=True)
    # The person said yes to this folder before.
    (config / "trusted").write_text(f"{root}\n")
    file = root / "a.plain"
    file.write_text("teh cat\n")
    shutil.make_archive(str(top / "check"), "zip", extension.parent, "extension")
    subprocess.run([extprobe, config / "extensions", "install", top / "check.zip", "darwin-arm64"], check=True)
    (top / "helper.swift").write_text(HELPER)
    subprocess.run(["swiftc", top / "helper.swift", "-o", top / "helper"], check=True)
    heard = lambda: said.read_text() if said.exists() else ""
    app = subprocess.Popen([bloodcode, "--host", host, "a.plain"], cwd=root, env={**os.environ, "HOME": str(home), "CHECK_SAID": str(said)})
    try:
        at = lambda: subprocess.run([top / "helper", str(app.pid)], capture_output=True, text=True).stdout.split()
        x, y, width, height = map(float, wait("a window is on screen", at)[:4])
        front = f"set frontmost of (first process whose unix id is {app.pid}) to true"
        press(front, "delay 3", 'keystroke "p" using {command down, shift down}', "delay 1", 'keystroke "Open the test page"', "delay 1", "key code 36")
        wait("a page opens and talks with its extension", lambda: "twice 42" in heard())
        press("delay 1", 'keystroke "x"', "delay 1", 'keystroke "s" using command down')
        wait("the file beside it keeps the keyboard", lambda: "x" in file.read_text())
        # The page has the right half of the editors, and its field most of that.
        subprocess.run([top / "helper", str(x + width * 0.8), str(y + height * 0.3)], check=True)
        press("delay 1", 'keystroke "abc"')
        wait("what is typed in the page stays there", lambda: "typed abc" in heard() and "abc" not in file.read_text())
        subprocess.run([top / "helper", str(x + width * 0.8), str(y + height * 0.55)], check=True)
        wait("a link that the person clicks runs its command", lambda: "pressed by person" in heard())
        wait("a link that a script or a frame clicks does not", lambda: heard().count("pressed by") == 1, 1)
        show(picture)
        press(front, 'keystroke "p" using {command down, shift down}', "delay 1", 'keystroke "zzz"', "delay 1", "key code 53", "delay 1")
        wait("a list over the page gets the keyboard", lambda: "zzz" not in heard(), 1)
        subprocess.run([top / "helper", str(x + width * 0.8), str(y + height * 0.3)], check=True)
        press("delay 1", 'keystroke "p" using {command down, shift down}', "delay 1", 'keystroke "Move Editor into New Window"', "delay 1", "key code 36")
        wait("the page's tab goes to a window of its own", lambda: len(at()) == 8)
        press("delay 2")
        # The window in front comes first.
        x, y, width, height = map(float, at()[:4])
        subprocess.run([top / "helper", str(x + width * 0.5), str(y + height * 0.3)], check=True)
        press("delay 1", 'keystroke "d"')
        # The Mac may make the first letter large, and the click decides where the new one goes.
        wait("the page went along with what was typed in it", lambda: any(sorted(one[6:].lower()) == list("abcd") for one in heard().splitlines() if one.startswith("typed ")))
        show(picture)
        press("delay 1", 'keystroke "w" using command down')
        wait("Command-W in the page closes it", lambda: "closed" in heard())
        press("delay 1", 'keystroke "y"', "delay 1", 'keystroke "s" using command down')
        wait("the file has the keyboard again", lambda: "y" in file.read_text())
        wait("the page's window is gone", lambda: len(at()) == 4)
        press(front, 'keystroke "q" using command down')
        wait("Command-Q closes the window", lambda: app.poll() is not None)
        sys.exit(app.returncode)
    finally:
        app.kill()
