#!/usr/bin/env python3
"""Turns on what a person can set for all apps of a Mac, and looks whether BloodCode's real window goes by it.

usage: mac_senses.py BLOODCODE [PICTURE.png]

It changes the settings of the Mac it runs on, VoiceOver among them, so it only runs where CI is set. Each step says what macOS
itself answers, because a setting that does not arrive there can't arrive in the window."""
import base64, json, os, pathlib, subprocess, sys, tempfile, time

if not os.environ.get("CI"):
    sys.exit("this changes the settings of the whole Mac, so it only runs on a machine that is thrown away")
bloodcode = sys.argv[1]
picture = sys.argv[2] if len(sys.argv) > 2 else None

# With "says" it prints what macOS answers a new program. With a process id it prints the window's place, and with "texts" after
# that how many lines each text of the window has for a screen reader. With "said" it reads what VoiceOver's panel shows in pictures
# of the screen. Asking VoiceOver itself makes macOS ask for a right in a window that takes the keyboard.
HELPER = """
import AppKit
import Vision
let words = CommandLine.arguments.dropFirst()
let all = NSWorkspace.shared
if words.first == "says" {
    print(all.isVoiceOverEnabled ? "reader" : "", all.accessibilityDisplayShouldReduceMotion ? "calm" : "",
        all.accessibilityDisplayShouldIncreaseContrast ? "contrast" : "", all.accessibilityDisplayShouldDifferentiateWithoutColor ? "shapes" : "",
        UserDefaults.standard.string(forKey: "AppleInterfaceStyle") == "Dark" ? "dark" : "light")
    exit(0)
}
if words.first == "said" {
    let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
    let places = windows.filter { $0["kCGWindowOwnerName"] as? String == "VoiceOver" }.map { $0["kCGWindowBounds"] as! [String: Int] }
    // The frame around what has the keyboard is a window of VoiceOver too. The panel is the one at the bottom, as wide as 600 points.
    guard let b = places.first(where: { (550...650).contains($0["Width"]!) && (60...300).contains($0["Height"]!) && $0["Y"]! > 400 }) else { print("no panel:", places); exit(0) }
    for file in words.dropFirst() {
        guard let image = NSImage(contentsOfFile: file)?.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
        let s = image.width / Int(NSScreen.main!.frame.width)
        let asked = VNRecognizeTextRequest()
        try! VNImageRequestHandler(cgImage: image.cropping(to: CGRect(x: (b["X"]! + 35) * s, y: b["Y"]! * s, width: (b["Width"]! - 35) * s, height: b["Height"]! * s))!).perform([asked])
        print((asked.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " "))
    }
    exit(0)
}
let pid = Int32(words.first!)!
if words.last == "texts" {
    func of(_ e: AXUIElement, _ name: String) -> AnyObject? { var v: AnyObject?; return AXUIElementCopyAttributeValue(e, name as CFString, &v) == .success ? v : nil }
    func walk(_ e: AXUIElement, _ deep: Int) {
        if of(e, "AXRole") as? String == "AXTextArea", let text = of(e, "AXValue") as? String { print(text.split(separator: "\\n").count) }
        if deep < 40 { for c in of(e, "AXChildren") as? [AXUIElement] ?? [] { walk(c, deep + 1) } }
    }
    if !AXIsProcessTrusted() { print("untrusted") }
    walk(AXUIElementCreateApplication(pid), 0)
    exit(0)
}
for w in CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? [] where w["kCGWindowOwnerPID"] as? Int32 == pid && w["kCGWindowLayer"] as? Int == 0 {
    let b = w["kCGWindowBounds"] as! [String: Int]
    print(b["X"]!, b["Y"]!, b["Width"]!, b["Height"]!)
}
"""

failed = []

def show():
    if picture:
        subprocess.run(["screencapture", "-x", picture])
        small = picture + ".jpg"
        subprocess.run(["sips", "-Z", "900", "-s", "format", "jpeg", "-s", "formatOptions", "35", picture, "--out", small], capture_output=True)
        print("     picture:", base64.b64encode(pathlib.Path(small).read_bytes()).decode())

