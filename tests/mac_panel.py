"""Shows tests/extension's HTML panel in a real window on a Mac, and checks what its page can and can't do.

    python3 tests/mac_panel.py PANELPROBE HOST.mjs PICTURE.png
"""
import base64, http.server, os, re, subprocess, sys, tempfile, threading, time

probe, host, picture = map(os.path.abspath, sys.argv[1:4])
extension = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extension")


def memory():
    """The web view's processes and what each holds, in MB."""
    ps = subprocess.run(["ps", "-axo", "pid=,rss=,comm="], capture_output=True, text=True).stdout
    return {pid: (name.split("/")[-1], int(rss) // 1024) for pid, rss, name in re.findall(r"(\d+) +(\d+) +(.*com\.apple\.WebKit.*)", ps)}


def read(path):
    with open(path, "rb") as f:
        return f.read()


asked = []


class Site(http.server.BaseHTTPRequestHandler):
    """A website that a page shows in a frame. It tries to read a file of the page."""

    def do_GET(self):
        asked.append(self.path)
        self.send_response(200)
        self.send_header("content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"""<script>
            fetch(decodeURIComponent(location.search.slice(1))).then(r => r.text()).then(t => 'read ' + t, e => 'refused')
                .then(said => setInterval(() => parent.postMessage(said, '*'), 500));
        </script>""")

    def log_message(self, *_):
        pass


site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=site.serve_forever, daemon=True).start()
before = memory()
with tempfile.TemporaryDirectory() as folder:
    log = os.path.join(folder, "log")
    with open(log, "w") as out:
        window = subprocess.Popen([probe, host, folder, extension, "check.panel", "40"], stdout=out, stderr=out,
                                  env={**os.environ, "CHECK_SITE": f"http://127.0.0.1:{site.server_port}"})
    said = lambda: read(log).decode()
    end = time.time() + 35
    while time.time() < end and window.poll() is None and "The sum is" not in said():
        time.sleep(0.3)
    time.sleep(2)
    subprocess.run(["screencapture", "-x", picture])
    small = picture + ".jpg"
    subprocess.run(["sips", "-Z", "800", "-s", "format", "jpeg", "-s", "formatOptions", "35", picture, "--out", small], capture_output=True)
    print("picture:", base64.b64encode(read(small)).decode())
    for pid, (name, size) in memory().items():
        if pid not in before:
            print(f"memory: {name} {size} MB")
    press = 'tell application "System Events"\nset frontmost of (first process whose unix id is %d) to true\ndelay 1\nkeystroke "w" using command down\nend tell' % window.pid
    subprocess.run(["osascript", "-e", press], timeout=30)
    end = time.time() + 5
    while time.time() < end and "panel closed" not in said():
        time.sleep(0.3)
    window.terminate()
    window.wait()
    text = said()
print(text)
bad = []
for what, part in {
    "the page's style came from its own file": '"color":"rgb(255, 90, 95)"',
    "the page has the window's colours": '"back":"rgb(22, 24, 29)"',
    "the theme's kind is on the page": '"theme":"vscode-dark"',
    "the page's own rules on scripts hold": '"inline":"blocked"',
    "the page counts as secure": '"secure":true',
    "the page can read its own files": '"own":200',
    "bytes arrive in the extension": '"bytes":',
    "the extension's answer is shown": "The sum is 42",
    "bytes arrive in the page": '"kind":"Uint8Array"',
    "the page's state is kept": 'State { id: 1, json: {"sum":42}',
    "a website in a frame can't read the page's files": '"frame":"refused"',
    "Command-W in the page reaches the window": "Key { id: 1, key: w, cmd: true",
    "the extension hears that its panel closed": "panel closed",
}.items():
    fine = part in text or part.replace('"', '\\"') in text or part.replace('"', '\\\\\\"') in text
    print("ok  " if fine else "FAIL", what)
    bad += [] if fine else [what]
for name in ("outside", "outsideByDots", "web"):
    got = re.search(r'\W+' + name + r'\W+(\d+|refused)', text)
    fine = got and got[1] in ("404", "refused")
    print("ok  " if fine else "FAIL", f"{name} is out of reach:", got and got[1])
    bad += [] if fine else [name]
left = [path for path in asked if path.startswith("/left")]
print("FAIL" if left else "ok  ", "a page can't leave, not even while the next one loads:", asked)
sys.exit(1 if bad or left else 0)
