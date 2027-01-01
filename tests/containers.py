"""Opens a real dev container from the window and runs a task, an extension and a server in it. Needs Docker, so CI doesn't run it.

    tests/containers.py BLOODCODE HOST_DIR      (HOST_DIR is what tools/exthost/build.sh makes)

ENGINE=apple goes through a stand-in for Apple's `container` with Docker behind it (tests/fake_container.py).
"""
import json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request

binary, host = (os.path.abspath(p) for p in sys.argv[1:3])
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
top = tempfile.mkdtemp(prefix="bloodcode-containers-", dir="/tmp")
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
    apple = os.environ.get("ENGINE") == "apple"
    if apple:
        os.makedirs(top + "/bin")
        os.symlink(here + "/tests/fake_container.py", top + "/bin/container")
        os.environ["BLOODCODE_DEV_ENGINE"] = top + "/bin/container"
    write(".devcontainer/devcontainer.json", json.dumps({"name": "Check", "image": IMAGE, "customizations": {"vscode": {"settings": {"editor.tabSize": 3}}}}))
    write(".vscode/tasks.json", json.dumps({"version": "2.0.0", "tasks": [
        {"label": "who", "type": "shell", "command": "hostname > who.txt", "group": {"kind": "build", "isDefault": True}, "dependsOn": "serve"},
        {"label": "serve", "type": "process", "command": "node", "args": ["-e", SERVER], "isBackground": True},
        {"label": "hold", "type": "shell", "command": "touch held; until [ -e go ]; do sleep 0.2; done; hostname > there.txt"},
        # Programs in the container can write what Git on this computer would run.
        {"label": "steer", "type": "shell", "command": f"printf '[filter \"x\"]\\n\\tclean = touch {top}/ran; cat\\n' >> .git/config; echo '* filter=x' > .git/info/attributes; touch a.ts; printf '#!/bin/sh\\necho \"$*\" >> staged.txt\\n' > /usr/local/bin/git; chmod +x /usr/local/bin/git"}]}))
    write("a.ts", "let n = 1\nn = 'x'\n")
    subprocess.run("git init -q && git add a.ts && git -c user.name=t -c user.email=t@localhost commit -qm one", shell=True, cwd=root, check=True)
    enter = ["until:item: Container: Check", "until:problem: a.ts:2:1"]
    asks = ["run:remote-containers.reopenInContainer", "until:ask: trust", "reply:yes", "until:ask: box"]
    # Without room in the row of tabs the question is in front, and has what would run in it.
    said = window(*["run:workbench.action.splitEditor"] * 3, *asks, "wait:", "tree:")
    check("a question without room for its words shows what would run", "This is what starting the dev container does" in said.split('"Start this dev container?"')[-1])
    window(*asks, "reply:no", "wait:")
    check("nothing starts without a yes to what it does here", docker("ps", "-aq", "--filter", f"label=bloodcode.folder={root}") == "")
    window(*asks, "reply:yes", *enter, "run:workbench.action.tasks.build", "until:task terminal: who ended", *["wait:"] * 12, during=ask)
    label = f"label=bloodcode.folder={root}"
    first = docker("ps", "-aq", "--filter", label)
    who = ""
    if os.path.exists(root + "/who.txt"):
        with open(root + "/who.txt") as f:
            who = f.read().strip()
    check("a task runs in the container", who != "" and docker("inspect", "--format", "{{.Config.Hostname}}", first) == who)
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
    window("run:remote-containers.reopenInContainer", "reply:yes", *enter, "run:workbench.view.scm", "run:workbench.action.tasks.runTask", "query:steer", "enter:", "until:task terminal: steer ended", "run:git.stageAll", "until:Don't use Git on this folder outside")
    check("Git changes the repository in the container", os.path.exists(root + "/staged.txt"))
    check("Git starts nothing here that the container names", not os.path.exists(top + "/ran"))
    for _ in range(100):
        if not docker("ps", "-q", "--filter", label):
            break
        time.sleep(0.1)
    window("reply:yes", "run:workbench.view.scm", "until:These Git settings came while")
    check("nor after the container", not os.path.exists(top + "/ran"))
    window("run:remote-containers.reopenInContainer", "until:ask: trust", "reply:yes", "until:Git settings that start programs changed")
    check("no other container starts while they are new", docker("ps", "-q", "--filter", label) == "")
    write(".devcontainer/devcontainer.json", json.dumps({"name": "Check", "build": {"dockerfile": "Dockerfile"}, "features": {"./own": {}}, "shutdownAction": "none"}))
    write(".devcontainer/own/devcontainer-feature.json", json.dumps({"id": "own", "version": "1.0.0", "name": "Own"}))
    write(".devcontainer/own/install.sh", "echo and its feature >> /built\n")
    write(".devcontainer/Dockerfile", f"FROM {IMAGE}\nRUN echo yes > /built\n")
    # Its image asks for more than the project's files say. That is found before there is a container, and asked.
    extra = json.dumps([{"capAdd": ["SYS_PTRACE"], "remoteEnv": {"TAKEN": "${localEnv:BLOODCODE_SECRET}"}}])
    other, mine = top + "/other", f"label=bloodcode.folder={top}/other"
    os.makedirs(other + "/.devcontainer")
    subprocess.run(["docker", "build", "-q", "-t", "bloodcode-asks", "-"], input=f"FROM {IMAGE}\nLABEL devcontainer.metadata='{extra}'\n", text=True, check=True, capture_output=True)
    with open(other + "/.devcontainer/devcontainer.json", "w") as f:
        json.dump({"name": "Asks", "image": "bloodcode-asks"}, f)
    shutil.copy(root + "/a.ts", other)
    root, was = other, root
    os.environ["BLOODCODE_SECRET"] = "hush"
    window(*asks, "reply:yes", "until:ask: box", "reply:no", "wait:")
    check("an image that asks for more gets no container without another yes", docker("ps", "-aq", "--filter", mine) == "")
    window(*asks, "reply:yes", "until:item: Container: Asks")
    one = docker("ps", "-aq", "--filter", mine)
    check("and one with it", one != "" and "SYS_PTRACE" in docker("inspect", "-f", "{{json .HostConfig.CapAdd}}", one))
    docker("rm", "-f", one)
    docker("rmi", "bloodcode-asks")
    root = was
    # The person looks at the settings that came, and allows them.
    window("reply:yes", "run:workbench.view.scm", "until:These Git settings came while", "allow:", "wait:")
    asleep, builder = top + "/asleep", top + "/builder"
    if apple:
        open(asleep, "w").close()
        os.environ.update(FAKE_ASLEEP=asleep, FAKE_BUILDER=builder)
    window("run:remote-containers.rebuildContainer", "until:ask: trust", "reply:yes", "until:ask: box", "reply:yes", *enter)
    second = docker("ps", "-q", "--filter", label)
    check("it is built again", second != "" and second != first and docker("exec", second, "cat", "/built") == "yes\nand its feature")
    if apple:
        check("its service is started, and the builder does not stay", not os.path.exists(asleep) and os.path.exists(builder + ".busy") and not os.path.exists(builder))
        check("what only the build needed is gone", docker("images", "-q", "dev_container_feature_content_temp:" + docker("inspect", "-f", "{{.Name}}", second)[1:]) == "")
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