def check(what, look, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if (got := look()):
            print("ok  ", what, flush=True)
            return got
        time.sleep(0.3)
    print("FAIL", what, flush=True)
    show()
    failed.append(what)

def ask(*lines):
    ran = subprocess.run(["osascript", "-e", "\n".join(lines)], capture_output=True, text=True, timeout=60)
    return ran.stdout.strip() or ran.stderr.strip()

def press(*lines): return ask('tell application "System Events"', *lines, "end tell")

def for_all(name, on): subprocess.run(["defaults", "write", "com.apple.universalaccess", name, "-bool", "true" if on else "false"], check=True)

def dark(on): print("     dark:", press(f"tell appearance preferences to set dark mode to {'true' if on else 'false'}"))

# What BloodCode keeps is its own here. The layout and the commands of an earlier test would put other things where this one looks.
with tempfile.TemporaryDirectory() as place, tempfile.TemporaryDirectory() as keep:
    settings = pathlib.Path(keep).resolve() / "settings.json"
    folder = pathlib.Path(place).resolve()
    (folder / "long.txt").write_text("".join(f"line {n}\n" for n in range(1, 401)))
    source, helper = folder / "helper.swift", folder / "helper"
    source.write_text(HELPER)
    subprocess.run(["swiftc", str(source), "-o", str(helper)], check=True)
    def run(*more): return subprocess.run([str(helper), *map(str, more)], capture_output=True, text=True).stdout
    def says(): return run("says").split()
    app = None

    def start(**own):
        global app
        settings.write_text(json.dumps(own))
        app = subprocess.Popen([bloodcode, "--keep", str(settings.parent), "long.txt"], cwd=folder)
        check("a window is on screen", lambda: run(app.pid))
        press(f"set frontmost of (first process whose unix id is {app.pid}) to true", "delay 3")

    def stop():
        press(f"set frontmost of (first process whose unix id is {app.pid}) to true", 'keystroke "q" using command down')
        try:
            app.wait(15)
        except subprocess.TimeoutExpired:
            app.kill()
            app.wait()

    def colours():
        """The dots at the right of the text, where nothing is written."""
        x, y, wide, high = map(int, run(app.pid).splitlines()[0].split())
        shot = folder / "shot.bmp"
        subprocess.run(["screencapture", "-x", "-t", "bmp", f"-R{x + wide // 2},{y + 120},{wide // 5},60", str(shot)], check=True)
        data = shot.read_bytes()
        dots, each = data[int.from_bytes(data[10:14], "little"):], data[28] // 8
        # With four bytes for a dot the last one is not a colour.
        return bytes(b for n, b in enumerate(dots) if n % each < 3)

    def light():
        data = colours()
        return round(sum(data[::101]) / len(data[::101]))

    def lines(): return max([int(n) for n in run(app.pid, "texts").split() if n.isdigit()] or [0])

    def caret():
        """How many different pictures the first line gives in two and a half seconds."""
        x, y, wide, high = map(int, run(app.pid).splitlines()[0].split())
        seen = set()
        for _ in range(10):
            shot = folder / "caret.bmp"
            subprocess.run(["screencapture", "-x", "-t", "bmp", f"-R{x + 290},{y + 60},90,60", str(shot)], check=True)
            seen.add(shot.read_bytes())
            time.sleep(0.15)
        return len(seen)

    try:
        print("     at the start macOS says", says())
        for name in ("increaseContrast", "reduceMotion", "differentiateWithoutColor"): for_all(name, False)

        # Light and dark, while the window is open.
        dark(True)
        start(**{"window.autoDetectColorScheme": True, "editor.cursorBlinking": "blink"})
        check("the window is dark when the Mac is", lambda: light() < 80)
        dark(False)
        check("and light as soon as the Mac is", lambda: light() > 180)
        dark(True)
        check("and dark again", lambda: light() < 80)
        moves = caret()
        stop()

        # These are only sure to count for a program that starts after them.
        for_all("increaseContrast", True)
        for_all("reduceMotion", True)
        check("macOS asks for more contrast and less motion", lambda: {"contrast", "calm"} <= set(says()))
        start(**{"editor.cursorBlinking": "blink"})
        check("more contrast brings the theme with a black ground", lambda: light() == 0)
        still = caret()
        print("     pictures of the caret, usual and with less motion:", moves, still)
        check("the caret blinks", lambda: moves > 1, 1)
        check("and stands still with less motion", lambda: still == 1, 1)
        stop()
        for_all("increaseContrast", False)
        for_all("reduceMotion", False)

        # VoiceOver, while the window is open.
        start()
        few = lines()
        print("     without a screen reader the longest text has", few, "lines;", run(app.pid, "texts").split())
        subprocess.run(["defaults", "write", "com.apple.VoiceOverTraining", "doNotShowSplashScreen", "-bool", "true"])
        subprocess.Popen(["/System/Library/CoreServices/VoiceOver.app/Contents/MacOS/VoiceOverStarter"])
        check("macOS says that VoiceOver is on", lambda: "reader" in says(), 30)
        check("with it the text has far more lines than are on screen", lambda: lines() > max(few, 100))
        front = f"set frontmost of (first process whose unix id is {app.pid}) to true"
        def heard(name, part="", rounds=6):
            """What VoiceOver's panel showed in the next seconds, each text once. Hints come last there, so one look is not enough.
            On a slow machine it still says something long about the step before, so this listens until `part` comes, at most `rounds` times."""
            shots, texts = [picture.replace(".png", f"-{name}-{n}.png") if picture else str(folder / f"said{n}.png") for n in range(5)], {}
            for _ in range(rounds):
                for shot in shots:
                    subprocess.run(["screencapture", "-x", shot])
                    time.sleep(0.4)
                texts.update(dict.fromkeys(s for s in run("said", *shots).splitlines() if s))
                if not part or any(part in s for s in texts):
                    break
            return " | ".join(texts)
        press(front, "delay 3")
        # It greets first, and takes its time on a slow machine.
        time.sleep(15)
        print("     it said first:", heard("first"))
        said = {}
        awaited = {"line 2": "line 2", "line 3": "line 3", "the palette": "Open a file by name", "a row": "Accessibility", "the files": "Files", "a file": "helper.swift", "the terminal": "Terminal", "Return": "spoken"}
        # Words can fall between two pictures, or give way to a hint. Then the step is done once more, after what takes it back, and the
        # words that fit then count too. What is typed for the terminal differs from what it prints, so only the answer counts.
        again = {"line 3": ("key code 125", "line 4"), "the palette": ("key code 53", "delay 1", 'keystroke "p" using {command down, shift down}', "Open a file by name"),
            "a row": ("key code 126", "delay 1", "key code 125", "Accessibility"), "the files": ('keystroke "1" using command down', "delay 1", 'keystroke "e" using {command down, shift down}', "Files"),
            "a file": ("key code 125", "delay 1", "key code 126", "helper.swift"), "the terminal": ("key code 50 using control down", "delay 1", "key code 50 using control down", "Terminal"),
            "Return": ("keystroke \"echo ag''ain\"", "delay 1", "key code 36", "again")}
        repeated = {}
        for name, keys in (("line 2", "key code 125"), ("line 3", "key code 125"), ("right", "key code 124"), ("the palette", 'keystroke "p" using {command down, shift down}'), ("a row", "key code 125"),
                           ("Escape", "key code 53"), ("the files", 'keystroke "e" using {command down, shift down}'), ("a file", "key code 126"), ("the terminal", "key code 50 using control down"),
                           ("echo", 'keystroke "echo spoken"'), ("Return", "key code 36")):
            press(keys)
            part, more = awaited.get(name, ""), again.get(name)
            said[name] = heard(name.replace(" ", "-"), part, 2 if more else 6)
            while more and part not in said[name] and repeated.get(name, 0) < 2:
                repeated[name] = repeated.get(name, 0) + 1
                press(*more[:-1])
                # A second Down is one line further.
                other = f"line {3 + repeated[name]}" if name == "line 3" else more[-1]
                now = heard(f"{name.replace(' ', '-')}-again{repeated[name]}", other, 3)
                said[name] += " | " + now
                if other in now: part = awaited[name] = other
            since = time.time()
            run(app.pid, "texts")
            took = time.time() - since
            print(f"     after {name} it said: {said[name]} (the window answered in {took:.2f} s)", flush=True)
            if took > 1:
                print(subprocess.run(["sample", str(app.pid), "1", "-mayDie"], capture_output=True, text=True).stdout[:6000])
        print("     steps done again:", repeated or "none")
        # Without these the next check would pass when VoiceOver was silent, or spoke about another program.
        for name, part in awaited.items():
            # The first key only ends what it reads by itself.
            if name != "line 2": check(f"after {name} it says {part}", lambda: part in said[name], 1)
        check("the files are not all read out", lambda: "helper.swift" not in said["the files"], 1)
        check("nothing is called collapsed", lambda: not any("collapsed" in s for s in said.values()), 1)
        show()
        stop()
    finally:
        subprocess.run(["pkill", "-x", "VoiceOver"])
        if app and app.poll() is None:
            app.kill()
sys.exit(len(failed) > 0)
