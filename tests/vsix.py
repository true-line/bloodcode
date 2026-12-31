"""Installs good and hostile .vsix files with extprobe.

    python3 tests/vsix.py EXTPROBE
"""
import hashlib, http.server, io, json, os, stat, struct, subprocess, sys, tempfile, threading, time, warnings, zipfile

probe = os.path.abspath(sys.argv[1])
PACKAGE = {"name": "One", "publisher": "Maker", "version": "1.2.3", "engines": {"vscode": "^1.90.0"}, "displayName": "%title%", "main": "./a.js"}
bad = []
warnings.filterwarnings("ignore", "Duplicate name")  # One test makes such a file on purpose.


def check(what, fine, more=""):
    print("ok  " if fine else "FAIL", what, "" if fine else more)
    if not fine:
        bad.append(what)


def vsix(files, target="", package=PACKAGE, way=zipfile.ZIP_DEFLATED):
    """An archive as bytes. A name can be a ZipInfo, to give it a mode."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", way) as z:
        z.writestr("extension.vsixmanifest", f'<PackageManifest><Metadata><Identity Id="One" {target} /></Metadata></PackageManifest>')
        z.writestr("extension/package.json", json.dumps(package))
        for name, text in files:
            z.writestr(name, text)
    return out.getvalue()


def entry(name, mode):
    info = zipfile.ZipInfo(name)
    info.external_attr = mode << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


with tempfile.TemporaryDirectory() as top:
    home = os.path.join(top, "extensions")

    def call(*args):
        return subprocess.run([probe, home, *args], capture_output=True, text=True, timeout=60)

    def install(data):
        file = os.path.join(top, "x.vsix")
        with open(file, "wb") as f:
            f.write(data)
        return call("install", file, "darwin-arm64")

    def everything():
        return sorted(os.path.relpath(os.path.join(d, f), top) for d, _, fs in os.walk(top) for f in fs)

    big = os.urandom(300_000) + b"a" * 3_000_000
    good = [("extension/package.nls.json", '{"title":"First"}'), ("extension/deep/er/é.txt", "hello"), ("extension/big", big),
            ("extension/empty", ""), (entry("extension/bin/tool", 0o100755), "#!/bin/sh\ntouch RAN\n")]
    got = install(vsix(good, 'TargetPlatform="darwin-arm64"'))
    check("an extension is installed", got.returncode == 0 and "installed Maker.One 1.2.3" in got.stdout, got.stderr)
    folder = os.path.join(home, "maker.one-1.2.3")
    with open(os.path.join(folder, "big"), "rb") as f:
        check("a large file arrives whole", f.read() == big)
    check("a program stays a program, and a text does not become one",
          os.stat(folder + "/bin/tool").st_mode & 0o777 == 0o755 and not os.stat(folder + "/deep/er/é.txt").st_mode & 0o111)
    check("the list names it in its own words", call("list").stdout == "Maker.One 1.2.3 First\n")
    before = everything()
    check("nothing is left beside it", not [p for p in before if ".new-" in p], before)

    plain = vsix([("extension/a", "x")], way=zipfile.ZIP_STORED)
    for what, data in {
        "a name that climbs out": vsix([("extension/../../out", "x")]),
        "a name that climbs out with a backslash": vsix([("extension/..\\..\\out", "x")]),
        "a name with an empty part": vsix([("extension//etc/out", "x")]),
        "a link": vsix([(entry("extension/link", stat.S_IFLNK | 0o777), "/etc")]),
        "a file that is also a folder": vsix([("extension/a", "x"), ("extension/a/b", "x")]),
        "a name that is not text": vsix([("extension/caf12.js", "x")]).replace(b"caf12", b"caf\x82\x82"),
        "one name twice": vsix([("extension/a", "x"), ("extension/a", "y")]),
        "another system": vsix([], 'TargetPlatform="linux-x64"'),
        "an id that is a path": vsix([], package={**PACKAGE, "name": "../../x"}),
        "a version that is a path": vsix([], package={**PACKAGE, "version": "1/../../x"}),
        "one for a newer VS Code": vsix([], package={**PACKAGE, "engines": {"vscode": "^1.999.0"}}),
        "one that names no VS Code": vsix([], package={**PACKAGE, "engines": {}}),
        "no package.json": vsix([]).replace(b"package.json", b"package.jsom"),
        "a wrong checksum": plain.replace(b"x", b"y", 1) if plain.count(b"x") == 1 else plain[:plain.index(b"extension/ax") + 11] + b"y" + plain[plain.index(b"extension/ax") + 12:],
        "no archive": b"hello",
        "an empty file": b"",
    }.items():
        got = install(data)
        check(f"refused: {what}", got.returncode == 1 and got.stderr.startswith("extprobe: ") and everything() == before, (got.returncode, got.stderr, everything()))

    if sys.platform == "darwin":
        got = install(vsix([("extension/Same", "x"), ("extension/same", "y")]))
        check("refused: two names for one file", got.returncode == 1 and everything() == before, got.stderr)

    # An archive that says 10 bytes and unpacks to 200 MB.
    bomb = bytearray(vsix([("extension/bomb", b"\0" * 200_000_000)]))
    at = bomb.rindex(b"extension/bomb") - 46
    bomb[at + 24:at + 28] = struct.pack("<I", 10)
    got = install(bytes(bomb))
    check("refused: more than it says", got.returncode == 1 and everything() == before, got.stderr)

    # Every kind of damage ends in an answer, never in a crash or a file elsewhere.
    data = vsix([("extension/a", "some text " * 20)])
    odd = []
    for i in range(0, len(data), 7):
        for hurt in (data[:i], data[:i] + bytes([data[i] ^ 0xFF]) + data[i + 1:]):
            code = install(hurt).returncode
            if code not in (0, 1):
                odd.append((i, code))
    check("damage never stops the program", not odd, odd)
    check("damage never leaves a file outside", not [p for p in everything() if not p.startswith("extensions/") and p != "x.vsix"])

    # The same version again, ended in the middle at many moments. What the list names is always whole.
    torn = []
    file = os.path.join(top, "x.vsix")
    call("tidy")
    for i in range(40):
        with open(file, "wb") as f:
            f.write(vsix([("extension/package.nls.json", '{"title":"Whole"}'), ("extension/mark", str(i)), ("extension/big", big), ("extension/last", str(i))]))
        going = subprocess.Popen([probe, home, "install", file, "darwin-arm64"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(i * 0.0015)
        going.kill()
        going.wait()
        with open(os.path.join(home, "extensions.json")) as f:
            (one,) = json.load(f)["extensions"]
        at = os.path.join(home, one["folder"])
        texts = []
        for name in ("mark", "last"):
            texts.append(None)
            if os.path.exists(os.path.join(at, name)):
                with open(os.path.join(at, name)) as f:
                    texts[-1] = f.read()
        # The first ones can still be the good one from the top, or the damaged archive's.
        if texts[0] != texts[1] or not os.path.exists(os.path.join(at, "package.json")):
            torn.append((i, texts))
    check("an installation that is cut short leaves the old one working", not torn, torn)
    call("tidy")
    check("what it left goes at the next tidy", len([p for p in os.listdir(home) if os.path.isdir(os.path.join(home, p))]) == 1, os.listdir(home))

    new = install(vsix([("extension/a", "new")], package={**PACKAGE, "name": "one", "version": "2.0.0"}))
    check("a new version takes the old one's place on the list", call("list").stdout == "Maker.one 2.0.0 %title%\n", (new.stderr, call("list").stdout))
    call("tidy")
    check("the old version's folder goes at the next tidy", sorted(p for p in os.listdir(home) if os.path.isdir(os.path.join(home, p))) == ["maker.one-2.0.0"], os.listdir(home))
    list_file = os.path.join(home, "extensions.json")
    with open(list_file, "rb") as f:
        listed = f.read()
    for what, damage in {"cut short": listed[:-3], "a stray byte": listed + b"\xff", "empty": b""}.items():
        with open(list_file, "wb") as f:
            f.write(damage)
        put = install(vsix([], package={**PACKAGE, "name": "three"}))
        off = call("remove", "Maker.one")
        call("tidy")
        with open(list_file, "rb") as f:
            check(f"a damaged list costs no extension: {what}", put.returncode == off.returncode == 1 and f.read() == damage and os.path.exists(home + "/maker.one-2.0.0/a"), (put.stderr, off.stderr, os.listdir(home)))
    with open(list_file, "wb") as f:
        f.write(listed)
    call("remove", "MAKER.ONE")
    check("a removed extension is off the list", call("list").stdout == "")

    # A store on this computer that answers like Open VSX.
    file = vsix([("extension/a", "from the store")])
    served = {}

    class Store(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = served.get(self.path)
            self.send_response(200 if body is not None else 404)
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Store)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{server.server_port}"
    about = {"namespace": "Maker", "name": "One", "version": "1.2.3", "displayName": "First", "engines": {"vscode": "^1.90.0"}, "files": {"download": at + "/f", "sha256": at + "/h"},
             "dependencies": [{"namespace": "a", "extension": "b"}]}
    query = "/api/v2/-/query?extensionId=Maker.One&includeAllVersions=true&targetPlatform="
    first = "&size=1000&offset=0"

    def offer():
        newer = {**about, "version": "9.0.0", "engines": {"vscode": "^1.999.0"}}
        preview = {**about, "version": "2.0.0", "preRelease": True}
        # The store lists previews first, and the version to choose is on its second page.
        served[query + "universal" + first] = json.dumps({"totalSize": 3, "extensions": [newer, preview]}).encode()
        served[query + "universal&size=1000&offset=2"] = json.dumps({"totalSize": 3, "extensions": [about]}).encode()
        served[query + "darwin-arm64" + first] = b'{"extensions":[]}'

    offer()
    served["/api/-/search?size=30&offset=0&query=one%20two"] = json.dumps({"extensions": [about]}).encode()
    served["/f"] = file
    served["/h"] = hashlib.sha256(file).hexdigest().encode() + b"  One.vsix\n"
    check("a search finds an extension", call("search", at, "one two").stdout == "Maker.One 1.2.3 First\n")
    got = call("get", at, "Maker.One", "darwin-arm64")
    check("an extension comes from the store", "installed Maker.One 1.2.3, needs [a.b]" in got.stdout, (got.stdout, got.stderr))
    call("remove", "Maker.One")
    served["/f"] = file + b"x"
    got = call("get", at, "Maker.One", "darwin-arm64")
    check("refused: a download that is not the store's file", got.returncode == 1 and call("list").stdout == "", got.stderr)
    other = vsix([], package={**PACKAGE, "name": "Two"})
    served["/f"], served["/h"] = other, hashlib.sha256(other).hexdigest().encode()
    got = call("get", at, "Maker.One", "darwin-arm64")
    check("refused: another extension than the one asked for", got.returncode == 1 and call("list").stdout == "", got.stderr)
    about["files"]["download"] = "file:///etc/passwd"
    offer()
    got = call("get", at, "Maker.One", "darwin-arm64")
    check("refused: a store that names a file here", got.returncode == 1 and "not safe" in got.stderr, got.stderr)
    check("no download stays behind", not [p for p in everything() if ".get-" in p])
    check("nothing in an extension ran", not os.path.exists("RAN"))
sys.exit(1 if bad else 0)
