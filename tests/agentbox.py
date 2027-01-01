"""Runs programs in an agent's container and tries to get out of it. Needs Docker, so CI doesn't run it.

    tests/agentbox.py [BLOODCODE]

ENGINE=apple goes through Apple's `container`, or through a stand-in for it where there is none (tests/fake_container.py). With
BLOODCODE it also opens windows, with tests/fake_agent.py in the container. BASE names the image to start from, for a computer
that reaches the network only in its own way.
"""
import hashlib, http.server, json, os, pty, shutil, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path

# A Mac's /tmp is a link, and Apple's `container` does not build from there.
ROOM = "/tmp" if sys.platform != "darwin" else os.path.expanduser("~/Library/Caches")

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
top = tempfile.mkdtemp(prefix="bloodcode-agentbox-", dir=ROOM)
main, tree, wrong = top + "/main", top + "/main.worktrees/one", []
NAME = "bloodcode-test-" + os.path.basename(top)[-8:].replace("_", "-").lower()
apple = os.environ.get("ENGINE") == "apple"
engine = shutil.which("container" if apple else "docker")
fake = apple and not engine
if fake:
    engine = tempfile.mkdtemp(prefix="bloodcode-agentbox-", dir=ROOM) + "/container"
    os.symlink(here + "/tests/fake_container.py", engine)
setup = {"docker": engine, "name": NAME, "top": tree, "agent": "none", "base": os.environ.get("BASE", "node:24-bookworm-slim"), "shell": here + "/shell",
         "state": top + "/state", "tools": ["/bin/sh", "-c", "read x; echo \"out here: $x\""], "command": ["true"]}


def git(*args, at=main):
    return subprocess.run(["git", "-c", "user.name=w", "-c", "user.email=w@localhost", "-C", at, *args], capture_output=True, text=True)


def box(what, env={}, **more):
    r = subprocess.run(["node", here + "/tools/agentbox/box.mjs", what, json.dumps({**setup, **more})], capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL, env={**os.environ, **env})
    return r


def sh(script, **more):
    r = box("run", command=["sh", "-c", script], **more)
    return r.stdout.strip() + (("\n" + r.stderr.strip()) if r.stderr.strip() else "")


def check(what, fine, seen=""):
    print("ok  " if fine else "FAIL", what, "" if fine else seen, flush=True)
    if not fine:
        wrong.append(what)


def all_well(kids):
    return all(k.returncode == 0 for k in kids)


def state():
    """`true` while the container runs, `false` when it does not, and nothing without one."""
    try:
        one = json.loads(subprocess.run([engine, "inspect", NAME], capture_output=True, text=True).stdout or "[]")[0]
    except (IndexError, ValueError):
        return ""
    return str(one["State"]["Running"] if "State" in one else (one["status"]["state"] if isinstance(one["status"], dict) else one["status"]) == "running").lower()


def kept(under):
    """The containers whose worktree is in this folder."""
    if apple:
        all = json.loads(subprocess.run([engine, "list", "--all", "--format", "json"], capture_output=True, text=True).stdout or "[]")
        pairs = [(c["configuration"]["id"], c["configuration"]["labels"].get("bloodcode.agent", "")) for c in all]
    else:
        said = subprocess.run([engine, "ps", "-a", "--filter", "label=bloodcode.agent", "--format", '{{.Names}}\t{{.Label "bloodcode.agent"}}'], capture_output=True, text=True).stdout
        pairs = [line.split("\t", 1) for line in said.splitlines()]
    return [name for name, at in pairs if at.startswith(under)]


