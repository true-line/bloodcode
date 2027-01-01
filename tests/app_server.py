"""Runs `bloodcode --app-server` between a pretend agent and a pretend tool server: python3 tests/app_server.py BLOODCODE"""
import json, os, signal, socket, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = [sys.executable, f"{HERE}/fake_app_server.py"]

class Agent:
    def __init__(self, socket_path, command=SERVER, **env):
        self.p = subprocess.Popen([sys.argv[1], "--app-server", socket_path, "chart", "--", *command], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, **env})
        self.n = 0
    def ask(self, method, **params):
        self.n += 1
        self.p.stdin.write((json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}) + "\n").encode()); self.p.stdin.flush()
        said = json.loads(self.p.stdout.readline())
        assert said["id"] == self.n, said
        return said["result"]
    def end(self):
        self.p.stdin.close()
        t = time.time(); code = self.p.wait(10)
        return code, time.time() - t

with tempfile.TemporaryDirectory(dir="/tmp") as d:
    door = socket.socket(socket.AF_UNIX); door.bind(f"{d}/s"); door.listen(); door.settimeout(10)
    a = Agent(f"{d}/s", NET="http://127.0.0.1:9", AWAY="https://127.0.0.1:9")
    window, _ = door.accept(); window.settimeout(10); heard = window.makefile("r")
    assert json.loads(heard.readline()) == {"server": "chart"}
    assert "io.modelcontextprotocol/ui" in a.ask("initialize", capabilities={"roots": {}})["seen"]["extensions"]
    assert [t["name"] for t in a.ask("tools/list")["tools"]] == ["show", "plain"]
    a.ask("tools/call", name="plain", arguments={})
    a.ask("tools/call", name="show", arguments={"a": "é"})
    page = json.loads(heard.readline())
    assert page["kind"] == "page" and page["title"] == "Chart" and "waiting" in page["html"] and json.loads(page["input"]) == {"a": "é"}, page
    def window_asks(id, method, params):
        window.sendall((json.dumps({"about": page["about"], "id": id, "method": method, "params": json.dumps(params)}) + "\n").encode())
        return json.loads(heard.readline())
    said = window_asks("7", "tools/call", {"name": "again", "arguments": {"b": 1}})
    assert said["id"] == "7" and not said["failed"] and "again" in said["result"], said
    assert window_asks("8", "tools/call", {"name": "none"})["failed"]
    assert page["rules"] == {"connect": [], "load": [], "frames": [], "copies": False}, page["rules"]
    print("ok a page and its questions pass through the relay")
    # More than a pipe holds, both ways.
    assert len(a.ask("tools/call", name="plain", arguments={"size": 3_000_000, "b": "y" * 3_000_000})["content"][0]["text"]) > 6_000_000
    # The time for a line may not grow with its square.
    t = time.time(); a.ask("tools/call", name="plain", arguments={"size": 40_000_000}); took = time.time() - t
    assert took < 15, took
    print(f"ok long lines pass, 40 MB in {took:.1f} s")
    a.ask("tools/call", name="show", arguments={"open": 1})
    page = json.loads(heard.readline())
    assert page["rules"] == {"connect": ["http://127.0.0.1:9"], "load": ["http://127.0.0.1:9"], "frames": ["https://127.0.0.1:9"], "copies": False}, page["rules"]
    print("ok the window hears which addresses a page names")
    window.sendall(b"\xff{]\n"); window.close(); heard.close(); time.sleep(.2)
    a.ask("tools/call", name="show", arguments={})
    a.ask("tools/list")
    code, took = a.end()
    assert code == 0 and took < 2, (code, took)
    print("ok it goes on without the window, and ends with the agent")
    a = Agent(f"{d}/none", DEAF="1"); a.ask("tools/list")
    code, took = a.end()
    assert code == 0 and took < 5, (code, took)
    print("ok a server that does not end is ended")
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        for closes in (False, True):
            a = Agent(f"{d}/none", DEAF="1"); a.ask("tools/list")
            if closes: a.p.stdin.close(); time.sleep(.3)
            a.p.send_signal(sig)
            assert a.p.wait(3) == 128 + sig
            left = subprocess.run(["pgrep", "-f", f"{HERE}/fake_app_server.py"], capture_output=True, text=True).stdout
            assert not left, (sig, closes, left)
    print("ok a signal to the relay ends the server, too")
    assert Agent(f"{d}/none", ["/no/such/program"]).p.wait(5) == 127
    a = Agent(f"{d}/none"); a.ask("tools/list"); a.p.stdout.close()
    a.p.stdin.write(b'{"jsonrpc":"2.0","id":9,"method":"tools/list"}\n'); a.p.stdin.flush()
    a.p.wait(5)
    print("ok an agent that is gone does not leave the server behind")
