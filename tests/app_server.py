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
left = subprocess.run(["pgrep", "-f", f"{HERE}/fake_app_server.py"], capture_output=True, text=True).stdout
assert not left, left
