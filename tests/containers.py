"""Opens a real dev container from the window and runs a task, an extension and a server in it. Needs Docker, so CI doesn't run it.

    tests/containers.py BLOODCODE HOST_DIR      (HOST_DIR is what tools/exthost/build.sh makes)
"""
import json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request

binary, host = (os.path.abspath(p) for p in sys.argv[1:3])
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The user of the container has to get to every folder above.
top = tempfile.mkdtemp(prefix="bloodcode-containers-", dir="/tmp")
os.chmod(top, 0o711)
root, wrong = top + "/project", []
IMAGE = os.environ.get("IMAGE", "node:22-bookworm-slim")
SERVER = "require('http').createServer((q, r) => r.end('from ' + require('os').hostname())).listen(18231, '127.0.0.1')"


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True).stdout.strip()


def window(*steps, during=None):
    args = [binary, "--shell", shutil.which("zsh"), "--integration", top + "/shell", "--host", host + "/host.mjs", "--extensions", top + "/extensions", "--shot", top + "/shot.png"]
    for s in steps:
        args += ["--again", s]
    if during:
        threading.Thread(target=during, daemon=True).start()
    r = subprocess.run([*args, root + "/a.ts"], cwd=root, env={**os.environ, "HOME": top}, capture_output=True, text=True, timeout=100)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
        wrong.append("the window ended with an error")
    return r.stdout


def check(what, fine):
    print("ok  " if fine else "FAIL", what)
    if not fine:
        wrong.append(what)


def write(name, text):
    os.makedirs(os.path.dirname(f"{root}/{name}"), exist_ok=True)
    with open(f"{root}/{name}", "w") as f:
        f.write(text)


answers = []


def ask():
    for _ in range(600):
        try:
            answers.append(urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://127.0.0.1:18231", timeout=2).read().decode())
            return
        except OSError:
            time.sleep(0.1)


try:
    shutil.copytree(here + "/shell", top + "/shell")
    write(".devcontainer/devcontainer.json", json.dumps({"name": "Check", "image": IMAGE, "customizations": {"vscode": {"settings": {"editor.tabSize": 3}}}}))
    write(".vscode/tasks.json", json.dumps({"version": "2.0.0", "tasks": [
        {"label": "who", "type": "shell", "command": "hostname > who.txt", "group": {"kind": "build", "isDefault": True}, "dependsOn": "serve"},
        {"label": "serve", "type": "process", "command": "node", "args": ["-e", SERVER], "isBackground": True},
        {"label": "hold", "type": "shell", "command": "touch held; until [ -e go ]; do sleep 0.2; done; hostname > there.txt"}]}))
    write("a.ts", "let n = 1\nn = 'x'\n")
    enter = ["until:item: Container: Check", "until:problem: a.ts:2:1"]
    window("run:remote-containers.reopenInContainer", "reply:yes", *enter, "run:workbench.action.tasks.build", "until:task terminal: who ended", *["wait:"] * 12, during=ask)
    label = f"label=bloodcode.folder={root}"
    first = docker("ps", "-aq", "--filter", label)
    who = ""
    if os.path.exists(root + "/who.txt"):
        with open(root + "/who.txt") as f:
            who = f.read().strip()
    check("a task runs in the container", who != "" and first.startswith(who))
    check("a server in it is reached from here", answers == ["from " + who])
    for _ in range(100):
        if not docker("ps", "-q", "--filter", label):
            break
        time.sleep(0.1)
    check("it stops with the window", docker("ps", "-q", "--filter", label) == "")
    # A second window on the folder comes and goes, while a task runs in the first one.
    long = threading.Thread(target=window, args=("run:remote-containers.reopenInContainer", "reply:yes", *enter, "run:workbench.action.tasks.runTask", "query:hold", "enter:", "until:task terminal: hold ended"))
    long.start()
    for _ in range(600):
        if os.path.exists(root + "/held") or not long.is_alive():
            break
        time.sleep(0.1)
    window("run:remote-containers.reopenInContainer", "reply:yes", *enter)
    time.sleep(5)
    both = docker("ps", "-q", "--filter", label)
    write("go", "")
    long.join()
    check("it goes on while another window uses it", both != "" and os.path.exists(root + "/there.txt"))
    for _ in range(100):
        if not docker("ps", "-q", "--filter", label):
            break
        time.sleep(0.1)
    check("and stops with the last one", docker("ps", "-q", "--filter", label) == "")
    write(".devcontainer/devcontainer.json", json.dumps({"name": "Check", "image": IMAGE, "shutdownAction": "none"}))
    window("run:remote-containers.rebuildContainer", "reply:yes", *enter)
    second = docker("ps", "-q", "--filter", label)
    check("it is built again", second != "" and second != first)
    time.sleep(3)
    left = docker("exec", second, "sh", "-c", "for p in /proc/[0-9]*; do tr '\\0' ' ' <$p/cmdline; echo; done")
    check("nothing of the window stays in one that goes on", "relay.mjs" not in left and "ports.mjs" not in left and "host.mjs" not in left)
finally:
    for c in docker("ps", "-aq", "--filter", f"label=bloodcode.folder={root}").split():
        docker("rm", "-f", c)
    shutil.rmtree(top, ignore_errors=True)
if wrong:
    print("\n".join(wrong))
sys.exit(1 if wrong else 0)
