"""Checks that installed extensions start when they are needed, stop when they are not, and keep what they should.

    python3 tests/hub.py HUBPROBE EXTPROBE HOST.mjs

With KEYCHAIN=yes it also keeps a password in the real keychain of a Mac, and removes it again. Only for a machine that is
nobody's, such as a runner of CI.
"""
import os, shutil, subprocess, sys, tempfile, zipfile

hub, ext, host = map(os.path.abspath, sys.argv[1:4])
here = os.path.dirname(os.path.abspath(__file__))
bad = []


def check(what, fine, more=""):
    print("ok  " if fine else "FAIL", what, "" if fine else more)
    if not fine:
        bad.append(what)


def read(path):
    with open(path, "rb") as f:
        return f.read()


with tempfile.TemporaryDirectory() as top:
    top = os.path.realpath(top)
    root, home, state = (os.path.join(top, d) for d in ("root", "extensions", "state"))
    for path in ("a.plain", "b.other", "sub/c.txt", "sub/deep/d.txt", ".git/e.txt"):
        path = os.path.join(root, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write("teh cat\n")
    package = os.path.join(top, "check.vsix")
    with zipfile.ZipFile(package, "w") as z:
        z.writestr("extension.vsixmanifest", "<PackageManifest/>")
        for d, _, files in os.walk(os.path.join(here, "extension")):
            for f in files:
                z.write(os.path.join(d, f), "extension/" + os.path.relpath(os.path.join(d, f), os.path.join(here, "extension")))
    subprocess.run([ext, home, "install", package, "darwin-arm64"], check=True)

    def run(*steps, **env):
        got = subprocess.run([hub, host, home, state, root, *steps], capture_output=True, text=True, timeout=180, env={**os.environ, **env})
        if got.returncode or "never came" in got.stdout:
            print(got.stdout, got.stderr, file=sys.stderr)
        return got.stdout

    plain, other = os.path.join(root, "a.plain"), os.path.join(root, "b.other")
    said = run("open", other, "running", "open", plain, "until", "is misspelt", "running", "later", "1000", "running",
               "close", plain, "running", "later", "100", "running", "later", "400", "running", "open", plain,
               # The two come in any order.
               "until", "is misspelt & Started { id: BloodCode.check }")
    check("the process runs only while a file needs it", [l for l in said.splitlines() if l.startswith("running")]
          == ["running " + x for x in ("false", "true", "true", "true", "true", "false")], said)
    check("it starts again for the next file", said.count("Started { id: BloodCode.check }") == 2, said)

    said = run("run", "check.folder", "until", "times")
    check("a command starts its extension", "times 1" in said, said)
    check("a search finds what VS Code would", "found a.plain,sub/c.txt,sub/deep/d.txt | .git/e.txt,a.plain,b.other,sub/c.txt,sub/deep/d.txt | sub/c.txt | sub/c.txt" in said, said)
    check("a password comes back", "secret hush one" in said, said)
    check("no password is in a file", not [f for d, _, fs in os.walk(state) for f in fs if b"hush" in read(os.path.join(d, f))])
    check("what an extension keeps is there the next time", "times 2" in run("run", "check.folder", "until", "times"))
    ends = lambda: sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(state) for f in fs if f == "ends")
    # Every window before this one has ended one, and the first of them two.
    check("extensions get time to finish", ends() == 4, ends())
    said = run("run", "check.folder", "until", "times", "later", "400", "run", "check.folder", "until", "times")
    check("a command during the end waits for the next process", "times 3" in said and "times 4" in said and ends() == 6, said)
    kept = [read(os.path.join(d, f)) for d, _, fs in os.walk(state) for f in fs if f == "bloodcode.check.json"]
    check("what an extension keeps as the window closes is not lost", any(len(k) > 600000 for k in kept), [len(k) for k in kept])
    check("only this user can open what extensions keep", os.stat(state).st_mode & 0o77 == 0, oct(os.stat(state).st_mode))
    if os.environ.get("KEYCHAIN") == "yes" and sys.platform == "darwin":
        place = ["security", "find-generic-password", "-s", "BloodCode extensions", "-a", "bloodcode.check/one"]
        there = lambda: subprocess.run(place, capture_output=True).returncode == 0
        try:
            said = run("keychain", "yes", "run", "check.folder", "until", "times")
            check("the keychain keeps a password", "secret hush one" in said and there(), said)
        finally:
            said = run("keychain", "yes", "run", "check.forget", "until", "left")
        check("and it is gone from there once the extension drops it", "left 0" in said and not there(), said)
    said = run("tool", "a b", "until", "Ask {", "yes", "1", "later", "2", "later", "400", "tool", "a b c", "until", "Ask {", "yes", "2", "later", "2")
    check("a tool starts its extension, also while the last process ends", "never came" not in said and said.count("Started {") == 2 and "error: true" not in said and said.count("Ended {") == 2, said)
    said = run("tool", "slow", "until", "Ask {", "yes", "1", "later", "400", "running", "fall", "tool", "a", "until", "Ask { run: 2")
    check("a tool holds the process, and ends with it", "never came" not in said and "counting slow" in said and "running true" in said and "The extensions have stopped." in said, said)
    check("no tool runs in a folder that is not trusted", "tool Option.None" in run("trust", "no", "tool", "a"))
    said = run("later", "3", "running", "write", os.path.join(root, "sub/check.sign"))
    check("no file wakes an extension that waits for another", "running false" in said, said)
    said = run("later", "3", "until", "Started {", "later", "400", "running", "later", "9", "running")
    check("a file in the folder wakes its extension, once", said.count("running false") == 2 and said.count("Started {") == 1, said)
    # Enough files, looked through before that one, that the search takes more than one turn.
    for n in range(100):
        os.makedirs(os.path.join(root, f"x/{n}"))
        for k in range(100):
            open(os.path.join(root, f"x/{n}/{k}.txt"), "w").close()
    said = run("later", "30", "later", "0", "until", "Started {")
    check("it is found as well when the first look is late", "never came" not in said, said)
    shutil.rmtree(os.path.join(root, "x"))
    typed = os.path.join(root, "a.ts")
    with open(typed, "w") as f:
        f.write("const n: number = 'x'\n")
    said = run("open", typed, "until", "Started { id: vscode.typescript", "later", "1")
    check("TypeScript comes along, and starts for a file that is not on screen", "never came" not in said and "Trouble" not in said, said)
    os.remove(typed)
    os.remove(os.path.join(root, "sub/check.sign"))
    said = run("trust", "no", "open", plain, "run", "check.folder", "later", "9", "running")
    check("nothing runs in a folder that is not trusted", said.splitlines() == ["no extension has check.folder", "running false"], said)
    check("an unknown command is not one of an extension", "no extension has other.go" in run("run", "other.go"))

    if sys.platform == "darwin":
        os.makedirs(os.path.join(top, "beside/deep"))
        inside, beside = os.path.join(root, "sub/new.txt"), os.path.join(top, "beside/new.txt")
        said = run("run", "check.watch", "until", "watching", "write", inside, "until", "inside made new.txt", "write", os.path.join(root, "sub/c.txt"), "until", "inside changed c.txt", "remove", inside, "until", "inside gone new.txt",
                   "write", os.path.join(top, "beside/deep/no.txt"), "write", beside, "until", "outside made new.txt")
        check("extensions hear of files that change", "never came" not in said and "no.txt" not in said, said)

    said = run("open", plain, "until", "Started {", "fall", "until", "Started {", "fall", "until", "Started {", "fall", "later", "9", "running")
    check("a crash is followed by a new start, but not for ever", said.count("Started {") == 3 and said.rstrip().endswith("running false"), said)
    # A folder with `env` alone, so there is no Node to find.
    os.makedirs(os.path.join(top, "bare"))
    os.symlink("/usr/bin/env", os.path.join(top, "bare/env"))
    said = run("open", plain, "later", "9", "running", PATH=os.path.join(top, "bare"))
    check("without Node it says so once", said.splitlines() == ["Event.Failed { why: They need Node, which is not installed. }", "running false"], said)
sys.exit(1 if bad else 0)