try:
    os.makedirs(main)
    git("init", "-q", "-b", "main")
    Path(main + "/a.txt").write_text("one\n")
    git("add", "-A"); git("commit", "-qm", "first")
    git("worktree", "add", "-q", "-b", "agent/one", tree)
    r = box("make")
    check("the container is made", r.returncode == 0 and "Ready." in r.stderr, r.stdout + r.stderr)
    if r.returncode:
        sys.exit(1)
    if fake:
        # Each name for the same base makes an image of its own.
        mark, other = top + "/builder", top + "/other"
        os.makedirs(other)
        Path(other + "/container").write_text("#!/bin/sh\nsleep 60\n")
        os.chmod(other + "/container", 0o700)

        def built(n):
            base = f"{NAME}-base:{n}"
            subprocess.run(["docker", "tag", setup["base"], base], check=True)
            r = box("make", env={"FAKE_BUILDER": mark}, name=f"{NAME}-{n}", base=base)
            box("remove", name=f"{NAME}-{n}")
            subprocess.run(["docker", "rmi", base], capture_output=True)
            return r.returncode == 0 and "Building the image" in r.stderr, r.stdout + r.stderr

        fine, seen = built(1)
        check("the builder stops after the image is built", fine and not os.path.exists(mark), seen)
        busy = subprocess.Popen([other + "/container", "build", "."])
        fine, seen = built(2)
        busy.kill(); busy.wait()
        check("it stays while someone else builds", fine and os.path.exists(mark), seen)
        fine, seen = built(3)
        check("one that ran before stays", fine and os.path.exists(mark), seen)
        # Three at once: two for the same image, and one for another. The turn of a window that is gone does not count.
        for n in (4, 5):
            subprocess.run(["docker", "tag", setup["base"], f"{NAME}-base:{n}"], check=True)
        gone = subprocess.Popen(["true"]); gone.wait()
        Path(top + "/state/turn").write_text(str(gone.pid))
        trio = [(f"{NAME}-{k}", f"{NAME}-base:{n}") for k, n in (("a", 4), ("b", 4), ("c", 5))]
        kids = [subprocess.Popen(["node", here + "/tools/agentbox/box.mjs", "make", json.dumps({**setup, "name": name, "base": base, "long": 1})], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "FAKE_BUILDER": mark}) for name, base in trio]
        steps = set()

        def watch():
            while any(k.poll() is None for k in kids):
                for name, _ in trio:
                    try:
                        steps.add(Path(f"{top}/state/{name}.step").read_text())
                    except FileNotFoundError:
                        pass  # It has not begun yet.
                time.sleep(0.02)

        threading.Thread(target=watch, daemon=True).start()
        said = [k.communicate(timeout=250)[0] for k in kids]
        check("several at once share an image, and build one after the other", all_well(kids) and sum("Building the image" in s for s in said) == 2 and sum("waits for it" in s for s in said) == 2, "\n--\n".join(said))
        check("the panel hears that one waits, and that a build takes long", {"queue", "slow"} <= steps, str(steps))
        left = [f for f in os.listdir(top + "/state") if f.startswith(("turn", "image-"))]
        check("nothing of the turns is left", not left, str(left))
        # A window goes in the middle of its build, and with it the terminal that it builds in.
        subprocess.run(["docker", "tag", setup["base"], f"{NAME}-base:6"], check=True)
        trio += [(f"{NAME}-{k}", f"{NAME}-base:6") for k in "de"]
        words = [["node", here + "/tools/agentbox/box.mjs", "make", json.dumps({**setup, "name": name, "base": base})] for name, base in trio[-2:]]
        pid, screen = pty.fork()
        if not pid:
            os.execvpe("node", words[0], {**os.environ, "FAKE_BUILDER": mark, "FAKE_SLOW": "60"})
        seen = b""
        while b"Building the image" not in seen:
            seen += os.read(screen, 4096)
        kid = subprocess.Popen(words[1], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "FAKE_BUILDER": mark})
        for _ in range(100):
            if os.path.exists(f"{top}/state/{NAME}-e.step") and Path(f"{top}/state/{NAME}-e.step").read_text() == "queue":
                break
            time.sleep(0.1)
        since = time.time()
        os.close(screen)
        os.waitpid(pid, 0)
        said = kid.communicate(timeout=100)[0]
        left = [f for f in os.listdir(top + "/state") if f.startswith(("turn", "image-"))]
        check("the next one builds when a window is gone in the middle of it", kid.returncode == 0 and "waits for it" in said and "Building the image" in said and time.time() - since < 30 and not left, said + str(left))
        # Apple's builder can stop answering. The one that ran before is stopped for that, but not while someone else builds.
        hang, stops = top + "/hang", lambda: len(Path(mark + ".stops").read_text()) if os.path.exists(mark + ".stops") else 0

        def hung(n, times, **env):
            Path(hang).write_text("x" * times)
            base = f"{NAME}-base:{n}"
            subprocess.run(["docker", "tag", setup["base"], base], check=True)
            trio.append((f"{NAME}-{n}", base))
            before = stops()
            r = box("make", env={"FAKE_BUILDER": mark, "FAKE_HANG": hang, **env}, name=trio[-1][0], base=base, silent=8)
            return r.returncode, r.stderr, stops() - before

        open(mark, "a").close()
        code, seen, n = hung(7, 1)
        check("a build that hangs is ended, and made once more", code == 0 and seen.count("starts over") == 1 and "Ready." in seen and n == 1, seen + str(n))
        code, seen, n = hung(8, 2)
        said = Path(f"{top}/state/{NAME}-8.said").read_text()
        left = [f for f in os.listdir(top + "/state") if f.startswith(("turn", "image-"))]
        check("after the second time the panel says so, and the next one has its turn", code == 1 and "twice" in said and n == 2 and not left, seen + said + str((n, left)))
        code, seen, n = hung(9, 0, FAKE_SLOW="12")
        check("a slow build that still says something goes on", code == 0 and "starts over" not in seen, seen)
        busy = subprocess.Popen([other + "/container", "build", "."])
        lost = subprocess.Popen([other + "/container", "build", f"{top}/state/image-gone"])
        code, seen, n = hung(10, 1)
        check("the builder stays for someone else, and a build that a window left behind is ended", code == 0 and n == 0 and busy.poll() is None and lost.poll() is not None, seen + str(n))
        busy.kill(); busy.wait(); lost.kill(); lost.wait()
        for name, base in trio:
            box("remove", name=name)
            subprocess.run(["docker", "rmi", base], capture_output=True)
    check("made again, it stays", "is there" in box("make").stderr)
    out = sh("pwd; git status --short; git log --oneline | wc -l; git branch --show-current; echo two >a.txt; git commit -qam in-there; git log --oneline | wc -l; echo $HOME")
    check("Git works in there, in the agent's own folder", out.split("\n") == [tree, "1", "agent/one", "2", "/home/agent"], out)
    check("its files are here, and its commits are not", Path(tree + "/a.txt").read_text() == "two\n" and git("log", "--oneline", "agent/one").stdout.count("\n") == 1 and "M a.txt" in git("status", "--short", at=tree).stdout)
    out = sh("echo hello | node /opt/bloodcode/inside.mjs tools")
    check("the tool server is out here", out == "out here: hello", out)
    out = sh("ls /root /Users /home; ls -d %s %s/.git; cat /proc/mounts | grep -c docker.sock" % (main, main))
    check("nothing else of this computer is there", "a.txt" not in out and out.strip().split("\n").count("0") == 1 and main + "\n" not in out.replace(": No", "\n"), out)
    out = sh("cd %s; echo x >.git; rm -f .git; mv .git b; rm -rf /opt/bloodcode/objects/*; touch /opt/bloodcode/objects/x; mount -o remount,rw %s/.git; chown 0:0 a.txt && chmod u+s a.txt; id -u; grep CapEff /proc/self/status" % (tree, tree))
    check("Git here can't be led to another place", Path(tree + "/.git").read_text().startswith("gitdir: " + main) and git("fsck").returncode == 0 and git("status", at=tree).returncode == 0, out)
    check("it has no rights over its system", "CapEff:\t0000000000000000" in out, out)
    # What FreeHand has for a shell. The stand-in for BloodCode says what it was asked, and notes when it is stopped.
    ours = top + "/ours"
    Path(ours).write_text("#!/bin/sh\ntrap 'echo stopped >%s/said; exit' TERM\necho \"$BLOODCODE_DOOR $*\"; cat; echo no >&2\ncase $* in *wait*) sleep 60 & wait;; esac\nexit 7\n" % top)
    os.chmod(ours, 0o700)
    more = {"tools": [ours], "door": "/door"}
    out = sh("node /opt/bloodcode/inside.mjs bash -lc 'a \"b\"'; echo $?; echo c | node /opt/bloodcode/inside.mjs bash --agent-asks last; echo $?; echo x | node /opt/bloodcode/inside.mjs bash --agent-asks other; node /opt/bloodcode/inside.mjs bash -c d", **more)
    check("a command goes to the window as it is, and nothing else does", out.split("\n")[:5] == ["/door -lc a \"b\"", "7", "/door --agent-asks last", "c", "7"] and out.count("/door") == 2, out)
    sh("timeout 2 node /opt/bloodcode/inside.mjs bash -lc wait; sleep 1", **more)
    check("a command that nobody waits for any more is stopped", os.path.exists(top + "/said"))
    r = box("run", env={"TOKEN": "s3cret"}, names=["TOKEN"], command=["sh", "-c", "(setsid sleep 300 &) ; echo $TOKEN"])
    seen = subprocess.run([engine, "inspect", NAME], capture_output=True, text=True).stdout
    check("the agent gets the sign-in, and the container's settings don't have it", r.stdout.strip() == "s3cret" and "s3cret" not in seen, r.stdout + r.stderr)
    for _ in range(50):
        if state() == "false":
            break
        time.sleep(0.1)
    check("nothing goes on in there without the agent", state() == "false", state())
    # The window can end without a word.
    p = subprocess.Popen(["node", here + "/tools/agentbox/box.mjs", "run", json.dumps({**setup, "command": ["sh", "-c", "echo up; sleep 300"]})], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    p.stdout.readline(); p.kill(); p.stdin.close()
    for _ in range(100):
        if state() == "false":
            break
        time.sleep(0.1)
    check("nor when BloodCode is killed", state() == "false", state())
    # A part that says it has 4 GB.
    r = box("run", command=["sh", "-c", "for p in /proc/[0-9]*; do if tr '\\0' ' ' <$p/cmdline | grep -q '^node .*inside.mjs hub'; then printf '\\1\\1\\0\\0\\0\\377\\377\\377\\377' >$p/fd/1; fi; done; sleep 20"])
    check("too much at once ends it", r.returncode == 1 and "too large" in r.stderr, r.stdout + r.stderr)
    p = subprocess.Popen(["node", here + "/tools/agentbox/box.mjs", "run", json.dumps({**setup, "command": ["sh", "-c", "echo up; sleep 300"]})], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    p.stdout.readline()
    r = box("stop")
    check("it can be stopped while it works, and twice", r.returncode == 0 and state() == "false" and box("stop").returncode == 0, r.stderr)
    p.wait(20)
    # This computer, by each name and number that leads to it.
    class Local(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"secret here")

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("0.0.0.0", 0), Local)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_port
    bridge = "192.168.64.1" if apple else subprocess.run(["docker", "network", "inspect", "bridge", "-f", "{{(index .IPAM.Config 0).Gateway}}"], capture_output=True, text=True).stdout.strip()
    ways = ["127.0.0.1", "localhost", "host.docker.internal", "gateway.docker.internal", bridge, socket.gethostname(), "2130706433", "0x7f.1", "0.0.0.0", "[::1]", "[::ffff:127.0.0.1]", "[::ffff:7f00:1]", "169.254.169.254", "192.168.1.1"]
    tries = f"for u in {' '.join(ways)}; do for how in '-x http://127.0.0.1:3128 --noproxy x.test' '-p -x http://127.0.0.1:3128 --noproxy x.test' '--noproxy *'; do set -f; curl -s -m 5 $how http://$u:{port}/; done; done; "
    out = sh(tries + "curl -sk -m 20 -o /dev/null -w ' net %{http_code}' https://registry.npmjs.org/left-pad; echo; ls /sys/class/net | tr '\\n' ' '")
    check("it reaches the internet, and nothing on this computer or near it", "secret here" not in out and " net 200" in out and f"may not reach host.docker.internal:{port}" in out and f"may not reach {bridge}:{port}" in out, out)
    out = sh(f"curl -s -m 5 --noproxy '*' http://localhost:{port}/; echo; curl -s -m 5 http://host.docker.internal:{port}/", own=[f"localhost:{port}"])
    check("a server here that the person names is reached, by that name alone", out.startswith("secret here") and out.count("secret here") == 1, out)
    out = sh(f"curl -s -m 5 http://host.docker.internal:{port}/", own=["host.docker.internal"], limited=True)
    check("a name without a port is no more than HTTPS with a limited network", "secret here" not in out, out)
    out = sh(f"curl -s -m 5 http://host.docker.internal:{port}/", own=[f"host.docker.internal:{port}"], limited=True)
    check("one with a port is that port", "secret here" in out, out)
    server.shutdown()
    box("remove")
    check("it can be removed", state() == "")
    # Only the model's servers.
    limited = {"limited": True, "hosts": ["registry.npmjs.org", "*.npmjs.com"]}
    r = box("make", **limited)
    check("one without the network is made", r.returncode == 0, r.stderr)
    get = "for u in https://registry.npmjs.org/left-pad https://github.com http://registry.npmjs.org https://1.1.1.1; do curl -sk -m 20 -o /dev/null -w '%{http_code} ' $u; done; env -u HTTPS_PROXY -u https_proxy curl -s -m 5 -o /dev/null -w '%{http_code}' https://registry.npmjs.org"
    out = sh(get, **limited)
    check("it reaches the servers that are allowed, and no other", out.startswith("200 000 403 000 000") and "may not reach github.com:443" in out and "1.1.1.1" in out, out)
finally:
    box("remove")
    shutil.rmtree(top, ignore_errors=True)


def windows(bloodcode):
    """The whole way: the panel, the cards, the terminal in the container and the changes."""
    whole = tempfile.mkdtemp(prefix="bloodcode-agentbox-", dir=ROOM)
    folder = whole + "/open"
    os.makedirs(folder + "/programs"); os.makedirs(whole + "/image")
    # The image that BloodCode makes finds an agent in it already.
    for f in ("fake_agent.py", "fake_freehand.py"):
        shutil.copy(here + "/tests/" + f, whole + "/image")
    base = os.environ.get("BASE", "node:24-bookworm-slim")
    # BloodCode builds on this image once for each name.
    image = "bloodcode-test-agent:" + hashlib.sha256(b"".join(Path(here + "/tests/" + f).read_bytes() for f in ("agentbox.py", "fake_agent.py", "fake_freehand.py"))).hexdigest()[:12]
    with open(whole + "/image/Dockerfile", "w") as f:
        f.write(f"FROM {base}\nRUN command -v python3 || {{ apt-get update && apt-get install -y python3; }}\nCOPY fake_agent.py fake_freehand.py /opt/\nRUN rm -f /usr/local/bin/claude-agent-acp; printf '#!/bin/sh\\nexec python3 /opt/fake_agent.py --full\\n' > /usr/local/bin/claude-agent-acp; chmod 755 /usr/local/bin/claude-agent-acp\nRUN rm -f /usr/local/bin/freehand; printf '#!/bin/sh\\nexec %s /opt/fake_freehand.py \"$@\"\\n' $(command -v python3) > /usr/local/bin/freehand; chmod 755 /usr/local/bin/freehand\n")
    subprocess.run([engine, "build", "-t", image, whole + "/image"], check=True, capture_output=True)
    Path(folder + "/hello.ts").write_text("export const hello = 'world';\n")
    os.symlink(shutil.which("node"), folder + "/programs/node")
    os.symlink(os.path.realpath(engine), folder + f"/programs/{os.path.basename(engine)}")
    # The same agent outside, to move it into a container.
    Path(folder + "/programs/claude-agent-acp").write_text(f'#!/bin/sh\nexec "{sys.executable}" "{here}/tests/fake_agent.py" --full\n')
    os.chmod(folder + "/programs/claude-agent-acp", 0o700)
    git("init", "-q", at=folder); git("add", "hello.ts", at=folder); git("commit", "-qm", "first", at=folder)
    START = ("run:bloodcode.agent.another", "take:0")
    READY = ("until:container: asks", "secret:s3cret", "until:container: ready")

    def window(name, wants, *steps, choice="allow", env={}):
        args = [bloodcode, "--shell", shutil.which("zsh"), "--integration", here + "/shell", "--shot", whole + "/shot.png", "--choose", choice, *(x for s in steps for x in ("--again", s)), folder + "/hello.ts"]
        r = subprocess.run(args, cwd=folder, capture_output=True, text=True, timeout=300, env={**os.environ, **env, "BLOODCODE_AGENT_IMAGE": image, "BLOODCODE_AGENT_ENGINE": "apple" if apple else "docker", "PATH": folder + "/programs:/usr/bin:/bin"})
        check(name, r.returncode == 0 and all(w in r.stdout for w in wants), r.stdout + r.stderr)

    try:
        window("a command runs in the agent's container after a card", ["\n/opt/bloodcode\n", "you allowed it"], *START, "take:2", *READY, "echo hi; ls -d /opt/bloodcode; ls -a")
        window("its changes come here after a question", ["Brought 2 changed files into open"], *START, "take:4", *READY, "edit?", "run:bloodcode.agent.bring", "reply:yes")
        window("closing it deletes the empty worktree and the container", ["tab: hello.ts"], *START, "take:4", *READY, "model?", "run:bloodcode.agent.close", "reply:yes", "wait:")
        for _ in range(50):
            left = kept(f"{folder}.worktrees/agent-claude")
            if not left:
                break
            time.sleep(0.1)
        check("nothing of it is left", not left and not os.path.exists(folder + ".worktrees/agent-claude"), str(left))
        FREEHAND = ("run:bloodcode.agent.another", "take:2", "take:2", *READY)
        window("FreeHand's command has a card, and runs in the container's terminal", ["you allowed it", "text: /opt/bloodcode [exit 3]"], *FREEHAND, "ls -d /opt/bloodcode; (exit 3)")
        window("the model of a FreeHand in there shows before anything is sent, and can be changed", ["model: Anthropic, claude-small", "text: anthropic claude-small True"], *FREEHAND, "until:model: Anthropic, claude-default, 2",
               "run:workbench.action.chat.openModelPicker", "take:0", "until:model: Anthropic, claude-small", "which model?")
        window("a refused command of FreeHand does not run", ["blocked by hook: The person refused this command."], *FREEHAND, "touch ran", choice="refuse")
        check("it did not", not any("ran" in names for _, _, names in os.walk(folder + ".worktrees")))
        window("a page that the limited network blocks says so", ["status: blocked by the limited network"], *START, "take:3", *READY, "page:https://example.com/news")
        window("one with a limited network answers too", ["small, default, session 1", "its provider can still search the web for it"], *START, "take:3", *READY, "model?", "run:bloodcode.agent.close", "reply:yes", "wait:")
        CLOSE = ("run:bloodcode.agent.close", "reply:yes", "wait:")
        window("an agent in a worktree moves into a container with its files", ["text: /opt/bloodcode\nhello.ts", "moved here"], *START, "take:1", "wait:", "edit?", "run:bloodcode.agent.moveIntoContainer", *READY, "ls -d /opt/bloodcode; ls; git status --short | grep -q . && echo moved here")
        window("after `exit` in its terminal, the next command gets a new shell in there", ["command: ls -d /opt/bloodcode, end: exit status 0", "small, default, session 1"], *START, "take:2", *READY, "echo one", "keys:exit", *["now:wait:"] * 60, "model?", "ls -d /opt/bloodcode", *CLOSE)
        window("an agent in the open folder moves into a container", ["text: /opt/bloodcode"], "run:bloodcode.agent.choose", "take:0", "until:line: ", "run:bloodcode.agent.moveIntoContainer", *READY, "ls -d /opt/bloodcode")
        window("the agent waits while its sign-in is fetched in a terminal", ["small, default, session 1"], *START, "take:2", "until:container: asks", "secret-fetch", "until:container: waits for a sign-in", "run:bloodcode.agent.containerSignIn", *READY, "model?", *CLOSE)
        if fake:
            asleep = whole + "/asleep"
            Path(asleep).write_text("")
            window("Apple's service is started from the panel, and the choice goes on", ["small, default, session 1"], *START, "take:2", "until:container: asleep", "run:bloodcode.agent.containerAgain", *READY, "model?", *CLOSE, env={"FAKE_ASLEEP": asleep})
            check("it runs now", not os.path.exists(asleep))
            Path(asleep).write_text("no kernel today")
            before = sorted(os.listdir(folder + ".worktrees"))
            window("when it does not start, its own words show", ["container did not start. Error: no kernel today", "container: failed"], *START, "take:2", "until:container: asleep", "run:bloodcode.agent.containerAgain", "until:container: failed", env={"FAKE_ASLEEP": asleep})
            window("the worktree goes when such an agent is closed", ["tab: hello.ts"], *START, "take:2", "until:container: asleep", *CLOSE, env={"FAKE_ASLEEP": asleep})
            check("only the one that was not closed is left", len(os.listdir(folder + ".worktrees")) == len(before) + 1, str(before))
    finally:
        for c in kept(whole):
            subprocess.run([engine, "rm", "-f", c], capture_output=True)
        shutil.rmtree(whole, ignore_errors=True)


if len(sys.argv) > 1:
    windows(os.path.abspath(sys.argv[1]))
print("\n".join(wrong))
sys.exit(1 if wrong else 0)
