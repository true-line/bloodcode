"""Lets an agent use a tool that brings a page (MCP Apps), in BloodCode's real window on a Mac, and types in the page.

    python3 tests/mac_app_page.py BLOODCODE PICTURE.png

It needs a logged-in Mac that lets this program press keys. Leave the keyboard and mouse alone while it runs.
"""
import base64, http.server, json, os, pathlib, socket, socketserver, subprocess, sys, tempfile, threading, time

bloodcode, picture = map(os.path.abspath, sys.argv[1:3])
tests = pathlib.Path(__file__).resolve().parent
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


reached = []


class Web(http.server.BaseHTTPRequestHandler):
    """The network, as far as the page is concerned. It notes what reaches it."""
    def do_GET(self):
        reached.append(self.path)
        self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()
    def log_message(self, *_): pass


class Server(http.server.ThreadingHTTPServer):
    """Without looking up its own name, for which macOS can ask about the local network over the window."""
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


web = Server(("127.0.0.1", 0), Web)
threading.Thread(target=web.serve_forever, daemon=True).start()
# A frame of ours may not go to http at all, so this one is https, as far as a page can tell: a connection is enough to count.
secure = socket.create_server(("127.0.0.1", 0))


def count():
    while True:
        secure.accept()[0].close()
        reached.append("/away")


threading.Thread(target=count, daemon=True).start()


def wait(what, look, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if got := look():
            print("ok  ", what, flush=True)
            return got
        time.sleep(0.3)
    print("FAIL", what, flush=True)
    subprocess.run(["screencapture", "-x", picture])
    subprocess.run(["sips", "-Z", "900", "-s", "format", "jpeg", "-s", "formatOptions", "35", picture, "--out", picture + ".jpg"], capture_output=True)
    print("     picture:", base64.b64encode(pathlib.Path(picture + ".jpg").read_bytes()).decode())
    print("     the page said", heard(), "and reached", reached)
    sys.exit(1)


def press(*lines):
    subprocess.run(["osascript", "-e", "\n".join(['tell application "System Events"', *lines, "end tell"])], check=True, timeout=60)


def middle(role, name=""):
    """Where the first thing of that role and name is, as the Mac tells people who can't see it."""
    look = f'''tell application "System Events" to tell (first process whose unix id is {app.pid})
    repeat with e in (entire contents of window 1 as list)
        try
            if role of e is "{role}" and ("{name}" is "" or name of e is "{name}" or description of e is "{name}") then
                set {{x, y}} to position of e
                set {{w, h}} to size of e
                return ((x + w div 2) as text) & " " & ((y + h div 2) as text)
            end if
        end try
    end repeat
end tell'''
    return subprocess.run(["osascript", "-e", look], capture_output=True, text=True, timeout=120).stdout.split()


with tempfile.TemporaryDirectory() as top:
    top = pathlib.Path(top).resolve()
    root, home, said, programs = top / "root", top / "home", top / "said", top / "programs"
    config = home / ".config/bloodcode"
    for one in (root, config, programs):
        one.mkdir(parents=True)
    # The person said yes to this folder before.
    (config / "trusted").write_text(f"{root}\n")
    (root / "a.plain").write_text("teh cat\n")
    (root / ".mcp.json").write_text(json.dumps({"mcpServers": {"charts": {"command": sys.executable, "args": [str(tests / "fake_app_server.py")], "env": {"SAID": str(said), "NET": f"http://127.0.0.1:{web.server_port}", "AWAY": f"https://127.0.0.1:{secure.getsockname()[1]}"}}}}))
    agent = programs / "claude-agent-acp"
    agent.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{tests}/fake_agent.py" --full\n')
    agent.chmod(0o755)
    (top / "helper.swift").write_text(HELPER)
    subprocess.run(["swiftc", top / "helper.swift", "-o", top / "helper"], check=True)
    click = lambda spot: subprocess.run([top / "helper", *spot], check=True)
    heard = lambda: said.read_text() if said.exists() else ""
    app = subprocess.Popen([bloodcode, "a.plain"], cwd=root, env={**os.environ, "HOME": str(home), "PATH": f"{programs}:/usr/bin:/bin"})
    try:
        wait("a window is on screen", lambda: subprocess.run([top / "helper", str(app.pid)], capture_output=True, text=True).stdout.split())
        front = f"set frontmost of (first process whose unix id is {app.pid}) to true"
        press(front, "delay 3", 'keystroke "p" using {command down, shift down}', "delay 1", 'keystroke "Agent: Choose an Agent"', "delay 1", "key code 36", "delay 1", "key code 36")
        click(wait("the tool server of the folder has a card", lambda: middle("AXButton", "Allow for this session")))
        ask = lambda words: press("delay 3", 'keystroke "p" using {command down, shift down}', "delay 1", 'keystroke "Agent: Open"', "delay 1", "key code 36", "delay 1", f'keystroke "{words}"', "key code 36")
        ask("app:{}")
        wait("the page shows what the tool gave, apart from ours and without the network", lambda: "show {}, apart, net shut" in heard())
        press("delay 1", 'keystroke "zz"', "delay 1")
        wait("the keyboard stays where it was", lambda: "typed" not in heard(), 1)
        # That went into the prompt, where the next words to the agent go, too.
        press("key code 51", "key code 51")
        click(wait("the page is in the window for people who can't see it", lambda: middle("AXWebArea")))
        press("delay 1", 'keystroke "abc"')
        wait("what is typed in the page stays there", lambda: "typed abc" in heard().lower() and "abc" not in (root / "a.plain").read_text())
        subprocess.run(["screencapture", "-x", picture])
        press("delay 1", 'keystroke "w" using command down', "delay 2")
        wait("Command-W in the page closes it", lambda: not middle("AXWebArea"))
        ask('app:{\\"leave\\": 1}')
        wait("a page that wants to go elsewhere is there", lambda: 'show {"leave": 1}, apart, net shut' in heard())
        time.sleep(4)
        wait("nothing of them reached the network", lambda: not reached, 1)
        # The same page gets there once it names the address, so the tries above were real ones.
        ask('app:{\\"leave\\": 1, \\"open\\": 1}')
        wait("a page that names an address reaches it", lambda: {"/image", "/fetch", "/away"} <= set(reached))
        press(front, 'keystroke "q" using command down')
        wait("Command-Q closes the window", lambda: app.poll() is not None)
        sys.exit(app.returncode)
    finally:
        app.kill()
