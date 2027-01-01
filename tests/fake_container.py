#!/usr/bin/env python3
"""Stands in for Apple's `container` where there is no Mac, with Docker behind it. It takes only what the real one takes (its
source at 1.5.0), answers in the same form and has none of Docker's own words. tests/agentbox.py and tests/containers.py run it under that name.
The file in FAKE_BUILDER exists while its builder runs. That one takes one build at a time. Each takes
FAKE_SLOW seconds longer, and says so each second. While there are letters in the file FAKE_HANG, each build takes one away and hangs.
While the file in FAKE_ASLEEP exists, its service is off. What is in that file is why it can't be started."""
import argparse, fcntl, json, os, pathlib, signal, subprocess, sys, time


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
    p.add_argument("-u", "--user")
    p.add_argument("--ulimit", action="append", default=[])


def shown(names):
    out = []
    for c in ask("inspect", *names) if names else []:
        out.append({"id": c["Name"][1:], "configuration": {"id": c["Name"][1:], "labels": c["Config"]["Labels"] or {}, "networks": [], "creationDate": c["Created"],
                                                          "image": {"reference": c["Config"]["Image"], "descriptor": {"digest": c["Image"]}},
                                                          "initProcess": {"environment": c["Config"]["Env"] or [], "user": {"raw": {"userString": c["Config"]["User"]}} if c["Config"]["User"] else {"id": {"uid": 0, "gid": 0}}},
                                                          "mounts": [{"type": {"volume": {"name": m["Name"]}} if m["Type"] == "volume" else {"virtiofs": {}}, "source": m["Source"], "destination": m["Destination"]} for m in c["Mounts"]], "publishedPorts": []},
                    "status": {"state": "running" if c["State"]["Running"] else "stopped", "networks": [], "startedDate": c["State"]["StartedAt"]}})
    return out


def taken(o):
    """What `run` and `create` have in common, in Docker's words."""
    for m in o.mount:
        at = dict(x.partition("=")[::2] for x in m.split(","))
        if set(at) - {"type", "source", "src", "target", "dst", "destination", "readonly", "ro"} or at.get("type") not in ("bind", "virtiofs", "tmpfs"):
            fail(f"unknown directive when parsing mount {m}")
        if not os.path.isdir(at["source"]):
            fail(f"path '{at['source']}' is not a directory")
    return [*(x for l in o.label for x in ("--label", l)), *(x for c in o.cap_drop for x in ("--cap-drop", c)), *(x for m in o.mount for x in ("--mount", m)), *(x for v in o.volume for x in ("--volume", v))]


# The real one becomes its plugin for a build, so that is what a list of programs shows.
PLUGIN = "/plugins/build/bin/build"
if sys.argv[0].endswith(PLUGIN):
    what, args = "build", sys.argv[1:]
else:
    what, args = sys.argv[1], sys.argv[2:]
    if what == "build":
        plugin = os.path.dirname(os.path.abspath(sys.argv[0])) + PLUGIN
        os.makedirs(os.path.dirname(plugin), exist_ok=True)
        try:
            os.symlink(os.path.realpath(__file__), plugin)
        except FileExistsError:
            pass  # It is there from the build before.
        os.execv(plugin, [plugin, *args])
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
    print(json.dumps([{"id": i["Id"][7:], "configuration": {"name": a, "descriptor": {"digest": i["Id"]}, "creationDate": i["Created"]},
                       "variants": [{"platform": {"os": i["Os"], "architecture": i["Architecture"]}, "digest": i["Id"], "size": 1,
                                     "config": {"os": i["Os"], "architecture": i["Architecture"], "created": i["Created"], "config": {k: v for k, v in i["Config"].items() if k in ("User", "Env", "Entrypoint", "Cmd", "WorkingDir", "Labels") and v}}}]}
                      for a in args[1:] for i in ask("image", "inspect", a)]))
elif what == "image" and args[0] == "pull" and (len(args) == 2 or len(args) == 4 and args[1] == "--platform"):
    sys.exit(docker("pull", *args[1:]).returncode)
elif what == "image" and args[0] == "delete" and len(args) == 2:
    sys.exit(docker("rmi", args[1]).returncode)
elif what == "image" and args[0] == "tag" and len(args) == 3:
    sys.exit(docker("tag", *args[1:]).returncode)
elif what == "inspect":
    found = shown(args) if docker("inspect", *args, capture_output=True).returncode == 0 else []
    if not found:
        fail(f"container not found: {args[0]}")
    print(json.dumps(found, indent=2))
