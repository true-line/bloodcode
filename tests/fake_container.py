#!/usr/bin/env python3
"""Stands in for Apple's `container` where there is no Mac, with Docker behind it. It takes only what the real one takes (its
source at 1.5.0), answers in the same form and has none of Docker's own words. tests/agentbox.py runs it under that name.
The file in FAKE_BUILDER exists while its builder runs. That one takes one build at a time. Each takes
FAKE_SLOW seconds longer.
While the file in FAKE_ASLEEP exists, its service is off. What is in that file is why it can't be started."""
import argparse, fcntl, json, os, subprocess, sys, time


class Strict(argparse.ArgumentParser):
    def __init__(self, *a, **k):
        super().__init__(*a, allow_abbrev=False, add_help=False, **k)

    def error(self, message):
        sys.stderr.write(f"Error: {message}\n")
        sys.exit(64)


def docker(*args, **more):
    return subprocess.run(["docker", *args], **more)


def ask(*args):
    r = docker(*args, capture_output=True, text=True)
    return json.loads(r.stdout or "[]")


def fail(why):
    sys.stderr.write(f"Error: {why}\n")
    sys.exit(1)


def process(p):
    p.add_argument("-i", "--interactive", action="store_true")
    p.add_argument("-t", "--tty", action="store_true")
    p.add_argument("-e", "--env", action="append", default=[])
    p.add_argument("-w", "--workdir", "--cwd")
    p.add_argument("--ulimit", action="append", default=[])


def shown(names):
    out = []
    for c in ask("inspect", *names) if names else []:
        out.append({"id": c["Name"][1:], "configuration": {"id": c["Name"][1:], "labels": c["Config"]["Labels"] or {}, "networks": []},
                    "status": {"state": "running" if c["State"]["Running"] else "stopped", "networks": []}})
    return out


what, args = sys.argv[1], sys.argv[2:]
p = Strict()
asleep = os.environ.get("FAKE_ASLEEP", "")
builder = os.environ.get("FAKE_BUILDER", "")
off = bool(asleep) and os.path.exists(asleep)
if what == "system" and args == ["start", "--enable-kernel-install"]:
    with open(asleep) as f:
        why = f.read()
    if why:
        fail(why)
    os.remove(asleep)
    sys.stderr.write("Installing kernel...\n")
elif off:
    if what != "system":
        fail("XPC connection error: Connection invalid")
    print("apiserver is not running and not registered with launchd")
    sys.exit(1)
elif what == "system" and args == ["status"]:
    r = docker("info", "-f", "{{.ID}}", capture_output=True)
    print("status running" if r.returncode == 0 else "apiserver is not running")
    sys.exit(r.returncode and 1)
elif what == "image" and args[0] == "inspect":
    if docker("image", "inspect", *args[1:], capture_output=True).returncode:
        fail(f"image not found: {args[1]}")
    print(json.dumps([{"id": a} for a in args[1:]]))
elif what == "inspect":
    found = shown(args) if docker("inspect", *args, capture_output=True).returncode == 0 else []
    if not found:
        fail(f"container not found: {args[0]}")
    print(json.dumps(found, indent=2))
elif what == "list":
    p.add_argument("-a", "--all", action="store_true"); p.add_argument("--format", choices=["json"], required=True)
    o = p.parse_args(args)
    print(json.dumps(shown(subprocess.run(["docker", "ps", "-q"] + ["-a"] * o.all, capture_output=True, text=True).stdout.split())))
elif what == "builder" and args == ["status", "--quiet"]:
    if builder and os.path.exists(builder):
        print("buildkit")
elif what == "builder" and args == ["stop"]:
    os.remove(builder)
elif what == "build":
    if builder:
        open(builder, "a").close()
        # It is free again when the program that builds ends, however that ends.
        busy = os.open(builder + ".busy", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(busy, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fail("the builder has gone away")
        time.sleep(float(os.environ.get("FAKE_SLOW", "0")))
    p.add_argument("-t", "--tag"); p.add_argument("--build-arg", action="append", default=[]); p.add_argument("dir")
    o = p.parse_args(args)
    sys.exit(docker("build", "-t", o.tag, *(x for a in o.build_arg for x in ("--build-arg", a)), o.dir).returncode)
elif what == "create":
    process(p)
    for name in ("--name", "--network", "-m", "--memory"):
        p.add_argument(name)
    for name in ("--label", "--cap-drop", "--mount", "--volume"):
        p.add_argument(name, action="append", default=[])
    p.add_argument("--init", action="store_true"); p.add_argument("--no-dns", action="store_true"); p.add_argument("image"); p.add_argument("words", nargs="*")
    o = p.parse_args(args)
    if o.network != "none":
        fail("only no network is tried here")
    for m in o.mount:
        at = dict(x.partition("=")[::2] for x in m.split(","))
        if not os.path.isdir(at["source"]):
            fail(f"path '{at['source']}' is not a directory")
    if any(len(v.split(":")) != 3 for v in o.volume):
        fail("invalid volume format")
    # The real one shares the whole folder of a single file with the virtual machine.
    if any(os.path.isfile(v.split(":")[0]) and len(os.listdir(os.path.dirname(v.split(":")[0]))) > 1 for v in o.volume):
        fail("a file that is not alone in its folder")
    sys.exit(docker("create", "--init", "--name", o.name, "--network", "none", *(x for l in o.label for x in ("--label", l)), *(x for c in o.cap_drop for x in ("--cap-drop", c)),
                    *(x for m in o.mount for x in ("--mount", m)), *(x for v in o.volume for x in ("--volume", v)), o.image, *o.words).returncode)
elif what == "exec":
    process(p)
    p.add_argument("id"); p.add_argument("words", nargs=argparse.REMAINDER)
    o = p.parse_args(args)
    os.execvp("docker", ["docker", "exec", *["-i"] * o.interactive, *["-t"] * o.tty, *(["-w", o.workdir] if o.workdir else []), *(x for e in o.env for x in ("-e", e)), o.id, *o.words])
elif what in ("start", "stop", "rm"):
    p.add_argument("id")
    if what == "stop":
        p.add_argument("-t", "--time")
    if what == "rm":
        p.add_argument("-f", "--force", action="store_true")
    o = p.parse_args(args)
    sys.exit(docker(what, *(["-t", o.time] if what == "stop" else ["-f"] if what == "rm" else []), o.id, stdout=subprocess.DEVNULL).returncode)
else:
    fail(f"unknown command {what}")