# The same with a server on the web.
sys.path.insert(0, HERE)
import fake_app_server
def curls(url): return subprocess.run(["pgrep", "-x", "curl"], capture_output=True, text=True).stdout
with tempfile.TemporaryDirectory(dir="/tmp") as d:
    def on_web(url, key="k"): return {"BLOODCODE_WEB_SERVER": json.dumps({"type": "http", "name": "chart", "url": url, "headers": [{"name": "X-Key", "value": key}]})}
    web = [sys.argv[1], "--web-server"]
    door = socket.socket(socket.AF_UNIX); door.bind(f"{d}/s"); door.listen(); door.settimeout(10)
    server, url = fake_app_server.serve(forgets=True)
    a = Agent(f"{d}/s", web, **on_web(url))
    window, _ = door.accept(); window.settimeout(10); heard = window.makefile("r"); heard.readline()
    assert "io.modelcontextprotocol/ui" in a.ask("initialize", capabilities={})["seen"]["extensions"]
    a.p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    assert [t["name"] for t in a.ask("tools/list")["tools"]] == ["show", "plain"]
    assert "show" in a.ask("tools/call", name="show", arguments={"a": "é"})["content"][0]["text"]
    page = json.loads(heard.readline())
    assert page["kind"] == "page" and "waiting" in page["html"], page
    assert [m for m, _ in server.seen].count("initialize") == 2, server.seen
    t = time.time(); assert len(a.ask("tools/call", name="plain", arguments={"size": 3_000_000, "b": "y" * 1_000_000})["content"][0]["text"]) > 4_000_000
    print(f"ok a server on the web brings its page, and a lost session begins anew ({time.time() - t:.1f} s for 4 MB)")
    code, took = a.end()
    assert code == 0 and took < 2 and server.seen[-1] == ("DELETE", server.session), (code, took, server.seen[-3:])
    print("ok it says good-bye to the session")
    a = Agent(f"{d}/none", web, **on_web(url, "wrong"))
    a.p.stdin.write(b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}\n'); a.p.stdin.flush()
    assert "sign-in" in json.loads(a.p.stdout.readline())["error"]["message"]
    a.end()
    # A server that wants a sign-in: the program has no key, and the window sends its requests.
    keys = socket.socket(socket.AF_UNIX); keys.bind(f"{d}/k"); keys.listen(); keys.settimeout(10)
    a = Agent(f"{d}/none", web, BLOODCODE_WEB_SERVER=json.dumps({"socket": f"{d}/k", "key": "word"}))
    def put(line): a.p.stdin.write((json.dumps({"jsonrpc": "2.0", **line}) + "\n").encode()); a.p.stdin.flush()
    def got(): return json.loads(a.p.stdout.readline())
    window, _ = keys.accept(); window.settimeout(10); heard = window.makefile("r")
    assert json.loads(heard.readline()) == {"key": "word"}
    def news(id, *texts, **more): window.sendall((json.dumps({"id": id, "texts": texts, **more}) + "\n").encode())
    put({"id": 1, "method": "initialize", "params": {}}); job = json.loads(heard.readline())
    assert job["method"] == "POST" and json.loads(job["body"])["method"] == "initialize", job
    window.sendall(b'\xff\n{]\n{"id":77,"ended":true}\n')
    news(job["id"], json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-06-18"}}), status=200, heads=[{"name": "mcp-session-id", "value": "s1"}], ended=True)
    assert got()["result"]["protocolVersion"] == "2025-06-18"
    put({"id": 2, "method": "tools/list"}); job = json.loads(heard.readline())
    assert {"name": "Mcp-Session-Id", "value": "s1"} in job["heads"], job
    news(job["id"], status=200); news(job["id"], json.dumps({"jsonrpc": "2.0", "method": "notifications/progress"})); news(job["id"], json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"tools": []}}), ended=True)
    assert got()["method"] == "notifications/progress" and got()["result"] == {"tools": []}
    put({"id": 3, "method": "tools/list"}); news(json.loads(heard.readline())["id"], status=401, ended=True)
    assert "sign-in" in got()["error"]["message"]
    put({"id": 4, "method": "tools/list"}); heard.readline(); heard.close(); window.close()
    assert got()["id"] == 4
    put({"id": 5, "method": "tools/list"}); assert "error" in got()
    code, took = a.end(); assert code == 0 and took < 2, (code, took)
    print("ok with a key in the window, the window sends the requests, and nothing goes without it")
    # Nothing answers there, and the request is still open when the signal comes.
    deaf = socket.socket(); deaf.bind(("127.0.0.1", 0)); deaf.listen()
    a = Agent(f"{d}/none", web, **on_web(f"http://127.0.0.1:{deaf.getsockname()[1]}/"))
    a.p.stdin.write(b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}\n'); a.p.stdin.flush(); time.sleep(.5)
    assert curls(url)
    a.p.send_signal(signal.SIGTERM); assert a.p.wait(3) == 128 + signal.SIGTERM
    time.sleep(.2); assert not curls(url)
    print("ok a signal ends its requests, too")
left = subprocess.run(["pgrep", "-f", f"{HERE}/fake_app_server.py"], capture_output=True, text=True).stdout
assert not left, left