elif what == "list":
    p.add_argument("-a", "--all", action="store_true"); p.add_argument("--format", choices=["json"]); p.add_argument("-q", "--quiet", action="store_true")
    o = p.parse_args(args)
    if not o.format and not o.quiet:
        fail("a table is for people")
    found = shown(subprocess.run(["docker", "ps", "-q"] + ["-a"] * o.all, capture_output=True, text=True).stdout.split())
    print("\n".join(c["id"] for c in found) if o.quiet else json.dumps(found))
elif what == "builder" and args == ["status", "--quiet"]:
    if builder and os.path.exists(builder):
        print("buildkit")
elif what == "builder" and args == ["start"]:
    if builder:
        open(builder, "a").close()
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
        hang = os.environ.get("FAKE_HANG", "")
        if hang and (left := pathlib.Path(hang).read_text()):
            with open(hang, "w") as f:
                f.write(left[1:])
            # It waits for the builder, whatever it is told. A helper of it stays and holds what it prints to.
            subprocess.Popen(["sleep", "40"])
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            time.sleep(1000)
        end = time.time() + float(os.environ.get("FAKE_SLOW", "0"))
        while time.time() < end:
            print("still at it", flush=True)
            time.sleep(1)
    p.add_argument("-t", "--tag"); p.add_argument("--build-arg", action="append", default=[]); p.add_argument("dir")
    p.add_argument("-f", "--file"); p.add_argument("--target"); p.add_argument("--platform"); p.add_argument("--no-cache", action="store_true"); p.add_argument("--pull", action="store_true")
    o = p.parse_args(args)
    if os.path.realpath(o.dir) != os.path.abspath(o.dir):
        fail("a folder behind a link is not built")
    more = [x for name in ("file", "target", "platform") if getattr(o, name) for x in ("--" + name, getattr(o, name))]
    sys.exit(docker("build", "-t", o.tag, *more, *["--no-cache"] * o.no_cache, *(x for a in o.build_arg for x in ("--build-arg", a)), o.dir).returncode)
elif what == "run":
    process(p)
    for name in ("--name", "-m", "--memory", "-c", "--cpus", "--entrypoint", "--platform", "--shm-size"):
        p.add_argument(name)
    for name in ("--mount", "--cap-add", "--cap-drop", "--tmpfs"):
        p.add_argument(name, action="append", default=[])
    p.add_argument("-l", "--label", action="append", default=[]); p.add_argument("-v", "--volume", action="append", default=[]); p.add_argument("-p", "--publish", action="append", default=[])
    p.add_argument("-d", "--detach", action="store_true"); p.add_argument("--init", action="store_true"); p.add_argument("image"); p.add_argument("words", nargs=argparse.REMAINDER)
    o = p.parse_args(args)
    if not o.detach or not o.name:
        fail("only one with a name that runs by itself is tried here")
    own = [x for name in ("entrypoint", "platform", "user", "workdir") if getattr(o, name) for x in ("--" + name, getattr(o, name))]
    # Names are ids, so the one of Docker is not printed.
    r = docker("run", "-d", "--name", o.name, "--hostname", o.name, *["--init"] * o.init, *own, *taken(o), *(x for e in o.env for x in ("-e", e)), *(x for c in o.cap_add for x in ("--cap-add", c)), *(x for c in o.publish for x in ("-p", c)),
               o.image, *o.words, stdout=subprocess.DEVNULL)
    if r.returncode == 0:
        print(o.name)
    sys.exit(r.returncode)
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
    if any(len(v.split(":")) != 3 for v in o.volume):
        fail("invalid volume format")
    # The real one shares the whole folder of a single file with the virtual machine.
    if any(os.path.isfile(v.split(":")[0]) and len(os.listdir(os.path.dirname(v.split(":")[0]))) > 1 for v in o.volume):
        fail("a file that is not alone in its folder")
    sys.exit(docker("create", "--init", "--name", o.name, "--network", "none", *taken(o), o.image, *o.words).returncode)
elif what == "exec":
    process(p)
    p.add_argument("id"); p.add_argument("words", nargs=argparse.REMAINDER)
    o = p.parse_args(args)
    os.execvp("docker", ["docker", "exec", *["-i"] * o.interactive, *["-t"] * o.tty, *(["-w", o.workdir] if o.workdir else []), *(["-u", o.user] if o.user else []), *(x for e in o.env for x in ("-e", e)), o.id, *o.words])
elif what in ("start", "stop", "rm", "delete"):
    what = "rm" if what == "delete" else what
    p.add_argument("id")
    if what == "stop":
        p.add_argument("-t", "--time")
    if what == "rm":
        p.add_argument("-f", "--force", action="store_true")
    o = p.parse_args(args)
    sys.exit(docker(what, *(["-t", o.time] if what == "stop" else ["-f"] if what == "rm" else []), o.id, stdout=subprocess.DEVNULL).returncode)
else:
    fail(f"unknown command {what}")
