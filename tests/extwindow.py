"""Checks extensions in the whole window, without showing it.

    python3 tests/extwindow.py BLOODCODE SHELL HOST.mjs EXTPROBE [EXTENSION_FOLDER...]

Each EXTENSION_FOLDER is the built source of TypeScript's extension from VS Code, of Prettier, of ESLint, of the React snippets or of BasedPyright.
"""
import concurrent.futures, hashlib, http.server, io, json, os, subprocess, sys, tempfile, threading, time, zipfile

bloodcode, shell, host, extprobe = map(os.path.abspath, sys.argv[1:5])
others = {os.path.basename(os.path.abspath(f)): os.path.abspath(f) for f in sys.argv[5:]}
# What a package of each holds.
PARTS = {"typescript-language-features": ["dist", "out", "resources", "schemas", "node_modules"], "prettier-vscode": ["dist", "node_modules/prettier"], "vscode-eslint": ["client/out", "server/out"], "vscode-snippets": ["lib"], "vscode-pyright": ["dist"]}
here = os.path.dirname(os.path.abspath(__file__))
others["models"], PARTS["models"] = os.path.join(here, "extension_models"), ("",)
others["words"], PARTS["words"] = os.path.join(here, "extension_words"), ("",)
# Chooses a language, for which the process of the extensions starts again.
GERMAN = ('with:workbench.action.configureLocale {"language": "de"}', "wait:")
START = ("reply:yes", "until:is misspelt")
# Trusts the folder, and goes to the second line once TypeScript is up.
TYPED = ("reply:yes", "until:Cannot find name", "caret:5")
# Turns Copilot's suggestions on too, with a sign-in.
SUGGEST = (*TYPED, "run:github.copilot.chat.completions.enable", "reply:yes", "reply:yes", "wait:")
# Tests of the extension begin on its lines.
TESTED = "teh cat\nsays meow\nteh dog\nsays woof\n"
# A folder whose path no row of tabs has room for.
DEEP = "a-long-name-without-a-space-" * 5 + "/work folder/the end"
# The one that is first in the list, which is a stand-in here.
AGENT = ("run:bloodcode.agent.choose", "take:0")


def tools(text):
    return "tools:" + json.dumps([["check_words", {"text": text}]])


def packed(folder, to, parts=("",)):
    with zipfile.ZipFile(to, "w") as z:
        z.writestr("extension.vsixmanifest", "<PackageManifest/>")
        if parts != ("",):
            for f in os.listdir(folder):
                if f.startswith("package") and f.endswith(".json"):
                    z.write(os.path.join(folder, f), "extension/" + f)
        for part in parts:
            if os.path.isfile(os.path.join(folder, part)):
                z.write(os.path.join(folder, part), "extension/" + part)
            for d, _, files in os.walk(os.path.join(folder, part), followlinks=True):
                for f in files:
                    z.write(os.path.join(d, f), "extension/" + os.path.relpath(os.path.join(d, f), folder))


# How many versions are asked for when only the newest one counts.
FIRST = 10
GROWN = "fresh", "ripe", "coded", "swap", "lies", "sink", "moved", "keeps", "brings", "calm", "still", "gone", "quiet"


def shop():
    """A store on this computer that answers like Open VSX. It has an extension that brings another along, and a broken one."""
    pages = {}
    fetched = set()

    small = {}

    def growing(name, everywhere, look):
        """Each of these has a newer version once its first one was fetched: one of today, an older one, one that brings code, one that is another extension, one whose package is of another version, and one that is older again when it is asked for."""
        newer = name in fetched
        when = time.strftime("%Y-%m-%dT%H:%M:%S.5Z", time.gmtime(time.time() - (60 if name in ("fresh", "lies", "sink", "brings") else 86400 * 3)))
        file = f"{at}/{name}{2 if newer else 1}"
        if name == "sink" and newer:
            file = f"{at}/{name}1"
        one = {"namespace": "Shop", "name": "fresh" if name == "swap" and newer else name, "version": ("0.5.0" if name == "sink" and not look else "1.1.0") if newer else "1.0.0", "engines": {"vscode": "^1.90.0"}, "timestamp": when, "files": {"download": file, "sha256": file + ".sum"}}
        all_of = [one]
        if name in ("moved", "keeps", "gone") and not look:
            # Since its page was read there is a much newer one, in place of the old one or beside it.
            all_of = [{**one, "version": "9.9.9", "files": {"download": f"{at}/{name}2", "sha256": f"{at}/{name}2.sum"}}] + ([{**one, "version": "1.0.0", "files": {"download": f"{at}/{name}1", "sha256": f"{at}/{name}1.sum"}}] if name == "keeps" else [])
        return json.dumps({"totalSize": len(all_of), "extensions": all_of if everywhere else []}).encode()

    class Shop(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            grown = [n for n in GROWN if f"Shop.{n}&" in self.path]
            body = growing(grown[0], "targetPlatform=universal" in self.path, "size=10&" in self.path) if grown else pages.get(self.path) or small.get(self.path.lower())
            if body is None and "extensionId=BloodCode." in self.path:
                body = b'{"totalSize": 0, "extensions": []}'
            if self.path[1:-1] in GROWN and self.path.endswith("1"):
                fetched.add(self.path[1:-1])
            self.send_response(404 if body is None else 200)
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Shop)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{server.server_port}"
    about = {}
    for name, pack in ("look", ["more"]), ("more", []), ("broken", []):
        file = io.BytesIO()
        with zipfile.ZipFile(file, "w") as z:
            z.writestr("extension.vsixmanifest", "<PackageManifest/>")
            z.writestr("extension/package.json", json.dumps({"name": name, "publisher": "Shop", "version": "1.0.0", "engines": {"vscode": "*"}, "extensionPack": [f"Shop.{x}" for x in pack], "contributes": {"themes": [{"label": name, "path": "t.json"}]}}))
            z.writestr("extension/t.json", "{}")
        pages["/" + name] = file.getvalue()
        pages[f"/{name}.sum"] = hashlib.sha256(file.getvalue() if name != "broken" else b"").hexdigest().encode()
        about[name] = {"namespace": "Shop", "name": name, "version": "1.0.0", "displayName": f"The {name}", "engines": {"vscode": "*"}, "files": {"download": f"{at}/{name}", "sha256": f"{at}/{name}.sum"}, "bundledExtensions": [{"namespace": "Shop", "extension": x} for x in pack]}
        if name == "look":
            about[name]["files"].update({kind: f"{at}/look.{kind}" for kind in ("manifest", "readme", "changelog")})
            about[name]["downloadCount"] = 1234
        for size in 1000, FIRST:
            for system in "universal", "darwin-arm64", "linux-x64":
                pages[f"/api/v2/-/query?extensionId=Shop.{name}&includeAllVersions=true&targetPlatform={system}&size={size}&offset=0"] = json.dumps({"totalSize": 2, "extensions": [{**about[name], "version": "2.0.0", "preRelease": True}] if system == "universal" else []}).encode()
            pages[f"/api/v2/-/query?extensionId=Shop.{name}&includeAllVersions=true&targetPlatform=universal&size={size}&offset=1"] = json.dumps({"totalSize": 2, "extensions": [about[name]]}).encode()
    for name in GROWN:
        for n, version in (1, "1.0.0"), (2, "1.1.0"):
            file = io.BytesIO()
            with zipfile.ZipFile(file, "w") as z:
                z.writestr("extension/package.json", json.dumps({"name": name, "publisher": "Shop", "version": "9.9.9" if name in ("lies", "moved", "keeps", "gone") and n == 2 else version, "engines": {"vscode": "^1.90.0"}, **({"main": "x.js"} if name == "coded" and n == 2 else {}), **({"extensionPack": ["Shop.more"]} if name in ("brings", "quiet") and n == 2 else {})}))
                z.writestr("extension/x.js", "")
            pages[f"/{name}{n}"] = file.getvalue()
            pages[f"/{name}{n}.sum"] = hashlib.sha256(file.getvalue()).hexdigest().encode()
        pages[f"/api/-/search?size=30&offset=0&query={name}"] = json.dumps({"extensions": [{"namespace": "Shop", "name": name, "version": "1.0.0", "displayName": f"Shop {name}"}]}).encode()
    many = []
    for version in "1.2.0", "1.1.0", "1.0.0":
        file = io.BytesIO()
        with zipfile.ZipFile(file, "w") as z:
            z.writestr("extension/package.json", json.dumps({"name": "many", "publisher": "Shop", "version": version, "engines": {"vscode": "^1.90.0"}}))
        pages[f"/many{version}"] = file.getvalue()
        pages[f"/many{version}.sum"] = hashlib.sha256(file.getvalue()).hexdigest().encode()
        many.append({"namespace": "Shop", "name": "many", "version": version, "preRelease": version == "1.2.0", "verified": True, "engines": {"vscode": "^1.90.0"}, "timestamp": f"2026-0{version[2]}-05T10:00:00Z" if version != "1.0.0" else "2025-12-05T10:00:00Z", "files": {"download": f"{at}/many{version}", "sha256": f"{at}/many{version}.sum"}, "dependencies": [{"namespace": "Else", "extension": "thing"}] if version == "1.1.0" else []})
    for size in 1000, FIRST:
        for system in "universal", "darwin-arm64", "linux-x64":
            pages[f"/api/v2/-/query?extensionId=Shop.many&includeAllVersions=true&targetPlatform={system}&size={size}&offset=0"] = json.dumps({"totalSize": 3, "extensions": many if system == "universal" else []}).encode()
    pages["/api/-/search?size=30&offset=0&query=many"] = json.dumps({"extensions": [{"namespace": "Shop", "name": "many", "version": "1.1.0", "displayName": "So many"}]}).encode()
    pages["/look.manifest"] = json.dumps({"name": "look", "license": "MIT", "categories": ["Themes"], "homepage": "https://look.example/", "contributes": {"themes": [{"label": "Look at night", "path": "t.json"}]}}).encode()
    pages["/look.readme"] = b'# Nice\n<p align="center"><img src="https://look.example/a.png" alt="A night"></p>\n\nCalm *colours*.\n\n' + b"".join(b"Line %d of many.\n\n" % n for n in range(200)) + b"The last line."
    pages["/look.changelog"] = b"## 1.0.0\n- Darker"
    pages["/api/-/search?size=30&offset=0&query=nice%20look"] = json.dumps({"extensions": [about["look"], about["broken"]]}).encode()
    # Names count in any case, as in Open VSX.
    small.update({path.lower(): body for path, body in pages.items()})
    return at


STORE = shop()
LAUNCH = {".vscode/launch.json": '{ // Two.\n"configurations": [{"type": "check", "request": "launch", "name": "First", "bad": true}, {"type": "check", "request": "launch", "name": "Second", "program": "${workspaceFolder}/a.plain", "terminal": true}]}'}
TASKS = {".vscode/tasks.json": r"""{ // Comments are fine.
"version": "2.0.0", "tasks": [
  {"label": "prepare", "command": "echo one > ready.txt"},
  {"label": "check", "command": "cat ready.txt && cat found.txt", "problemMatcher": {"owner": "mine", "pattern": {"regexp": "^(.*):(\\d+):(\\d+): (.*)$", "message": 4}}},
  {"label": "all", "group": {"kind": "build", "isDefault": true}, "dependsOn": ["prepare", "check"], "dependsOrder": "sequence"},
  {"label": "fails", "command": "echo no; exit 3"}, {"label": "after", "command": "echo two > ready.txt", "dependsOn": "fails"},
  {"label": "greet", "type": "process", "command": "/bin/sh", "args": ["-c", "echo $0-$1 > ready.txt", "${input:who}", "${input:what}"]},
  {"label": "watch", "isBackground": true, "command": "echo Start; echo a.plain:1:1: Bad; echo Done; read x < more.fifo; echo Start; echo Done; sleep 30", "problemMatcher": {"owner": "w", "pattern": {"regexp": "^(.*):(\\d+):(\\d+): (.*)$", "message": 4}, "background": {"beginsPattern": "^Start", "endsPattern": "^Done"}}},
  {"label": "go on", "command": "echo > more.fifo", "dependsOn": "watch"},
  {"label": "round", "dependsOn": "trip"}, {"label": "trip", "dependsOn": "round"}, {"label": "script", "type": "nobody", "x": 1}, {"label": "mine", "type": "count", "what": "mine", "other": 1}, {"label": "none", "type": "count", "what": "nothing"}, {"label": "chain", "dependsOn": "count: words"}, {"label": "named", "command": "echo ${command:check.name} ${input:asked} > ready.txt"}, {"label": "place", "command": "echo ${relativeFile}:${lineNumber} > ready.txt"}
], "inputs": [{"id": "who", "type": "promptString", "default": "me"}, {"id": "what", "type": "pickString", "options": ["a", {"label": "Second", "value": "b c"}]}, {"id": "asked", "type": "command", "command": "check.name", "args": {"first": "one"}}]}""",
    "found.txt": "a.plain:2:3: Odd\n./other.plain:1:1: Odder\nnothing\n"}

OPENING = {".vscode/tasks.json": '{"version": "2.0.0", "tasks": [{"label": "first", "command": "echo first > ready.txt", "runOptions": {"runOn": "folderOpen"}}]}'}

# The least that Git takes for a repository.
REPOSITORY = {".git/HEAD": "ref: refs/heads/main\n", ".git/config": "[core]\n\trepositoryformatversion = 0\n", ".git/objects/none": "", ".git/refs/none": ""}


def task(name):
    return ["run:workbench.action.tasks.runTask", "query:" + name, "enter:"]


def IN_STORE(name):
    """Installs it through the Extensions view."""
    return ["run:workbench.view.extensions", "query-store:" + name, f"until:row: 1Shop {name}", f"row-menu:Shop {name}", "until:line: Install", "pick:0", 'until:notice: Do you trust the publisher "shop"?', "choose:0", f"until:Shop.{name} 1.0.0 is installed."]


# A name, the file to open, the steps, what must be there at the end, what must not, and the files after it.
CASES = [
    ("nothing of an extension runs before the folder is trusted", "a.plain", [], ["host: false"], ["misspelt"], {}),
    ("nor after a no", "a.plain", ["reply:no"], ["host: false"], ["misspelt"], {}),
    ("nor for a command, until there is a yes", "b.other", ["run:check.ask"], ["host: false"], ["chooser"], {}),
    ("a file no extension is for starts none", "b.other", [], ["host: false"], [], {}),
    ("problems show, and follow a file", "a.plain", [*START], ['problem: a.plain:1:1 "teh" is misspelt', 'problem: a.plain:2:3 "teh" is misspelt'], [], {}),
    ("a file is formatted", "a.plain", [*START, "run:editor.action.formatDocument", "wait:"], ["host: true"], ["misspelt"], {"a.plain": "teh cat\n  teh é teh\n"}),
    ("only the selection is formatted", "a.plain", [*START, "caret:12", "run:editor.action.formatSelection", "gone:2:3", "run:workbench.action.files.save"], ["1:1"], [], {"a.plain": "teh cat\n  the é the\n"}),
    ("an extension sees a file in the language that was chosen for it", "b.other", ['with:workbench.action.editor.changeLanguageMode {"language": "plain"}', "until:ask: trust", "reply:yes", "until:misspelt"], ['problem: b.other:1:1 "teh" is misspelt'], [], {}),
    ("the shortcuts of an extension run its commands, with their arguments", "a.plain", [*START, "press:cmd+alt+f9", "views:", "until:row: 0+Comments", "press:ctrl+alt+f10", "until:notice: Pressed by its own key", "press:x", "until:no shortcut x"], ["notice: Pressed by its own key"], [], {}),
    ("an extension's shortcut waits for the folder to be trusted", "b.other", ["press:ctrl+alt+f10"], ["host: false"], ["Pressed"], {}),
    ("all open files of a kind change their language with it", "a.plain", [*START, "open:b.other", "open:c.other", "wait:", "open:.vscode/settings.json", "with:editor.action.selectAll {}", 'type:{"files.associations": {"*.other": "plain"}}', "run:workbench.action.files.save", *[x for f in ("b", "c") for x in ("wait:", f"open:{f}.other", "run:editor.action.formatDocument", "wait:", "run:workbench.action.files.save")]], ["host: true"], [], {"b.other": "the\n", "c.other": "the\n"}, {}, [], {"c.other": "teh\n"}),
    ("a save formats when the settings say so", "a.plain", [*START, "run:workbench.action.files.save", "wait:"], [], ["misspelt"], {"a.plain": "the cat\n  the é the\n"}, {"editor.formatOnSave": True}),
    ("a save formats only the lines that Git has otherwise", "a.plain", [*START, "run:workbench.action.files.save", "wait:", "wait:"], ["misspelt"], [], {"a.plain": "the cat\nteh same\nthe end\n"}, {"editor.formatOnSave": True, "editor.formatOnSaveMode": "modifications"}, [], {"a.plain": "teh cat\nteh same\nteh end\n"}, {"a.plain": "one\nteh same\ntwo\n"}),
    ("how much a save formats means nothing when it does not format", "a.plain", [*START, "caret:0", "type:x", "run:workbench.action.files.save", "wait:", "wait:"], ["misspelt"], [], {"a.plain": "xteh cat\n  teh é teh\n"}, {"editor.formatOnSaveMode": "modificationsIfAvailable"}),
    ("a save formats nothing when Git has the same", "a.plain", [*START, "caret:0", "type:x", "run:workbench.action.files.save", "wait:", "wait:"], ["misspelt"], [], {"a.plain": "xteh cat\n  teh é teh\n"}, {"editor.formatOnSave": True, "editor.formatOnSaveMode": "modifications"}, [], {}, {"a.plain": "xteh cat\n  teh é teh\n"}),
    ("a save formats everything when there is no Git to ask", "a.plain", [*START, "run:workbench.action.files.save", "wait:", "wait:"], [], ["misspelt"], {"a.plain": "the cat\n  the é the\n"}, {"editor.formatOnSave": True, "editor.formatOnSaveMode": "modificationsIfAvailable"}),
    ("the changed lines are formatted", "a.plain", [*START, "run:editor.action.formatChanges", "wait:", "wait:", "run:workbench.action.files.save"], [], [], {"a.plain": "teh cat\n  the é the\n"}, {}, [], {}, {"a.plain": "teh cat\n"}),
    ("what is pasted is formatted", "a.plain", [*START, "caret:0", "paste:teh big ", "wait:", "wait:", "run:workbench.action.files.save"], [], [], {"a.plain": "the big teh cat\n  teh é teh\n"}, {"editor.formatOnPaste": True}),
    ("what is pasted stays as it is", "a.plain", [*START, "caret:0", "paste:teh big ", "wait:", "wait:", "run:workbench.action.files.save"], [], [], {"a.plain": "teh big teh cat\n  teh é teh\n"}),
    ("some letters format their line", "a.plain", [*START, "caret:7", "type:;", "wait:", "wait:", "key:enter", "wait:", "wait:", "type:x", "run:workbench.action.files.save"], [], [], {"a.plain": "semi2 teh cat;\nline2 x\n  teh é teh\n"}, {"editor.formatOnType": True, "editor.tabSize": 2, "editor.detectIndentation": False}),
    ("letters format nothing unless the settings say so", "a.plain", [*START, "caret:7", "type:;", "wait:", "run:workbench.action.files.save"], [], [], {"a.plain": "teh cat;\n  teh é teh\n"}),
    ("a save still happens when the formatter falls over", "a.plain", [*START, "caret:0", "type:fall ", "run:workbench.action.files.save", "wait:"], ["Saved without formatting"], [], {"a.plain": "fall teh cat\n  teh é teh\n"}, {"editor.formatOnSave": True}),
    ("a save still happens when Format File comes right after", "a.plain", [*START, "run:workbench.action.files.save", "now:run:editor.action.formatDocument", "wait:"], [], ["misspelt"], {"a.plain": "the cat\n  the é the\n"}, {"editor.formatOnSave": True}),
    ("a save still happens when another file is formatted", "a.plain", [*START, "run:workbench.action.files.save", "now:open:other.plain", "now:run:editor.action.formatDocument", "wait:"], [], [], {"a.plain": "the cat\n  the é the\n", "other.plain": "teh\n"}, {"editor.formatOnSave": True}),
    ("a folder with a long path is trusted with its whole path and the warning in sight", "a.plain", ["run:workbench.action.splitEditor", "until:ask: trust", "tree:"], ["/work folder/the end? Extensions and Git run code, and what is in the folder can steer them.", "Yes, I trust it"], [], {}),
    ("after a no the question comes again", "a.plain", ["reply:no", "run:editor.action.formatDocument", "until:ask: trust"], ["host: false"], [], {}),
    ("the rest of a suggestion comes while the person types on", "a.plain", [*START, "caret:7", "type: slow", "type:.", "until:hint: later", "take-hint:0", "now:type:.", "until:Came later", "run:workbench.action.files.save"], [], [], {"a.plain": "use later\nteh cat slow.later.\n  teh é teh\n"}),
    ("two changes to one file go in together", "a.plain", [*START, "run:check.twice", "until:Twice", "run:workbench.action.files.save"], ["Twice true"], [], {"a.plain": "1the cat\n  the é the\n", "shut.txt": "1one\n"}),
    ("a password is typed into a hidden field, and only its extension gets it", "b.other", ["run:check.hush", "reply:yes", "until:chooser:", "hush:abc", "until:Too short", "hush:d", "gone:Too short", "enter:", "until:Once more", "hush:pass", "hush:word", "enter:", "until:then"], ["notice: Heard 4", "notice: Hidden, then password"], ["chooser", "line: abc"], {}),
    ("a fix is chosen", "a.plain", [*START, "run:editor.action.quickFix", "until:line: Spell it right", "pick:0", "wait:", "run:workbench.action.files.save"], ["a.plain:2:3"], ["a.plain:1:1"], {"a.plain": "the cat\n  teh é teh\n"}),
    ("files are made, moved and deleted in one step", "b.other", ["run:check.files", "reply:yes", "until:Files true", "run:workbench.action.files.save"], ["tab: sub/c.other"], ["tab: b.other"], {"new/made.txt": "made", "shut.txt": "one\n", "b2.txt": "two\n", "sub/c.other": "moved teh\n", "b.other": None, "other.plain": None}),
    ("no file is touched when one change can't be made", "b.other", ["run:check.files.bad", "reply:yes", "until:Files false"], [], [], {"new/made.txt": None, "b2.txt": None, "b.other": "teh\n", "other.plain": "teh\n"}),
    ("lines are put in their places without an extension", "in.ts", ["run:editor.action.reindentlines", "run:workbench.action.files.save", "open:b.other", "run:editor.action.reindentlines", "until:BloodCode knows no rules"], ["host: false"], [], {"in.ts": "if (a) {\n  b()\n}\n"}, {}, [], {"in.ts": "if (a) {\nb()\n  }\n"}),
    ("imports are organized at once", "a.plain", [*START, "run:editor.action.organizeImports", "until:a.plain:1:3", "run:workbench.action.files.save"], [], ["chooser"], {"a.plain": "  teh é teh\nteh cat\n"}),
    ("Fix All makes the only change there is", "a.plain", [*START, "run:editor.action.fixAll", "gone:misspelt", "run:workbench.action.files.save"], [], ["chooser"], {"a.plain": "the cat\n  the é the\n"}),
    ("a refactoring is chosen", "a.plain", [*START, "run:editor.action.refactor", "until:line: Whisper", "pick:0", "gone:misspelt", "run:workbench.action.files.save"], [], ["Spell it right", "Fix the spelling", "chooser"], {"a.plain": "TEH CAT\n  TEH É TEH\n"}),
    ("changes of a kind are made by a command", "a.plain", [*START, 'with:editor.action.codeAction {"kind": "refactor", "apply": "first"}', "gone:misspelt", 'with:editor.action.refactor {"kind": "source"}', "until:refused: source is not a kind of refactor.", "run:workbench.action.files.save"], [], ["chooser"], {"a.plain": "TEH CAT\n  TEH É TEH\n"}),
    ("what can't be found is said", "a.plain", [*START, 'with:editor.action.sourceAction {"kind": "source.none"}', "until:refused: No extension has changes of this kind for this file."], [], ["chooser"], {}),
    ("the preferred fix is made by itself", "a.plain", [*START, "run:editor.action.autoFix", "wait:", "run:workbench.action.files.save"], ["a.plain:2:3"], ["a.plain:1:1", "chooser"], {"a.plain": "the cat\n  teh é teh\n"}),
    ("a save makes the changes that the settings ask for", "a.plain", [*START, "run:workbench.action.files.save", "wait:", "wait:"], [], ["misspelt", "chooser"], {"a.plain": "  the é the\nthe cat\n"}, {"editor.codeActionsOnSave": {"source.organizeImports": "explicit", "source.fixAll": "explicit", "refactor": "never"}}),
    ("a save formats after its changes", "a.plain", [*START, "run:workbench.action.files.save", "wait:", "wait:"], [], ["misspelt"], {"a.plain": "  the é the\nthe cat\n"}, {"editor.codeActionsOnSave": ["source.organizeImports"], "editor.formatOnSave": True}),
    ("a save goes on when nothing of the kind is there", "a.plain", [*START, "caret:0", "type:x", "run:workbench.action.files.save", "wait:", "wait:"], [], [], {"a.plain": "xteh cat\n  teh é teh\n"}, {"editor.codeActionsOnSave": {"source.none": "explicit", "source.fixAll.check": "never"}}),
    ("an extension changes a file before it is saved, and its line ends", "a.plain", [*START, "caret:0", "type:ends ", "run:workbench.action.files.save", "wait:"], [], [], {"a.plain": "told ends teh cat\r\n  teh é teh\r\n"}, {}),
    ("an extension tidies a file with editor commands before it is saved", "a.plain", [*START, "caret:0", "type:trim ", "run:workbench.action.files.save", "wait:"], [], [], {"a.plain": "trim teh\n  teh\n"}, {}, [], {"a.plain": "teh  \n  teh"}),
    ("a file is saved when an extension never gets done with it", "a.plain", [*START, "caret:0", "type:hang ", "run:workbench.action.files.save", "wait:"], [], [], {"a.plain": "hang teh cat\n  teh é teh\n"}, {}),
    ("an extension that saves the file while it is saved doesn't wait for itself", "a.plain", [*START, "caret:0", "type:again ", "run:workbench.action.files.save", "wait:"], [], [], {"a.plain": "true again teh cat\n  teh é teh\n"}, {}),
    ("a file that closes with its changes is changed by extensions first", "a.plain", [*START, "caret:0", "type:ends ", "run:workbench.action.closeActiveEditor", "reply:yes", "wait:"], [], ["tab: a.plain"], {"a.plain": "told ends teh cat\r\n  teh é teh\r\n"}, {}),
    ("an extension saves a file and hears how it ended", "a.plain", [*START, "run:check.saves", "until:notice: Kept"], ['notice: Kept true false 2 "told ends teh cat\\r\\n  teh é teh\\r\\n"'], [], {}),
    ("an extension writes output, which shows at once", "a.plain", [*START, "run:check.writes", "until:notice: Wrote", "until:second", "wait:"], ['"channels":["Check Log","Check Output"],"shown":"Check Output","text":"first é\\nsecond\\n"'], ["gone"], {}),
    ("what is written while the output opens shows too", "a.plain", [*START, "run:check.writesAtOnce", "until:second"], [], [], {}),
    ("the output can be chosen and cleared, and says what is missing", "a.plain", [*START, "run:check.writes", "until:second", "run:workbench.output.action.clearOutput", 'until:"text":""', "run:workbench.action.showOutputChannels", "until:line: Check Log", "query:Check Log", "enter:", "until:[warning] careful",
        "run:workbench.action.showOutputChannels", "until:line: Check Log", "query:Extension Host", "enter:", "until:check.not.there", "wait:"], ["the command check.not.there, which BloodCode does not have"], [], {}),
    ("a screen reader finds the output and its buttons", "a.plain", [*START, "run:check.writes", "until:second", "tree:"], ['"Channel: Check Output"', '"Turn Auto Scrolling Off"', '"Open Output in Editor"', '"Clear Output"', "Output, Check Output"], [], {}),
    ("an extension shows places that it knows, and puts a snippet in", "a.plain", [*START, "run:check.places", "until:notice: Places", "wait:"], ["notice: Places 1 <in>", "spots: References 2 of 2"], [], {}),
    ("an extension runs commands of the window, and none that answers for the person", "a.plain", [*START, "run:check.calls", "until:notice: Calls"], ["notice: Calls ran 2 ran ran none refused none true,true,false"], [], {}),
    ("an extension sets how a file is indented", "a.plain", [*START, "run:check.options", "until:notice: Options", "caret:0", "key:tab", "run:workbench.action.files.save", "wait:"], ["notice: Options 8 7 true"], [], {"a.plain": "       teh cat\n  teh é teh\n"}, {}),
    ("a list of fixes goes when the text changes", "a.plain", [*START, "run:editor.action.quickFix", "until:line: Spell it right", "run:editor.action.copyLinesDownAction", "gone:line: Spell it right"], ["host: true"], ["chooser"], {}),
    ("a lamp says that there are fixes, and a press lists them", "a.plain", [*START, "until:lamp: 1 with a fix", "told:lenses", "tree:", "lamp:", "until:line: Spell it right"], ["lamp: 1 with a fix", '"changes_offered_at_cursor":true', "Show Code Actions"], [], {}),
    ("no lamp is there when the settings say so", "a.plain", [*START, "caret:1", "wait:", "wait:"], ["host: true"], ["lamp:"], {}, {"editor.lightbulb.enabled": "off"}),
    ("a word is renamed where the extension says", "a.plain", [*START, "caret:1", "run:editor.action.rename", "until:new name: teh", "type:the", "until:new name: the", "key:enter", "gone:misspelt", "run:workbench.action.files.save"], [], ["new name"], {"a.plain": "the cat\n  the é the\n"}),
    ("a word that can't be renamed says why", "a.plain", [*START, "caret:5", "run:editor.action.rename", "until:Only misspelt words"], [], ["new name"], {"a.plain": "teh cat\n  teh é teh\n"}),
    ("Escape leaves a name as it is", "a.plain", [*START, "caret:1", "run:editor.action.rename", "until:new name: teh", "type:the", "key:escape", "wait:"], ["misspelt"], ["new name"], {"a.plain": "teh cat\n  teh é teh\n"}),
    ("a word is renamed by a command with its new name", "a.plain", [*START, "caret:1", 'with:editor.action.rename {"name": "the"}', "gone:misspelt", "run:workbench.action.files.save"], [], ["refused:", "new name"], {"a.plain": "the cat\n  the é the\n"}),
    ("problems are told as data", "a.plain", [*START, "told:problems", 'until:"line":2,"column":3', 'with:workbench.action.selectTheme {"name": "none"}', "until:refused: There is no theme none."], [], [], {}),
    ("a call says what it takes", "a.plain", [*START, "caret:7", "type:(", "until:call: sit(on, mat) 1", "type:x", "wait:"], ["call: sit(on, mat) 1"], [], {}),
    ("Escape closes what a call says", "a.plain", [*START, "caret:7", "type:(", "until:call: sit", "key:escape", "wait:"], [], ["call: "], {}),
    ("the agent is asked to fix the problem at the caret", "a.plain", [*START, *AGENT, "caret:1", "run:inlineChat.fixDiagnostics", "wait:"], ["Fix the attached problem\n+ a.plain, line 1", "+ Problems in a.plain"], [], {}),
    ("the card of a problem asks for the same", "a.plain", [*START, *AGENT, "hover:1", "until:hover:", "fix-hovered", "wait:"], ["+ Problems in a.plain"], [], {}),
    ("no fix is offered when the settings say so", "a.plain", [*START, *AGENT, "caret:1", "run:inlineChat.fixDiagnostics", "wait:"], [], ["Problems in"], {}, {"inlineChat.fixDiagnostics": False}),
    ("problems are listed", "a.plain", [*START, "run:workbench.actions.view.problems"], ['listed: a.plain 3', 'listed: "teh" is misspelt'], [], {}),
    ("a symbol of the whole folder is found and gone to", "a.plain", [*START, "run:workbench.action.showAllSymbols", "quick:#cat", "until:symbol: cattle Farm • a.plain", "gone:symbol: dog", "pick:0", "wait:", "type:one ", "run:workbench.action.files.save"], [], ["symbol: dog"], {"a.plain": "teh one cat\n  teh é teh\n"}),
    ("a symbol of the file is chosen", "a.plain", [*START, "run:workbench.action.gotoSymbol", "until:line: teh é teh", "pick:1", "wait:", "type:one ", "run:workbench.action.files.save"], [], ["chooser"], {"a.plain": "teh cat\none   teh é teh\n"}),
    ("buttons and words of an extension are in the text, and not in the file", "signs.plain", [*START, "until:buttons: 1 2 uses | Say so", "until:words: 1:8 : cat.", "told:lenses", "caret:3", "type:x", "until:words: 1:4 word: ", "run:workbench.action.files.save"],
        ["buttons: 2 round 1", "words: 1:4 word: .", '"title":"2 uses","command":"', '"text":": cat","about":"An animal"'], ["chooser"], {"signs.plain": "tehx cat\n  teh\n"}, {}, [], {"signs.plain": "teh cat\n  teh\n"}),
    ("a button above a line shows the places it counted", "signs.plain", [*START, "until:buttons: 1 2 uses", "run:codelens.showLensesInCurrentLine", "until:line: 2 uses", "pick:0", "until:spots:"], ["1 of 2 in signs.plain:1"], ["chooser"], {}, {}, [], {"signs.plain": "teh cat\n  teh\n"}),
    ("a button runs its command, and the extension changes its buttons", "signs.plain", [*START, "until:buttons: 1 2 uses", 'with:codelens.showLensesInCurrentLine {"name": "Say so"}', "until:buttons: 2 round 2"], ["notice: Signed teh cat"], ["refused"], {}, {}, [], {"signs.plain": "teh cat\n  teh\n"}),
    ("words have the colours of what they mean, through edits", "meant.plain", [*START, "until:means: 1:5 cat #0000c1", "caret:0", "type:cat_", "until:means: 1:1 cat #0000c2", "until:means: 2:1 dog #0000d1"],
        ["means: 1:9 cat #0000c1"], [], {}, {"editor.semanticTokenColorCustomizations": {"rules": {"animal": "#0000c1", "animal.readonly": "#0000c2", "parameter": "#0000d1"}}}, [], {"meant.plain": "teh cat\ndog\n"}),
    ("TypeScript says which words are parameters and constants", "meant.ts", ["reply:yes", "until:means: 1:12 n #0000d1", "until:means: 2:16 n #0000d1", "until:means: 4:7 most #0000c3"],
        [], [], {}, {"editor.semanticTokenColorCustomizations": {"rules": {"parameter": "#0000d1", "variable.readonly": "#0000c3"}}}, [], {"meant.ts": "function f(n: number) {\n        return n;\n}\nconst most = f(1);\n"}),
    ("words have no colours of their own when the setting says so", "meant.plain", [*START, "wait:", "wait:"], ["host: true"], ["means:"], {}, {"editor.semanticHighlighting.enabled": False}, [], {"meant.plain": "teh cat\ndog\n"}),
    ("no buttons and words when the settings say so", "signs.plain", [*START, "wait:", "wait:"], ["host: true"], ["buttons:", "words:"], {}, {"editor.codeLens": False, "editor.inlayHints.enabled": "off"}, [], {"signs.plain": "teh cat\n  teh\n"}),
    ("words are there only as long as the keys are down", "signs.plain", [*START, "until:buttons: 1 2 uses", "wait:"], ["buttons: 1"], ["words:"], {}, {"editor.inlayHints.enabled": "offUnlessPressed"}, [], {"signs.plain": "teh cat\n  teh\n"}),
    ("the path goes on with the symbol at the caret", "a.plain", [*START, "until:inside: teh cat", "caret:12", "until:inside: teh é"], [], ["chooser"], {}),
    ("what is under the pointer is explained", "a.plain", [*START, "hover:17", "until:at 1:8"], ["hover:"], [], {}),
    ("what is at the caret is explained for a key", "a.plain", [*START, "caret:17", "run:editor.action.showHover", "until:at 1:8"], ["hover:"], [], {}),
    ("suggestions come from the extension", "a.plain", [*START, "caret:7", "type:.", "until:hint: the ", "take-hint:0", "wait:", "run:workbench.action.files.save"], [], [], {"a.plain": "teh cat.the\n  teh é teh\n"}),
    ("another list takes the place of a question", "b.other", ["run:check.keep", "reply:yes", "until:It stays", "run:workbench.action.quickOpen", "until:Kept"], ["notice: Kept undefined"], ["chooser"], {}),
    ("grey text of an extension is taken with Tab, and its command runs", "a.plain", [*START, "caret:7", "type: ghost", "wait:", "tab", "until:Took", "run:workbench.action.files.save"], ["notice: Took ghost town"], [], {"a.plain": "teh cat ghost town\n  teh é teh\n"}),
    ("the next grey text of an extension is taken", "a.plain", [*START, "caret:7", "type: ghost", "wait:", "run:editor.action.inlineSuggest.showNext", "wait:", "tab", "until:Took", "run:workbench.action.files.save"], ["notice: Took ghost story"], [], {"a.plain": "teh cat ghost story\n  teh é teh\n"}),
    ("a snippet that an extension suggests is taken with Tab, which then goes through its gaps", "a.plain", [*START, "caret:7", "type: shade", "wait:", "tab", "type:1", "tab", "type:2", "tab", "type:3", "run:workbench.action.files.save"], [], [], {"a.plain": "teh cat shade(1, 2)3;\n  teh é teh\n"}),
    ("grey text of an extension stays away when the settings say so", "a.plain", [*START, "caret:7", "type: ghost", "wait:", "tab", "run:workbench.action.files.save"], [], ["Took"], {}, {"editor.inlineSuggest.enabled": False}),
    ("a command asks for one, for more and for text", "b.other", ["run:check.ask", "reply:yes", "until:line: green", "pick:1", "until:More colours", "pick:0", "pick:2", "enter:", "until:A long name", "query:abc", "until:Too short", "enter:", "query:abcd", "wait:", "enter:", "until:Got"],
     ["notice: Got green, red,blue, abcd"], ["chooser"], {}),
    ("an extension changes files, open or not", "a.plain", [*START, "run:check.edit", "until:Made"], ["notice: Made true, 🎈"[:-1], "in shut.txt"], [], {"a.plain": "teh cat\n  teh é teh\n", "shut.txt": "é🎈one\n"}),
    ("an account is used only after a yes", "b.other", ["run:check.account", "reply:yes", "until:wants to sign in with Check Accounts", "choose:0", "wait:"], ["host: true"], ["notice"], {}),
    ("an agent uses an extension's tool after a yes", "a.plain", [*START, *AGENT, tools("a b c")], ["text: 3 words", "you allowed it"], [], {}),
    ("a tool that is refused does not run", "a.plain", [*START, *AGENT, tools("a b c")], ["text: error: The user refused this tool.", "refused"], ["3 words"], {}),
    ("a tool that can't get ready says so", "a.plain", [*START, *AGENT, tools("bad")], ["text: error: ", "no such text"], ["you allowed it"], {}),
    ("an agent gets the tool servers of extensions after a yes", "a.plain", [*START, *AGENT, "servers?"], ["text: servers: bloodcode, ", "local", "far"], ["withdrawn", "Left out"], {}),
    ("tool servers of extensions that are refused stay away", "a.plain", [*START, *AGENT, "servers?"], ["text: servers: bloodcode, marks"], ["local", "withdrawn"], {}),
    ("an extension uses another's model after a yes", "a.plain", [*START, "run:check.model", "until:Models:"], ["2 models, 0 of none, 4 tokens, large says hello[look {\"at\":\"hello\"}], Blocked: not that, wait"], [], {}, {}, ["models"]),
    ("a model that is refused hears nothing", "a.plain", [*START, "run:check.model", "until:Models:"], ["NoPermissions: The user refused the use of this language model."], ["hello"], {}, {}, ["models"]),
    ("a chat participant answers, and knows what was said", "a.plain", [*START, "@guide hello", "@guide /loud again"], ["Guide, from the extension BloodCode.check", "Thinking about it", "**small says hello** after 0 turns, nothing kept, given nothing", "**SMALL SAYS AGAIN** after 2 turns, hello kept"], ["Choose an agent"], {}, {}, ["models"]),
    ("a chat participant that is stopped or fails says so", "a.plain", [*START, "@guide bad", "@guide slow", "now:until:Started", "now:run:workbench.action.chat.cancel", "until:Gave up"], ["lost the way", "Slowly", "Stopped"], [], {}, {}, ["models"]),
    ("a chat participant without a model says what it needs", "a.plain", [*START, "@guide hello"], ["needs a language model"], ["Thinking about it"], {}),
    ("without trust in the folder an agent gets no tool", "a.plain", ["reply:no", *AGENT, "names?"], ["text: read_terminal, run_in_terminal, stop_in_terminal, type_in_terminal, window"], ["check_words"], {}),
    ("views are listed, and need no process until one is open", "b.other", ["views:", "wait:"], ["row: 0+Check", "host: false"], ["Fruits", "Rest"], {}),
    ("one group of views is shown alone", "b.other", ["container:check", "until:ask: trust", "reply:yes", "until:row: 2No fruit yet.", "row:Ripen", "until:container: check Check 3*", "until:row: 3Lemon (ripe)*", "until:head: Check: Fruits", "container:debug", "until:container: debug Run and Debug*", "views:", "until:row: 0-Check", "wait:"],
     ["row: 1-Fruits", "container: explorer Explorer\n", "row: 0+Explorer"], [], {}),
    ("views that want to be beside the agent are there", "b.other", ["container:check", "until:ask: trust", "reply:yes", "until:row: 2No fruit yet.", "run:check.beside", "until:container: talk Check Talk right", "container:talk", "until:page: check.talk  shown", "until:beside: Check Talk", "wait:", "run:workbench.action.chat.open", "until:notice: talk unseen", "until:page: check.talk  hidden", "container:talk", "until:page: check.talk  shown", "until:container: talk Check Talk right*", "tree:"], ["container: check Check*", '"Check Talk"', '"Views and More Actions..."'], ["beside-row", "Close { id:"], {}),
    ("a folded view gives its room to the others and keeps its page", "b.other", ["container:check", "until:ask: trust", "reply:yes", "until:row: 2No fruit yet.", "run:check.beside", "until:container: pair Pair right", "container:pair", "until:page: check.up  shown", "until:page: check.down  shown", "beside:Up", "until:page: check.up  asleep", "until:notice: up unseen", "until:page: check.down  shown", "beside:Up", "until:page: check.up  shown", "until:beside-row: 1-Up", "until:beside-row: 1-Down", "wait:"], ["beside: Pair"], ["notice: down unseen"], {}),
    ("a view moves to the side bar and back", "b.other", ["container:check", "until:ask: trust", "reply:yes", "until:row: 2No fruit yet.", "run:check.beside", "until:container: talk Check Talk right", "container:talk", "until:page: check.talk  shown", "run:workbench.action.moveView", "until:line: Check Talk", "query:Check Talk", "enter:", "until:container: talk Check Talk*", "until:head: Check Talk", "until:page: check.talk  shown", 'with:bloodcode.layout.moveView {"id":"talk","to":"agent"}', "until:container: talk Check Talk right*", "until:page: check.talk  shown", "run:workbench.action.resetViewLocations", "wait:"], ["container: talk Check Talk right*"], ["Close { id:"], {}),
    ("an error that an extension does not catch is kept with its name", "a.plain", [*START, "run:check.faults", "run:workbench.action.showOutputChannels", "until:line: Extension Host", "query:Extension Host", "enter:", "until:nobody caught this", "until:in the list of files", "wait:"], ["BloodCode check had an error: Error: nobody caught this", "BloodCode check: Its marks in the list of files do not show. (Decorations.registerDecorationProvider)"], ["onUnexpectedError", "registerTextSearchProvider"], {}),
    ("what an extension draws in the text shows, and moves with it", "signs.plain", [*START, "until:words: 1:8 : cat.", "run:check.draws", "until:words: 1:8    Ann, yesterday.", "until:drawn: 1:1 3 bytes, ground, ink", "told:lenses", "type:xy", "until:drawn: 1:3 3 bytes", "run:check.undraws", "gone:drawn: 1:3"],
        ["whole line, ground", '"text":"Ann, yesterday","about":"**Ann** wrote this"', "words: 1:10    Ann, yesterday."], ["BloodCode does not have", "does not show"], {}, {}, [], {"signs.plain": "teh cat\n  teh\n"}),
    ("colours that the CSS extension finds have a swatch", "c.css", ["reply:yes", "until:swatches: 2"], ["swatches: 2"], ["colours"], {}, {}, [], {"c.css": "a { color: red; background: #00ff00 }\n"}),
    ("extensions know the tabs and close one", "a.plain", [*START, "run:check.tabs", "until:notice: Closed"], ["notice: Tabs a.plain b.other*", "notice: Closed true b.other* a.plain"], [], {}),
    ("a tab with changes is closed once the person says so", "a.plain", [*START, "type:x", "run:check.tabs", "until:ask: close", "reply:no", "until:notice: Closed"], ["notice: Tabs a.plain+ b.other*", "notice: Closed true b.other* a.plain"], [], {}),
    ("what an extension says about a language shows", "a.plain", [*START, "run:check.speaks", "state:languageStatus", "until:notice: Speaks", "until:remarks: {!}", "run:bloodcode.languageStatus.show", "until:line: Checked, all of it", 'until:"severity":"warning"', "enter:", "wait:"], ["notice: Speaks json, Unknown language id: klingon", "notice: Counted", "remarks: {!} Editor Language Status: Checked, all of it"], [], {}),
    ("an extension copies, moves and deletes files", "a.plain", [*START, "run:check.moves", "until:notice: Moves"], ["notice: Moves there gone gone kept"], [], {}),
    ("a list with branches", "b.other", ["views:", "row:Check", "until:ask: trust", "reply:yes", "until:row: 2No fruit yet.", "row:Ripen", "until:row: 3Lemon (ripe)*", "row:Sour", "until:Too sour", "row:Grape", "until:notice: Picked Grape by row", "row-menu:Grape", "until:line: Pick", "pick:0", "until:notice: Picked Grape\n", "row-menu:Fruits", "until:line: Tree"],
     ["row: 1-Fruits (3)...", "row: 2Two kinds", "row: 2-Berries", "row: 3Grape (ripe)*..."], ["Rest"], {}),
    ("an agent's command stays out of an extension's terminal", "b.other", ["run:check.held", "reply:yes", "until:Held", *AGENT, "print at-$HELD-end"], ["at--end", "you allowed it"], ["at-yes-end"], {}),
    ("an agent gets a terminal of its own when only extensions have some", "b.other", ["run:check.alone", "reply:yes", "until:Held", *AGENT, "print at-$HELD-end"], ["at--end", "you allowed it"], ["at-yes-end"], {}),
    ("an extension draws a terminal itself", "b.other", ["run:check.drawn", "reply:yes", "until:drawn is open, true", "keys:héllo", "until:HÉLLO", "keys:small", "until:drawn drawn 30x5", "keys:size", "until:size 30x5", "keys:name other", "until:drawn other "], ["terminal: other"], ["trouble: T"], {}),
    ("a terminal that an extension draws ends with its code", "b.other", ["run:check.drawn", "reply:yes", "until:drawn is open", "keys:end 4", "until:exit code: 4"], ['The terminal process "drawn" terminated with exit code: 4.'], ["terminal: drawn"], {}),
    ("drawn terminals share a place, and hear that they are closed", "b.other", ["run:check.drawnTwo", "reply:yes", "until:FROM OUTSIDE", "until:in a split", "run:workbench.action.terminal.kill", "until:Closed first null 3 false; first"], ["FROM OUTSIDE"], ["terminal: first"], {}),
    ("fixes after a command in the terminal come from the program and from extensions", "b.other", ["run:check.links", "reply:yes", "keys:git stauts", "until:fix: Run: git status", "run:workbench.action.terminal.showQuickFixes", "until:line: Run: git status", "enter:", "until:not a git repository", "gone:fix:",
        "keys:frob() { print -l one 'no frob for cats'; return 3 }", "keys:frob é", "until:fix: Say it", "run:workbench.action.terminal.showQuickFixes", "until:line: Run: echo é", "enter:", "until:é cats 2 mended",
        "keys:frob b", "until:fix: Say it", "run:workbench.action.terminal.showQuickFixes", "until:line: Open: https://example.com/frob", "query:Say it", "enter:", "until:undone: fixed by command", "keys:npm() { print 'npm error Unknown command'; print; print 'Did you mean this?'; print '  npm install # Install a package'; print 'To see a list, run:'; print '  npm help'; return 1 }", "keys:npm isntall", "until:fix: Run: npm install", "state:terminalFixes", "tree:", "wait:"],
        ['"command":"npm install"', "Show Terminal Quick Fixes"], ["hidden", "trouble: T"], {}),
    ("links in the terminal open files, and extensions find some", "b.other", ["run:check.links", "reply:yes", "keys:echo see ./a.plain:2:3 and é T-12 too", "over:T-12 too", "until:link: Ticket T-12", "click:T-12 too", "until:ticket T-12", "click:./a.plain:2:3 and", "until:inside: teh é teh"], ["ticket T-12"], ["trouble: T"], {}),
    ("an extension brings a terminal profile", "b.other", ["run:workbench.action.terminal.newWithProfile", "until:line: Check Profile", "query:check", "enter:", "until:ask: trust", "reply:yes", "until:line: Check Profile", "query:check", "enter:", "until:by profile is open", "keys:here", "until:HERE"], ["terminal: by profile"], ["trouble: T"], {}),
    ("an agent can't start a task that an extension runs itself", "b.other", ["reply:no", "run:check.drawn", "reply:yes", "until:drawn is open", 'with:workbench.action.terminal.newWithProfile {"profileName": "lost"}', "run:workbench.action.tasks.runTask", "query:drawn", "enter:", "until:line: drawn: fine", "escape:", 'call:{"action":"run","id":"bloodcode.tasks.run","args":{"name":"drawn: fine"}}', "card:", "state:tasks", "wait:"], ["refused: There is no profile lost. There are:", "Check Profile", '"label":"drawn: fine"', "card: none"], ["All is well"], {}),
    ("an extension runs a task itself", "b.other", ["run:workbench.action.tasks.runTask", "reply:yes", "query:drawn", "enter:", "until:line: drawn: fine", "query:plain end", "enter:", "until:task terminal: drawn: plain end ended", "run:workbench.action.tasks.runTask", "query:drawn", "enter:", "until:line: drawn: fine", "query:fine", "enter:", "until:task terminal: drawn: fine ended", "until:The task is done"], ["All is well"], ["exit code"], {}),
    ("a task that an extension makes and runs has an exit code", "b.other", ["run:check.drawnTask", "reply:yes", "until:My task: 2", "until:The task ended with the exit code 2"], ["a.plain:1:2 Drawn badly"], [], {}),
    ("an extension can't open terminals without end", "b.other", ["run:check.many", "reply:yes", "until:Many"], ["terminal: shell 31 of many"], ["shell 32 of many"], {}),
    ("a command that fails says why", "b.other", ["run:check.fail", "reply:yes", "until:This one fails"], ["trouble: check.fail: This one fails"], [], {}),
    ("an extension opens terminals, and follows what runs there", "b.other", ["run:check.shell", "reply:yes", "until:| "], ["notice: print $CHECK_ALL $CHECK_ONE; (exit 3) said é1two | 3 4 | mine true true undefined | zsh 2"], [], {}),
    ("a theme from the settings needs no process", "b.other", ["wait:"], ["theme: Check Dark", "host: false"], [], {}, {"workbench.colorTheme": "Check Dark"}),
    ("a theme outside of its extension is refused", "b.other", ["wait:"], ["trouble: The theme Outside"], ["theme: "], {}, {"workbench.colorTheme": "Outside"}),
    ("an extension changes settings", "a.plain", [*START, "run:check.settings", "until:The word is", "until:cat"], ["notice: The word is cat, There is no place for settings.", '"cat" is misspelt', "theme: Check Dark"], ['"teh" is misspelt'],
     {".vscode/settings.json": '{\n    "check.word": "cat",\n    "workbench.colorTheme": "Check Dark"\n}'}),
    ("a debugger stops, steps and shows what there is", "a.plain", ["reply:no", "caret:9", "run:editor.debug.action.toggleBreakpoint", "run:workbench.action.debug.start", "reply:yes", "until:row: 3text (teh é teh)", "until:row: 3line 2 (a.plain:2)*", "row:Later", "until:row: 31 (teh cat)",
        "run:workbench.debug.panel.action.evaluate", "query:x", "enter:", "until:row: 2x at 2", "run:workbench.debug.panel.action.evaluate", "query:bad", "enter:", "until:row: 2No such thing", "row:Step Over", "gone:row: 1Step Over", "wait:"],
        ["row: 2read teh cat", "row: 2read teh é teh", "row: 1Debug this file", "row: 2a.plain:2"], ["row: 1Pause", "trouble: The"], {}),
    ("an agent debugs, and reads what there is", "a.plain", ["reply:no", 'agent:bloodcode.debug.setBreakpoint {"path":"a.plain","line":2}', "agent:workbench.action.debug.start {}", "run:workbench.action.debug.start", "reply:yes", "state:debug", 'until:"name":"text","value":"  teh é teh"', 'until:"state":"stopped"',
        'agent:workbench.debug.panel.action.evaluate {"expression":"x"}', 'until:"x at 2"', 'agent:bloodcode.debug.removeBreakpoint {"path":"a.plain","line":2}', 'until:"breakpoints":[]', "agent:workbench.debug.panel.action.evaluate {", "wait:"],
        ['"name":"line 2"', '"line":2,"shown":true', '"output":["read teh cat"', "agent: There is no such command.", "agent: These arguments can't be read."], ["trouble: T"], {}),
    ("an agent reads how tasks went, and ends one", "b.other", ["reply:no", "run:workbench.action.tasks.runTask", "reply:yes", "query:fails", "enter:", "state:tasks", 'until:{"label":"fails","succeeded":false,"exit_code":3',
        *task("watch"), 'until:{"label":"watch","state":"watching"}', 'agent:workbench.action.tasks.terminate {"name":"watch"}', 'until:"running":[]', 'agent:workbench.action.tasks.terminate {"name":"watch"}', "wait:"], ['{"label":"prepare","type":"', "agent: No task of that name is running."], [], {}, {}, [], TASKS),
    ("an agent reads what tests found", "a.plain", [*START, "run:check.tests", "state:tests", 'until:"name":"a bad one"', "run:testing.runAll", 'until:"name":"a bad one","path":"/', 'until:"expected":"meow"', "wait:"],
        ['"state":"passed","milliseconds":12', '"state":"failed"', '"running":false'], [], {"a.plain": TESTED}, {}, [], {"a.plain": TESTED}),
    ("an agent shows a discussion, and begins an answer that the person sends", "a.plain", [*START, "run:check.talk", "state:comments", 'until:"text":"Is this a cat?"', 'agent:bloodcode.comments.answer {"owner":0,"handle":0,"text":"A lion"}', "until:query: A lion", 'agent:bloodcode.comments.answer {"owner":0,"handle":0,"text":"No"}', "enter:", 'until:"by":"Me","about":"","day":"1970-01-01","text":"A lion"',
        'agent:bloodcode.comments.show {"owner":0,"handle":77}', "wait:"], ['"line":2', "agent: The person is writing something.", "agent: There is no such discussion."], ['"text":"No"'], {}),
    ("an agent asks for a task, and the card shows all that runs", "a.plain", [*START, 'call:{"action":"run","id":"bloodcode.tasks.run","args":{"name":"all"}}', "card:", "allow-card:", "state:tasks", 'until:{"label":"check","succeeded":true', "card:", "wait:"],
        ["card: # prepare\necho one > ready.txt\n# check\ncat ready.txt && cat found.txt\n", "card: none"], ["trouble: T"], {"ready.txt": "one\n"}, {}, [], TASKS),
    ("an agent can't ask for a task that an extension fills in", "a.plain", [*START, 'agent:bloodcode.tasks.run {"name":"mine"}', "card:", 'call:{"action":"run","id":"bloodcode.tasks.run","args":{"name":"mine"}}', "card:", "state:tasks", "wait:"],
        ["card: none", '"running":[],"ended":[]'], ["card: #", "An extension runs this"], {}, {}, [], TASKS),
    ("nothing runs for an agent before a yes, or when it is different by then", "a.plain", [*START, 'call:{"action":"run","id":"bloodcode.tasks.run","args":{"name":"place"}}', "card:", "caret:9", "allow-card:", "wait:", "wait:", 'agent:bloodcode.tasks.run {"name":"prepare"}', "state:tasks", "wait:"],
        ["card: # place\necho ${relativeFile}:${lineNumber} > ready.txt\n${relativeFile} = a.plain\n${lineNumber} = 1\n", "agent: The user has to allow this first.", '"running":[],"ended":[]'], ["Running the task"], {"ready.txt": None}, {}, [], TASKS),
    ("an agent asks for a program in the debugger, and its card shows the task before it", "a.plain", [*START, 'call:{"action":"run","id":"bloodcode.debug.start","args":{"name":"Two"}}', "card:", 'call:{"action":"run","id":"bloodcode.debug.start","args":{"name":"One"}}', "card:", "allow-card:", "until:row: 1Start One", "until:inside: ", "wait:"],
        ["card: none", '"program": "${workspaceFolder}/a.plain"', "First this task runs:\n# prepare\necho one > ready.txt\n"], ["trouble: T"], {"ready.txt": "one\n"}, {}, [], {**TASKS, ".vscode/launch.json": '{"configurations": [{"type": "check", "request": "launch", "name": "One", "program": "${workspaceFolder}/a.plain", "terminal": true, "preLaunchTask": "prepare"}, {"type": "check", "request": "launch", "name": "Two", "program": "${file}"}]}'}),
    ("an agent asks for a cell of a notebook", "a.book", ["reply:yes", "state:notebooks", 'until:"text":"two\\nthree"', 'call:{"action":"run","id":"bloodcode.notebooks.runCells","args":{"path":"a.book","cells":[2]}}', "card:", "run:notebook.execute", "until:line: First", "pick:0", "until:It went wrong", "key:escape", "wait:", 'call:{"action":"run","id":"bloodcode.notebooks.runCells","args":{"path":"a.book","cells":[2]}}', "card:", "allow-card:", "wait:", "wait:"],
        ["card: none", "card: First runs this:\n# Cell 3\ntwo\nthree\n", 'cell: python [5] good "two'], [], {}, {}, [], {"a.book": "# Words\none\ntwo|three\npicture\nfail\n"}),
    ("an agent reads the cells of a notebook", "a.book", ["reply:yes", "state:notebooks", 'until:"text":"two\\nthree"', "run:notebook.execute", "until:line: First", "pick:0", 'until:"kernel":"First', "until:It went wrong", "wait:"],
        ['"state":"failed"', '"state":"succeeded"'], [], {}, {}, [], {"a.book": "# Words\none\ntwo|three\npicture\nfail\n"}),
    # The new run has the next number. The moment without a run is too short to wait for.
    ("restart runs the same file, whichever is in front", "a.plain", ["reply:no", "caret:9", "run:editor.debug.action.toggleBreakpoint", "run:workbench.action.debug.start", "reply:yes", "until:row: 3line 2 (a.plain:2)*", "open:b.other", "state:debug", 'until:"session":1,', "run:workbench.action.debug.restart", 'until:"session":2,', "until:row: 3line 2 (a.plain:2)*", "wait:"],
        ["row: 1Step Over", "row: 2read teh cat"], ["trouble: N", "trouble: T"], {}),
    ("a breakpoint moves along with the text, and goes", "a.plain", [*START, "caret:9", "run:editor.debug.action.toggleBreakpoint", "caret:0", "type:x\n", "views:", "row:Run and Debug", "until:row: 2a.plain:3", "caret:12", "run:editor.debug.action.toggleBreakpoint", "gone:row: 2a.plain:3", "wait:"], ["row: 1Debug this file"], ["Breakpoints"], {}),
    ("launch.json is read, also for a command, and a program can want the terminal", "b.other", ["reply:no", "run:workbench.action.debug.start", "reply:yes", "until:The debugger: No program here.", "run:check.debug", "until:in the terminal: true", "until:notice: Started: true", "until:row: 1Start Second", "wait:"],
        ["row: 1Start First", "row: 2read teh cat"], ["row: 1Stop"], {}, {}, [], LAUNCH),
    ("an extension comes from the store, with the one it brings along", "b.other", ["run:workbench.extensions.action.installExtensions", "query:nice", "query:nice look", "until:line: The broken", "pick:0", 'until:notice: Do you trust the publisher "shop"?', "choose:0", "until:installed.", "run:workbench.action.selectTheme", "until:line: more"], ["trouble: Shop.look 1.0.0, Shop.more 1.0.0 are installed.", "line: look", "host: false"], [], {}),
    ("a damaged download is not installed", "b.other", ["run:workbench.extensions.action.installExtensions", "query:nice look", "until:line: The broken", "pick:1", 'until:notice: Do you trust the publisher "shop"?', "choose:0", "until:not the file"], ["trouble: Shop.broken was not installed: The download is not the file that the store has."], ["is installed"], {}),
    ("a store without an answer says so", "b.other", ["run:workbench.extensions.action.installExtensions", "query:other", "until:Nothing was found"], ["404"], ["line: "], {}),
    ("an update is found, waits for the person, and then for a restart", "a.plain", [*START, *IN_STORE("fresh"), "run:workbench.extensions.action.checkForUpdates", "until:1 extension has an update.", "row:Update All", "until:notice: Restart the extensions to use Shop.fresh 1.1.0.", "until:row: 0Restart Extensions", "state:extensions", "until:\"waitsForRestart\":true",
        "until:is misspelt", "row:Restart Extensions", "gone:Restart Extensions", 'until:"id":"Shop.fresh","title":"fresh","version":"1.1.0","state":"on","update":null,"waitsForRestart":false', "until:is misspelt", "wait:"], ["host: true"], ["row: 1Update All"], {}),
    ("an update that is some days old comes by itself", "b.other", [*IN_STORE("ripe"), "run:workbench.extensions.action.checkForUpdates", "state:extensions", 'until:"id":"Shop.ripe","title":"ripe","version":"1.1.0"', "wait:"], ["trouble: 1 extension has an update."], ["row: 1Update All"], {}),
    ("an update that is another extension is none", "b.other", [*IN_STORE("swap"), "run:workbench.extensions.action.checkForUpdates", "until:All extensions are up to date.", "state:extensions", 'until:"id":"Shop.swap","title":"swap","version":"1.0.0"', "wait:"], ["trouble: All extensions are up to date."], ["Shop.fresh"], {}),
    ("an update whose package has another version is not installed", "b.other", [*IN_STORE("lies"), "run:workbench.extensions.action.checkForUpdates", "until:1 extension has an update.", "row:Update All", "until:was not updated", "wait:"], ["trouble: Shop.lies was not updated: The store sent version 9.9.9 instead of 1.1.0."], [], {}),
    ("an update is the version that was shown, or none", "b.other", [*IN_STORE("sink"), "run:workbench.extensions.action.checkForUpdates", "until:1 extension has an update.", "row:Update All", "until:was not updated", "wait:"], ["trouble: Shop.sink was not updated: Open VSX no longer has the version that was shown. Look for updates again."], [], {}),
    ("an update that brings code waits for the person", "b.other", [*IN_STORE("coded"), "run:workbench.extensions.action.checkForUpdates", "until:1 extension has an update.", "query-store:", "until:row: 0-Installed", "store:down", "store:down", "wait:"], ["row: 1Update All", "row: 1coded (1.0.0 \u2192 1.1.0)", "row: 1BloodCode check (1.0.0)*"], ["Updating"], {}),
    ("another version than the page shows is asked about", "b.other", ["run:workbench.view.extensions", "query-store:gone", "until:row: 1Shop gone", "row:Shop gone", "until:leaf: Shop gone 1.0.0", "leaf:install", 'until:notice: Do you trust the publisher "shop"?', "until:Shop.gone 9.9.9 is theirs", "wait:"], [], ["is installed"], {}),
    ("another version than the page shows is asked about when its publisher is trusted", "b.other", [*IN_STORE("calm"), "query-store:moved", "until:row: 1Shop moved", "row:Shop moved", "until:leaf: Shop moved 1.0.0", "leaf:install", "until:notice: Open VSX has Shop.moved 9.9.9 for this computer, and not 1.0.0, which you saw.", "choose:0", "until:Shop.moved 9.9.9 is installed."], ["row: 1moved (9.9.9)"], [], {}),
    ("the version on the page is installed when there is a newer one by now", "b.other", [*IN_STORE("still"), "query-store:keeps", "until:row: 1Shop keeps", "row:Shop keeps", "until:leaf: Shop keeps 1.0.0", "leaf:install", "until:Shop.keeps 1.0.0 is installed."], [], ["9.9.9"], {}),
    ("what an update brings along is asked about", "b.other", [*IN_STORE("brings"), "run:workbench.extensions.action.checkForUpdates", "until:1 extension has an update.", "query-store:", "until:row: 1Update All", "row:Update All", "until:notice: Shop.brings 1.1.0 brings along Shop.more 1.0.0, which you don't have.",
        "until:Updated: Shop.brings 1.1.0", "gone:row: 1The more", "gone:row: 1more", "choose:0", "until:Shop.more 1.0.0 is installed."], ["row: 1more"], [], {}),
    ("what comes along with an update that nobody asked for is asked about, too", "b.other", [*IN_STORE("quiet"), "run:workbench.extensions.action.checkForUpdates", "until:notice: Shop.quiet 1.1.0 brings along Shop.more 1.0.0, which you don't have.", "query-store:", "until:row: 1quiet (1.1.0)", "wait:"], [], ["row: 1more", "Shop.more 1.0.0 is installed"], {}),
    ("the Extensions view finds what is here and in the store", "a.plain", [*START, "run:workbench.view.extensions", "until:row: 0-Installed", "query-store:check", "gone:Searching", "until:row: 0Open VSX", "query-store:nice look", "until:row: 1The look", "gone:row: 0-Installed", "store:down", "store:take", "until:leaf: The look", "leaf:install", 'until:notice: Do you trust the publisher "shop"?', "choose:0", "until:Shop.look 1.0.0", "query-store:@installed look", "until:row: 1look (1.0.0)", "tree:"],
        ["row: 0Installed", '"look, 1.0.0"', '"Shop"', '"Search Extensions in Open VSX"'], ["row: 1The broken", "row: 0Open VSX"], {}),
    ("an extension of the store has a page, before it is installed and after", "b.other", ["run:workbench.view.extensions", "query-store:nice look", "until:row: 1The look", "row:The look", "until:leaf: The look 1.0.0 details [Install, Install Specific Version...]", "until:The last line.", "until:License: MIT", "state:extensions", 'until:"page":{"id":"Shop.look","part":"details","text":"The look 1.0.0', "tree:", "leaf:end", "tree:",
        "leaf:next", "until:features [Install, Install Specific Version...]", "until:Look at night", "leaf:next", "until:changes [Install, Install Specific Version...]", "until:Darker", "leaf:install", 'until:notice: Do you trust the publisher "shop"?', "choose:0", "until:Shop.look 1.0.0", "until:[Turn off, Turn off in this folder, Install Specific Version..., Remove]", "until:No Changelog available.", "leaf:off", "until:[Turn on, Install Specific Version..., Remove]", "leaf:back", "until:features [Turn on", "until:/ look"],
        ['"Install"', '"Details"', '"Features"', '"Changelog"', '"Extension: The look"', ' 0 "The last line."', "1234 downloads"], ["trouble: The store"], {}),
    ("a version is chosen and stays, and its publisher is asked about", "b.other", ["run:workbench.view.extensions", "query-store:many", "until:row: 1So many", "row:So many", "until:leaf: So many 1.1.0", "leaf:install",
        'until:notice: Do you trust the publishers "shop", "else"? An extension can do all', "choose:1", "gone:notice: Do you trust", "leaf:version", "until:line: 1.2.0 (2026-02-05 10:00 (pre-release))", "until:line: 1.0.0", "pick:2",
        'until:notice: Do you trust the publisher "shop"? An extension can do all', "choose:0", "until:Shop.many 1.0.0 is installed.", "until:leaf: many 1.0.0 details [Update to 1.1.0, Turn off", "until:stays at this version",
        "run:workbench.extensions.action.checkForUpdates", "until:1 extension has an update.", "row:Update All", "until:stays at the version that you chose", "row-menu:many", "until:line: Auto Update (off)", "shut:", "leaf:version", "until:line: 1.0.0", "pick:0", "until:leaf: many 1.2.0", "until:pre-release", "gone:stays at this version", "query-store:@installed many", "until:row: 1many", "row-menu:many", "until:line: Auto Update (on)", "until:line: Install Specific Version... (1.2.0)", "wait:"], [], ["row: 1Update All"], {}),
    ("an agent can ask for one version, and the person is asked about its publisher", "b.other", ['with:workbench.extensions.installExtension {"id": "Shop.many@1.0.0"}', "until:Open VSX has verified that the name shop belongs", 'with:workbench.extensions.installExtension {"id": "Shop.many@x"}', "until:This is not a version", "choose:0", "until:Shop.many 1.0.0 is installed.", "wait:"], ["trouble: Shop.many 1.0.0 is installed."], [], {}),
    ("an agent shows the page of an extension, and can't make up a name", "a.plain", [*START, 'with:extension.open {"id": "bloodcode.CHECK", "part": "features"}', "until:leaf: BloodCode check 1.0.0 features", "until:/ Commands", 'with:extension.open {"id": "nobody.secret"}', 'with:extension.open {"id": "bloodcode.check", "part": "x"}', "run:workbench.action.closeActiveEditor", "gone:leaf: ", "run:workbench.action.reopenClosedEditor", "until:leaf: BloodCode check", "run:workbench.action.closeActiveEditor", "gone:leaf: ", "run:workbench.action.navigateBack", "until:leaf: BloodCode check"],
        ["refused: It is not installed, and not among what a search found.", "refused: The parts of a page are"], [], {}),
    ("a file with an extension says which one it is", "b.other", ["open:../check.vsix", "until:ask: install BloodCode.check 1.0.0", "reply:yes", "until:BloodCode.check 1.0.0 is installed.", "open:../none.vsix", "until:could not be read", "wait:"], [], [], {}),
    ("an extension is removed", "a.plain", [*START, "run:workbench.extensions.action.showInstalledExtensions", "until:line: ", "pick:0", "until:line: Remove", "query:Remove", "pick:0"], ["is removed", "host: false"], ["misspelt"], {}),
    ("an extension is turned off in a folder, and on again", "a.plain", [*START, "run:workbench.extensions.action.showInstalledExtensions", "until:line: ", "pick:0", "until:line: Turn off in this folder", "pick:1", "until:is off in this folder.", "gone:misspelt",
        "run:workbench.extensions.action.showInstalledExtensions", "until:line: ", "pick:0", "until:line: Turn on", "pick:0", "until:is misspelt"], ["trouble: ", "host: true"], ["Turn off"], {}),
    ("a page opens beside the file, talks and closes", "a.plain", [*START, "run:check.page", "until:page: Page shown", 'page:{"n":21}', "until:page: Page 21 shown", 'until:"twice":42', "page:command:check.fruit?%5B%22Lime%22%5D", "until:Picked Lime", "page:https://example.com/", "until:ask: https://example.com/", "reply:no", "page:w", "until:The page is closed"],
     ["Close { id:", "tab: a.plain"], ["page: "], {"a.plain": "teh cat\n  teh é teh\n"}),
    ("a build runs what it needs, one after the other, and finds problems", "a.plain", ["run:workbench.action.tasks.build", "until:ask: trust", "reply:yes", "until:problem: other.plain:1:1 Odder", "until:problem: a.plain:2:3 Odd", "until:terminal: check ended", "gone:task: "], [], [], {"ready.txt": "one\n"}, {}, [], TASKS),
    ("a task does not start after one that failed", "b.other", ["reply:no", *task("after"), "reply:yes", *task("after"), "until:after did not start, because fails failed", "wait:"], ["task terminal: fails ended"], [], {}, {}, [], TASKS),
    ("a task asks for what it needs", "b.other", ["run:workbench.action.tasks.runTask", "reply:yes", "query:greet", "enter:", "until:chooser: greet", "query:you", "enter:", "until:line: Second", "pick:1", "until:task terminal: greet ended"], [], [], {"ready.txt": "you-b c\n"}, {}, [], TASKS),
    ("a task that starts with the folder asks first", "b.other", ["run:workbench.action.tasks.runTask", "reply:yes", "until:notice: This folder has tasks", "wait:", "choose:0", "until:task terminal: first ended"], [], ["notice: This folder"], {"ready.txt": "first\n"}, {}, [], OPENING),
    ("a task does not start with the folder after a no", "b.other", ["run:workbench.action.tasks.runTask", "reply:yes", "until:notice: This folder has tasks", "choose:1", "wait:", "wait:"], [], ["notice: This folder", "task terminal"], {}, {"task.allowAutomaticTasks": "on"}, [], OPENING),
    ("a task asks for a password in a hidden field", "b.other", ["run:workbench.action.tasks.build", "until:ask: trust", "reply:yes", "until:chooser: lock", "hush:open", "enter:", "until:task terminal: lock ended"], [], ["line: open"], {"ready.txt": "open\n"}, {}, [],
     {".vscode/tasks.json": '{"version": "2.0.0", "tasks": [{"label": "lock", "command": "echo $KEY > ready.txt", "options": {"env": {"KEY": "${input:key}"}}, "group": {"kind": "build", "isDefault": true}}], "inputs": [{"id": "key", "type": "promptString", "password": true}]}'}),
    ("a task that watches starts over, and can be ended", "b.other", ["run:workbench.action.tasks.runTask", "reply:yes", "query:go on", "enter:", "until:task terminal: go on ended", "gone:problem: a.plain:1:1 Bad", "until:task: watch rests", "run:workbench.action.tasks.terminate", "until:The task watch was ended", "gone:task: "], [], ["task terminal: watch"], {}, {}, [], TASKS),
    ("a task that needs itself, or an extension, says so", "a.plain", ["run:workbench.action.tasks.runTask", "reply:yes", "query:round", "enter:", "until:The task round needs itself", *task("script"), "until:No extension that is turned on knows how to run script", *task("place"), "until:task terminal: place ended"], [], [], {"ready.txt": "a.plain:1\n"}, {}, [], TASKS),
    ("the tasks of an extension run, and those that need them", "b.other", ["run:workbench.action.tasks.runTask", "reply:yes", "query:count", "enter:", "until:line: count: lines", "query:words", "enter:", "until:task terminal: count: words ended", *task("mine"), "until:task terminal: mine ended", *task("none"), "until:No extension could say how to run none", *task("chain"), "until:task terminal: count: words ended", "gone:task: "], [], [], {"ready.txt": "words\n"}, {}, [], TASKS),
    ("tests of extensions are listed, and a command gives a value", "b.other", ["run:workbench.action.tasks.test", "reply:yes", "until:line: count: lines", "enter:", "until:task terminal: count: lines ended", *task("named"), "until:task terminal: named ended"], [], ["line: count: words"], {"ready.txt": "plain one name\n"}, {}, [], TASKS),
    ("an extension runs tasks, and hears how they go", "b.other", ["reply:no", "run:check.run", "reply:yes", "until:notice: Tasks: own, ended 3; true", "until:task terminal: prepare ended"], [], ["Workspace: "], {"ready.txt": "one\n"}, {}, [], TASKS),
    ("values stand beside the lines that have run, and go when the program ends", "a.plain", ["reply:no", "caret:12", "run:editor.debug.action.toggleBreakpoint", "run:workbench.action.debug.start", "reply:yes", "until:value: 2 text = ", "views:", "run:workbench.action.debug.stop", "gone:value: 2", "wait:"],
        [], ["value: 1", "value: 3", "trouble: T"], {}, {"debug.inlineValues": "on"}, [], {"a.plain": "one two\n  text more\ntext\n"}),
    ("the debugger's view stays away when the settings say so", "a.plain", ["reply:no", "caret:12", "run:editor.debug.action.toggleBreakpoint", "run:workbench.action.debug.start", "reply:yes", "until:inside: ", "state:debug", 'until:"state":"stopped"', "wait:"], [], ["row: 1Continue", "value: 2"], {}, {"debug.openDebug": "neverOpen"}, [], {"a.plain": "one two\n  text more\ntext\n"}),
    ("the debugger's view comes when the program stops", "a.plain", ["reply:no", "caret:12", "run:editor.debug.action.toggleBreakpoint", "run:workbench.action.debug.start", "reply:yes", "until:row: 1Continue", "wait:"], ["row: 1Continue"], ["value: 2"], {}, {"debug.openDebug": "openOnDebugBreak"}, [], {"a.plain": "one two\n  text more\ntext\n"}),
    ("a breakpoint has a condition, and the pointer shows a value", "a.plain", ["reply:no", "caret:9", "run:editor.debug.action.conditionalBreakpoint", "query:x > 1", "enter:", "run:editor.debug.action.editBreakpoint", "until:line: Log message", "pick:1", "query:5", "enter:", "run:workbench.action.debug.start", "reply:yes", "until:row: 3line 2 (a.plain:2)*", "hover:11", "until:hover:", "until:teh at 2", "wait:"],
        ["row: 2a.plain:2 (x > 1)"], ["trouble: T"], {}),
    ("a compound starts two programs, and ends them together", "a.plain", ["reply:no", "run:workbench.action.debug.selectandstart", "until:line: Both", "query:Both", "enter:", "reply:yes", "until:row: 2Two", "until:row: 3line 1 (b.other:1)*", "until:row: 3line 1 (a.plain:1)", "run:workbench.action.debug.stop", "gone:row: 1Stop", "until:row: 1Start Both", "wait:"], [], ["trouble: T"], {}, {}, [], {".vscode/launch.json": '{"configurations": [{"type": "check", "request": "launch", "name": "One", "program": "${workspaceFolder}/a.plain", "stay": true}, {"type": "check", "request": "launch", "name": "Two", "program": "${workspaceFolder}/b.other", "stay": true}], "compounds": [{"name": "Both", "configurations": ["One", "Two"], "stopAll": true}]}'}),
    ("a task runs before the debugger, and one after it", "a.plain", ["run:workbench.action.debug.start", "reply:yes", "until:line: Debug anyway", "query:", "enter:", "until:row: 2read", "until:task terminal: prepare ended"], ["inside: teh cat"], [], {"ready.txt": "one\n"}, {}, [], {**TASKS, ".vscode/launch.json": '{"configurations": [{"type": "check", "request": "launch", "name": "One", "program": "${workspaceFolder}/a.plain", "preLaunchTask": "fails", "postDebugTask": "prepare"}]}'}),
    ("a view of HTML fills its place in the side bar", "b.other", ["views:", "row:Explorer", "until:ask: trust", "reply:yes", "until:page: check.side Beside nothing shown", "until:row: 1-Beside nothing", 'page:{"n":21}', 'until:"twice":42', 'page:state:{"n":7}', "row:Beside nothing", "until:page: check.side Beside nothing asleep", "row:Beside nothing", "until:page: check.side Beside nothing shown", "side:", "until:page: check.side Beside nothing hidden", "views:", "until:page: check.side Beside nothing shown", "row:Explorer", "until:page: check.side Beside nothing asleep"], ["Close { id:", "row: 0+Explorer"], [], {}),
    ("what is written for a discussion is never lost", "a.plain", [*START, "run:check.talk", "views:", "until:row: 0+Comments", "row:Comments", "until:row: 2Is this a cat?", "row:Reply...", "until:chooser: a.plain:2", "query:A bird", "shut:", "row:Reply...", "until:query: A bird",
        "run:check.talk.mute", "until:No way", "enter:", "until:has no command for that", "until:query: A bird", "run:check.talk.two", "until:Two ways", "enter:", "until:line: Answer later", "shut:", "until:query: A bird", "enter:", "until:line: Answer later", "pick:1", "until:row: 2Later: A bird",
        "row:Reply...", "until:chooser: a.plain:2", "query:A fish", "run:check.talk.gone", "until:notice: Gone", "enter:", "until:is gone. Your next", "wait:"], [], [], {}),
    ("a discussion is read, answered, changed and settled", "a.plain", [*START, "run:check.talk", "views:", "until:row: 0+Comments", "row:Comments", "until:row: 2Is this a cat?", "until:row: 2+1 2", "row:Reply...", "until:chooser: a.plain:2", "query:A dog", "enter:", "until:row: 2A dog", "row-menu:Me", "until:line: Change this", "pick:0", "until:chooser: a.plain:2", "query:Two dogs", "enter:", "until:row: 2Two dogs", "row-menu:a.plain:2", "until:line: Settle this", "pick:0", "until:Resolved"], ["row: 2Ada", "note: 2"], ["row: 2A dog"], {}),
    ("tests are found, run, looked at and mended", "a.plain", [*START, "run:check.tests", "views:", "until:row: 0+Testing", "row:Testing", "until:row: 1+Animals", "run:testing.runAll", "until:1 of 2 tests failed", "row:Animals", "until:row: 2a good one (passed, 12 ms)", "until:row: 3Expected: meow", "row:Expected: meow", "run:testing.showMostRecentOutput", "until:text: Run good", "row:a bad one", "row-menu:a bad one", "until:line: Name this test", "pick:3", "until:notice: bad of group", "run:testing.refreshTests", "until:row: 1a late one", "row-menu:a bad one", "until:line: Debug", "pick:1", "until:1 test passed"], ["test: 1 TestLook.Good", "test: 3 TestLook.Good"], [], {"a.plain": TESTED}, {}, [], {"a.plain": TESTED}),
    ("a notebook is read, run and saved", "a.book", ["reply:yes", "until:book: check-book 5 cells, no kernel", "run:notebook.execute", "until:line: First", "pick:0", "until:First read two", "until:result: picture 2x3", "until:It went wrong", "run:notebook.cell.delete", "until:4 cells", "run:workbench.action.files.save", "gone:, changed"], [], [], {"a.book": "one\ntwo|three\npicture\nfail\n"}, {}, [], {"a.book": "# Words\none\ntwo|three\npicture\nfail\n"}),
    ("the cells of a notebook are helped", "a.book", ["reply:yes", "until:one is not two", "run:notebook.cell.insertCodeCellBelow", "until:cell*: python [ ] \"\"", "type:na", "until:name_of_cell", "key:enter", "until:import names", "hover:8", "until:cell word names of python", "run:workbench.action.files.save", "gone:, changed"], [], [], {"a.book": "# Words\nimport names|name_of_cell\none\n"}, {}, [], {"a.book": "# Words\none\n"}),
    ("an extension changes and makes notebooks", "a.book", ["reply:yes", "until:book: check-book 1 cells", "run:check.book", "until:notice: Book: true made true false", "run:check.bookNew", "until:notice: New: 1 true", "until:\"fresh\"", "run:workbench.action.files.save", "name:new.book", "gone:, changed", "until:\"fresh\""], [], [], {"a.book": "made\none\n", "new.book": "fresh\n"}, {}, [], {"a.book": "one\n"}),
    ("a new notebook outlives its extension", "a.book", ["reply:yes", "until:book: check-book 1 cells", "run:check.bookNew", "until:notice: New: 1 true", "until:\"fresh\"", "run:notebook.cell.insertCodeCellBelow", "until:2 cells", "type:mine", "until:\"mine\"", "run:check.fall", "until:The extensions stopped", "until:2 cells", "until:\"mine\"", "run:workbench.action.files.save", "name:new.book", "gone:, changed", "until:\"mine\""], [], [], {"new.book": "fresh\nmine\n"}, {}, [], {"a.book": "one\n"}),
    ("a changed notebook outlives its extension and its file", "a.book", ["reply:yes", "until:book: check-book 1 cells", "key:enter", "type:mine ", "until:mine one", "run:check.fall", "until:The extensions stopped", "until:mine one", "until:, changed"], [], [], {}, {}, [], {"a.book": "one\n"}),
    ("a cell that is left at once keeps what was typed", "a.book", ["reply:yes", "until:book: check-book 2 cells", "key:enter", "type:mine ", "key:escape", "key:down", "run:workbench.action.files.save", "gone:, changed"], [], [], {"a.book": "mine one\ntwo\n"}, {}, [], {"a.book": "one\ntwo\n"}),
    ("what is typed while a notebook is saved stays", "a.book", ["reply:yes", "until:book: check-book 1 cells", "key:enter", "type:slow ", "until:slow one", "run:workbench.action.closeActiveEditor", "reply:yes", "until:notice: Packing", "type:more ", "until:so it stays open", "until:, changed"], ["more one"], [], {"a.book": "slow one\n"}, {}, [], {"a.book": "one\n"}),
    ("cells don't run after the list was left", "a.book", ["reply:yes", "until:book: check-book 1 cells", "run:notebook.execute", "until:line: First", "shut:", "gone:line: First", "run:notebook.selectKernel", "until:line: First", "pick:0", "until:1 cells, First", "run:check.book", "until:notice: Book"], [], ["First read"], {}, {}, [], {"a.book": "one\n"}),
    ("the keys of a notebook", "a.book", ["reply:yes", "until:cell*: python [ ] \"one\"", "key:b", "until:3 cells", "key:escape", "key:down", "until:cell*: python [ ] \"two\"", "key:m", "until:cell*: markdown", "key:y", "until:cell*: python [ ] \"two\"", "key:alt+up", "key:alt+up", "key:d", "key:d", "until:2 cells", "key:z", "until:3 cells", "key:enter", "caret:1", "key:cmd+k", "key:cmd+shift+\\", "until:4 cells", "key:escape", "key:cmd+s", "gone:, changed"], [], [], {"a.book": "t\nwo\none\n\n"}, {}, [], {"a.book": "one\ntwo\n"}),
    ("a cell follows the settings for its language", "a.book", ["reply:yes", "until:book: check-book 1 cells", "key:enter", "key:tab", "key:cmd+s", "gone:, changed"], [], [], {"a.book": "   one\n"}, {}, [], {"a.book": "one\n", ".vscode/settings.json": '{"editor.tabSize": 6, "[python]": {"editor.tabSize": 3}}'}),
    ("a screen reader finds the cells of a notebook", "a.book", ["reply:yes", "until:book: check-book 5 cells, no kernel", "tree:"], ['"Markdown cell 1 of 5" [4]', '"Edit cell 1 of 5"', '"Words"', '"Code cell 2 of 5, not run yet"', '"Run cell 2 of 5"', '8 "Code cell 2 of 5" = "one" [64]'], [], {}, {}, [], {"a.book": "# Words\none\ntwo|three\npicture\nfail\n"}),
    ("and how they went", "a.book", ["reply:yes", "until:book: check-book 5 cells, no kernel", "run:notebook.execute", "until:line: First", "pick:0", "until:It went wrong", "until:result: picture 2x3", "key:escape", "key:down", "tree:"], ['"Code cell 2 of 5, Done in ', '"First read one of 5"', '"A picture that cell 4 made"', '"Code cell 5 of 5, Failed after ', '"Error: It went wrong'], [], {}, {}, [], {"a.book": "# Words\none\ntwo|three\npicture\nfail\n"}),
    ("a notebook has its help, and its results are read", "a.book", ["reply:yes", "until:book: check-book 5 cells, no kernel", "run:editor.action.accessibilityHelp", "tree:", "key:escape", "run:notebook.execute", "until:line: First", "pick:0", "until:It went wrong", "wait:", "key:down", "key:down", "run:editor.action.accessibleView", "tree:"], ['"Accessibility Help, Notebook" = "You are in a notebook', "Run the cell (Control-", '"Accessible View, Results of the cell" = "First read two'], [], {}, {}, [], {"a.book": "# Words\none\ntwo|three\npicture\nfail\n"}),
    ("a notebook goes back to its file, and is saved with all others", "a.book", ["reply:yes", "until:book: check-book 1 cells", "key:enter", "type:mine ", "until:mine one", "run:workbench.action.files.revert", "gone:mine one", "until:cell*: python [ ] \"one\"", "gone:, changed", "type:new ", "until:new one", "run:saveAll", "gone:, changed"], [], ["mine"], {"a.book": "new one\n"}, {}, [], {"a.book": "one\n"}),
    ("a notebook speaks the person's language", "a.book", ["reply:yes", "until:book: check-book 5 cells, no kernel", 'with:workbench.action.configureLocale {"language": "qps-ploc"}', "run:notebook.selectKernel", "until:chooser: [Choose", "shut:", "tree:"], ['"[Add Code Cell Below~', '"[Clear results~', '"[Choose what runs it~', '"[Markdown cell 1 of 5~', '"[Run cell 2 of 5~', ', [not run yet~'], ['"Run all"', '"Stop"'], {}, {}, [], {"a.book": "# Words\none\ntwo|three\npicture\nfail\n"}),
    ("a run of tests can be stopped", "a.plain", [*START, "run:check.tests", "views:", "until:row: 0+Testing", "row:Testing", "until:row: 1+Animals", "row-menu:Animals", "until:line: Run", "pick:2", "until:running", "row:Stop", "until:No test ran", "until:skipped"], ["row: 1Run All Tests"], ["row: 1Stop"], {"a.plain": TESTED}, {}, [], {"a.plain": TESTED}),
    ("a screen reader finds the discussions and their marks", "a.plain", [*START, "run:check.talk", "views:", "until:row: 0+Comments", "row:Comments", "until:row: 2Is this a cat?", "tree:"], ['"Comments, 1, open" = "level 1" [2]', '"a.plain:2, Ada, open" = "level 2" [2]', '"Is this a cat?" = "level 3"'], ['"+ "', '"...  "'], {}),
    ("the agent is asked about the test that failed", "a.plain", [*START, *AGENT, "run:check.tests", "state:tests", 'until:"name":"a bad one"', "run:testing.runAll", 'until:"expected":"meow"', "run:github.copilot.tests.fixTestFailure", "wait:"],
        ["Find out why the attached tests fail, and fix it.", "+ Failed tests"], [], {"a.plain": TESTED}, {}, [], {"a.plain": TESTED}),
    ("a screen reader hears how each test went", "a.plain", [*START, "run:check.tests", "views:", "until:row: 0+Testing", "row:Testing", "until:row: 1+Animals", "run:testing.runAll", "until:1 of 2 tests failed", "row:Animals", "until:row: 2a good one (passed, 12 ms)", "tree:"], ['"Animals, failed, open" = "level 2" [6]', '"a bad one, failed, 1.2 s, open" = "level 3"', '"a good one, passed, 12 ms" = "level 3"'], ['"+ "', '"...  "'], {"a.plain": TESTED}, {}, [], {"a.plain": TESTED}),
    ("a comment begins on a line that takes one", "a.plain", [*START, "run:check.talk", "views:", "until:row: 0+Comments", "row:Comments", "run:workbench.action.addComment", "until:Nobody takes", "caret:9", "run:workbench.action.addComment", "until:chooser: a.plain:2", "query:Here too", "enter:", "until:row: 2Here too"], [], [], {}),
    ("a source control lists its files, and takes a message", "a.plain", ["reply:no", "run:check.sources", "reply:yes", "until:item: all in", "views:", "row:Source Control", "until:row: 3other.plain...", "row:What changed", "until:chooser: Basket", "query:all of it", "enter:", "until:row: 2all of it", "row-menu:other.plain", "until:line: About this", "pick:0", "until:notice: About other.plain", "row-menu:Basket", "until:line: About this", "pick:0", "until:notice: About Basket", "row:other.plain", "row:Check in", "until:notice: Checked in all of it", "gone:row: 3other.plain", "until:row: 2What changed"],
     ["row: 1-Basket (1)...", "row: 2-Mine (1)", "row: 3b.other", "tab: other.plain"], ["Nothing"], {}),
    ("a text that only an extension has opens, and can't be changed", "a.plain", [*START, "run:check.old", "until:notice: Shown check-old plain ~1", "until:text: older cat", "type:x"], ["tab: check-old:/there/a.plain"], ["text: x"], {}),
    ("an extension compares its own text with a file", "a.plain", [*START, "run:check.compare", "until:compares: Before and now, 1 changes"], [], [], {}),
    ("an extension offers several comparisons", "a.plain", [*START, "run:check.changes", "until:line: a.plain", "until:line: b.other", "pick:1", "until:compares: b.other, 1 changes"], [], [], {}),
    ("an extension makes a new text", "a.plain", [*START, "run:check.new", "until:notice: New plain made here", "until:text: made here"], [], [], {}),
    ("an extension asks what the others know", "a.plain", [*START, "run:check.know", "until:notice: Knows the+then, **teh** at 0:0, 2, 2, 1, 2"], [], [], {}),
    ("extensions share the message of Git's list", "a.plain", ["reply:no", "message:mine", "run:check.message", "reply:yes", "until:notice: It said mine", "until:message: Written for you"], [], [], {}, {}, [], REPOSITORY),
    ("a template for the message does not cover one that is begun", "a.plain", ["reply:no", "message:mine", "run:check.message", "reply:yes", "until:notice: It said mine"], [], [], {}, {}, [], {**REPOSITORY, ".git/config": REPOSITORY[".git/config"] + "[commit]\n\ttemplate = words.txt\n", "words.txt": "A template\n"}),
    ("the places of a name show in the text, and the next one is gone to", "a.plain", [*START, "caret:1", "run:editor.action.goToReferences", "until:spots: References 1 of 3 in a.plain:1", "run:goToNextReference", "until:spots: References 2 of 3 in a.plain:2"], ["spot: 1 teh cat", "spot: 2 teh é teh"], [], {}),
    ("a definition shows in the text", "a.plain", [*START, 'with:editor.action.peekDefinition {"line": 1, "column": 2}', "until:spots: Definitions 1 of 1 in a.plain:1", "key:escape", "gone:spots: "], ["host: true"], ["spot: "], {}),
    ("the accessible view has the definition that shows", "a.plain", [*START, 'with:editor.action.peekDefinition {"line": 1, "column": 2}', "until:spots: Definitions 1 of 1 in a.plain:1", "run:editor.action.accessibleView", "tree:"], ["host: true", '"Accessible View, Definitions'], [], {}),
    ("a screen reader gets the places and the line of each", "a.plain", [*START, 'with:editor.action.peekDefinition {"line": 1, "column": 2}', "until:spots: Definitions 1 of 1 in a.plain:1", "tree:"], ["host: true", '"Definitions (1)"', '"Line 3: ', '"Previous"', '"Close"'], [], {}),
    ("names that belong together change together", "a.plain", [*START, "caret:1", "wait:", "wait:", "type:x", "run:workbench.action.files.save"], [], [], {"a.plain": "txeh cat\n  txeh é txeh\n"}, {"editor.linkedEditing": True}),
    ("but not unless the settings say so", "a.plain", [*START, "caret:1", "wait:", "wait:", "type:x", "run:workbench.action.files.save"], [], [], {"a.plain": "txeh cat\n  teh é teh\n"}),
    ("a command links them once", "a.plain", [*START, "caret:1", "run:editor.action.linkedEditing", "wait:", "type:x", "run:workbench.action.files.save"], [], [], {"a.plain": "txeh cat\n  txeh é txeh\n"}),
    ("an extension's own editor changes, steps back and is saved", "a.art", ["reply:yes", "until:easel a.art: check.art own", "until:Art has cat", 'page:{"add":"s"}', "until:Art has cats", "until:own changed", "key:cmd+z", "until:own\n", "key:cmd+shift+z", "until:own changed", "page:cmd+z", "until:own\n", "page:cmd+shift+z", "until:own changed", "run:workbench.action.files.save", "gone:own changed"], [], [], {"a.art": "cats\n"}, {}, [], {"a.art": "cat\n"}),
    ("and goes back to its file", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"s"}', "until:own changed", "run:workbench.action.files.revert", "until:Art is back to cat", "gone:own changed"], [], [], {"a.art": "cat\n"}, {}, [], {"a.art": "cat\n"}),
    ("one that is closed can be saved first", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"s"}', "until:own changed", "run:workbench.action.closeActiveEditor", "reply:yes", "gone:easel a.art", "gone:page: "], [], ["tab: a.art"], {"a.art": "cats\n"}, {}, [], {"a.art": "cat\n"}),
    ("a save that fails is said and nothing closes", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"full"}', "until:own changed", "run:workbench.action.closeActiveEditor", "reply:yes", "until:a.art was not saved: The disk is full"], ["own changed", "tab: a.art"], [], {"a.art": "cat\n"}, {}, [], {"a.art": "cat\n"}),
    ("one that moves with its changes is saved there", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"s"}', "until:own changed", "run:check.moveArt", "until:Moved true", "until:easel moved.art: check.art own\n"], ["tab: moved.art"], ["tab: a.art"], {"moved.art": "cats\n"}, {}, [], {"a.art": "cat\n"}),
    ("and only once when that fails", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"full"}', "until:own changed", "run:check.moveArt", "until:Moved true", "wait:", "wait:"], ["tab: moved.art", "own changed"], [], {"moved.art": "cat\n"}, {}, [], {"a.art": "cat\n"}),
    ("it is saved by itself after a while", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"s"}', "until:own changed", "gone:own changed"], [], [], {"a.art": "cats\n"}, {"files.autoSave": "afterDelay", "files.autoSaveDelay": 1000}, [], {"a.art": "cat\n"}),
    ("it is saved under another name", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"s"}', "until:own changed", "run:workbench.action.files.saveAs", "name:b.art", "until:easel b.art: check.art own", "gone:own changed"], ["tab: b.art"], ["tab: a.art"], {"a.art": "cat\n", "b.art": "cats\n"}, {}, [], {"a.art": "cat\n"}),
    ("what its extension can't open shows as text", "a.art", ["reply:yes", "until:a.art is shown as text: This is no art", "gone:easel "], ["tab: a.art, 8 bytes"], [], {}, {}, [], {"a.art": "bad art\n"}),
    ("an extension edits a text with its own page", "a.poem", ["reply:yes", "until:easel a.poem: check.poem text", "until:check.poem has rose", 'page:{"add":"red "}', "until:check.poem has red rose", "until:text changed", "key:cmd+z", "until:text\n", "key:cmd+shift+z", "until:text changed", "run:workbench.action.files.save", "gone:text changed"], [], [], {"a.poem": "red rose\n"}, {}, [], {"a.poem": "rose\n"}),
    ("a file that is no text opens in the editor of an extension", "a.art", ["until:ask: trust", "reply:yes", "until:easel a.art: check.art own", "until:Art has "], [], ["did not open"], {}, {}, [], {"a.art": "\0\1cat\n"}),
    ("and not without trust", "a.art", ["until:ask: trust", "reply:no", "wait:"], ["tab: a.art, 6 bytes"], ["easel "], {}, {}, [], {"a.art": "\0\1cat\n"}),
    ("another editor is chosen for a file", "a.poem", ["reply:yes", "until:easel a.poem: check.poem text", "run:workbench.action.reopenWithEditor", "until:line: Check Rhyme", "pick:2", "until:check.rhyme has rose", "until:easel a.poem: check.rhyme text", "run:workbench.action.reopenTextEditor", "gone:easel ", "gone:page: ", "type:x", "run:workbench.action.files.save"], [], [], {"a.poem": "xrose\n"}, {}, [], {"a.poem": "rose\n"}),
    ("the settings choose the editor of a file", "a.poem", ["open:b.poem", "until:ask: trust", "reply:yes", "until:easel b.poem: check.rhyme text"], [], ["easel a.poem"], {}, {"workbench.editorAssociations": {"*.poem": "check.rhyme", "a.poem*": "default"}}, [], {"a.poem": "rose\n", "b.poem": "lily\n"}),
    ("what was made with a page outlives its extension when it is text", "a.poem", ["reply:yes", "until:check.poem has rose", 'page:{"add":"red "}', "until:text changed", "run:check.fall", "until:The extensions stopped", "run:workbench.action.files.save"], [], [], {"a.poem": "red rose\n"}, {}, [], {"a.poem": "rose\n"}),
    ("what only the extension had is said to be lost", "a.art", ["reply:yes", "until:Art has cat", 'page:{"add":"s"}', "until:own changed", "run:check.fall", "until:Changes that were not saved are lost: a.art", "until:Art has cat"], [], [], {"a.art": "cat\n"}, {}, [], {"a.art": "cat\n"}),
    ("an agent sees and chooses the editor of a file", "a.poem", ["reply:yes", "until:easel a.poem: check.poem text", 'with:workbench.action.reopenWithEditor {"editor": "default"}', "gone:easel ", 'with:workbench.action.reopenWithEditor {"editor": "check.none"}', "until:refused: No extension has an editor called check.none."], [], [], {}, {}, [], {"a.poem": "rose\n"}),
    ("an editor of an extension has its help, and its text is read", "a.poem", ["reply:yes", "until:easel a.poem: check.poem text", "run:editor.action.accessibilityHelp", "tree:", "key:escape", "run:editor.action.accessibleView", "tree:"], ["An extension shows this file with a page of its own", '"Accessible View, a.poem" = "rose'], [], {}, {}, [], {"a.poem": "rose\n"}),
    ("a page follows the theme", "a.plain", [*START, "run:check.page", "until:page: Page shown", "run:check.settings", "until:theme: Check Dark"], ["Paint { id:"], [], {}),
    ("pages go with the extension", "a.plain", [*START, "run:check.page", "until:page: Page shown", "run:workbench.extensions.action.showInstalledExtensions", "until:line: ", "pick:0", "until:line: Remove", "query:Remove", "pick:0", "gone:page: "], ["Close { id:"], [], {}),
]
TS, NICE, LINT, REACT, PYTHON = "typescript-language-features", "prettier-vscode", "vscode-eslint", "vscode-snippets", "vscode-pyright"
# Without this it asks Microsoft's Python extension where its own server is.
BUNDLED = {"basedpyright.importStrategy": "useBundled"}
OTHERS = [
    ([TS], "TypeScript finds errors", "a.ts", ["reply:yes", "until:not assignable"], ["problem: a.ts:3:7 Type 'string' is not assignable to type 'number'."], [], {}),
    ([TS], "TypeScript goes to a definition in another file", "a.ts", ["reply:yes", "until:not assignable", "run:editor.action.revealDefinition", "wait:"], ["tab: lib.ts"], [], {}),
    ([TS], "TypeScript's references show by file", "a.ts", ["reply:yes", "until:not assignable", "run:editor.action.referenceSearch.trigger", "until:spots: References"], ["spot: a.ts", "spot: lib.ts"], [], {}),
    ([TS], "TypeScript links the two halves of a tag", "a.ts", ["reply:yes", "until:not assignable", "open:tag.tsx", "caret:12", "wait:", "run:editor.action.linkedEditing", "wait:", "type:x", "run:workbench.action.files.save"], [], [], {"tag.tsx": "const a = <bxq></bxq>\n"}, {}, [TS], {"tag.tsx": "const a = <bq></bq>\n"}),
    ([TS], "TypeScript organizes imports with a save", "a.ts", ["reply:yes", "until:not assignable", "open:two.ts", "wait:", "wait:", "run:workbench.action.files.save", "wait:", "wait:"], [], [], {"two.ts": "import { a } from './a'\nimport { b } from './b'\nb(a)\n"}, {"editor.codeActionsOnSave": {"source.organizeImports": "explicit"}}, [TS], {"two.ts": "import { c, b } from './b'\nimport { a } from './a'\nb(a)\n"}),
    ([TS], "TypeScript moves a part to a new file", "a.ts", ["reply:yes", "until:not assignable", "open:two.ts", "caret:0", "with:cursorEndSelect {}", 'with:editor.action.codeAction {"kind": "refactor.move.newFile", "apply": "first"}', "wait:", "wait:", "wait:", "run:saveAll"], [], [], {"alone.ts": "export const alone = 1;\n", "two.ts": "export const other = 2\n"}, {}, [TS], {"two.ts": "export const alone = 1\nexport const other = 2\n"}),
    ([TS], "TypeScript suggests a name, and adds its import", "b.ts", ["reply:yes", "until:Cannot find name", "caret:4", "run:editor.action.triggerSuggest", "until:hint: twice", "until:lib", "take-hint:0", "wait:", "wait:", "wait:", "run:workbench.action.files.save"], [], [], {"b.ts": 'import { twice } from "./lib";\n\ntwice\n'}),
    ([TS], "TypeScript explains a name", "a.ts", ["reply:yes", "until:not assignable", "hover:2", "until:hover:"], ["hover:"], [], {}),
    ([NICE], "Prettier formats on save", "ugly.js", ["until:ask: trust", "reply:yes", "until:item: Prettier", "wait:", "run:workbench.action.files.save", "wait:"], [], [], {"ugly.js": "var a = 1;\nf({ b: a });\n"}, {"editor.formatOnSave": True}),
    ([TS, NICE], "the settings choose between two formatters", "a.ts", ["reply:yes", "until:not assignable", "run:workbench.action.files.save", "wait:"], [], [], {"a.ts": 'twice(2);\nimport { twice } from "./lib";\nconst n: number = "x";\n'}, {"editor.formatOnSave": True, "[typescript]": {"editor.defaultFormatter": "esbenp.prettier-vscode"}}),
    ([LINT], "ESLint fixes what it can with a save", "ugly.js", ["until:ask: trust", "reply:yes", "until:Unexpected var", "run:workbench.action.files.save", "gone:Unexpected var", "wait:"], [], [], {"ugly.js": "let a = 1\nf( {b:a} )\n"}, {"editor.codeActionsOnSave": {"source.fixAll.eslint": "explicit"}}),
    ([LINT], "ESLint finds problems", "ugly.js", ["until:ask: trust", "reply:yes", "until:Unexpected var", "run:editor.action.quickFix", "until:Fix this no-var", "pick:0", "gone:Unexpected var", "run:workbench.action.files.save"], [], [], {"ugly.js": "let a = 1\nf( {b:a} )\n"}),
    ([REACT], "React snippets need no process", "c.jsx", ["caret:3", "run:editor.action.triggerSuggest", "until:hint: imp", "take-hint:0", "wait:", "run:workbench.action.files.save"], ["host: false"], [], {"c.jsx": "import second from 'first'\n"}),
    ([PYTHON], "BasedPyright finds errors in Python", "d.py", ["reply:yes", "until:not assignable"], ["d.py:2:"], [], {}, BUNDLED),
    ([PYTHON], "BasedPyright explains and suggests", "d.py", ["reply:yes", "until:not assignable", "hover:8", "until:hover:", "caret:27", "run:editor.action.triggerSuggest", "until:hint: getcwd"], [], [], {}, BUNDLED),
]
CASES += [
    ("an extension speaks English without a choice", "a.plain", [*START, "run:words.say", "until:Good morning"], ["notice: Good morning, Ada (en, undefined)"], [], {}, {}, ["words"]),
    ("and the chosen language from its own files", "a.plain", [*START, *GERMAN, "run:words.say", "until:Morgen"], ["notice: Guten Morgen, Ada (de, de)"], ["refused:"], {}, {}, ["words"]),
    ("or from a language pack", "a.plain", [*START, *GERMAN, "run:check.language", "until:Es ist"], ["notice: Es ist de"], [], {}, {}, ["words"]),
    ("the list of extensions is in the chosen language", "a.plain", [*START, *GERMAN, "run:workbench.extensions.action.showInstalledExtensions", "until:line: Prüfung", "until:line: Wörter"], [], ["line: Words"], {}, {}, ["words"]),
    ("without its pack a language is refused, and extensions stay English", "a.plain", [*START, *GERMAN, "run:check.language", "until:It is"], ["notice: It is en", "No language pack for de"], [], {}),
]
# VS Code's own extensions, where they are beside the host.
if os.path.isdir(os.path.join(os.path.dirname(host), "extensions")):
    CASES += [
        ("Tab takes all that Copilot suggests, with TypeScript's list open after a dot", "b.ts", [*SUGGEST, *[f"type:{c}" for c in "console"], "type:.", "until:hint: log", "type:l", "until:grey: og('test');", "until:hint: log", "tab", "run:workbench.action.files.save", "wait:"], [], ["hint: ", "grey: "], {"b.ts": "twic\nconsole.log('test');"}),
        ("a word that is typed whole opens no list beside it", "b.ts", [*SUGGEST, *[f"type:{c}" for c in "function"], "until:grey:  delay(ms) {", "wait:", "tab", "run:workbench.action.files.save", "wait:"], [], ["hint: ", "grey: "], {"b.ts": "twic\nfunction delay(ms) {"}),
        ("the list opens by itself where nothing is suggested", "b.ts", [*TYPED, "type:c", "type:o", "type:n", "until:hint: console"], ["hint: console"], ["grey: "], {}),
        ("TypeScript works without an install", "a.ts", ["reply:yes", "until:not assignable", "hover:2", "until:hover:"], ["problem: a.ts:3:7"], [], {}),
        ("and finds errors in each file that is open", "a.ts", ["reply:yes", "until:not assignable", "open:b.ts", "until:Cannot find name"], ["problem: a.ts:3:7", "problem: b.ts:1:1"], [], {}),
        ("TypeScript renames in every file, and saves them", "a.ts", ["reply:yes", "until:not assignable", "open:lib.ts", "caret:18", "wait:", "run:editor.action.rename", "until:new name: twice", "type:double", "key:enter", "wait:", "wait:"], ["problem: a.ts:3:7"], ["new name"], {"a.ts": "double(2)\nimport { double } from './lib'\nconst n: number = 'x'\n", "lib.ts": "export function double(n: number) { return n * 2 }\n"}),
        ("TypeScript says what a call takes, until it ends", "b.ts", ["reply:yes", "until:Cannot find name", "caret:5", *[f"type:{c}" for c in ";[1].reduce("], "until:call: reduce(callbackfn", "type:f", "type:,", "until:, initialValue", "wait:"], ["call: reduce("], [], {}),
        ("a change elsewhere is in sight while it says so, because Tab goes there", "next.ts", ["reply:yes", "until:Cannot find name", "run:github.copilot.chat.completions.enable", "reply:yes", "reply:yes", "wait:", "caret:23", "type:(", "until:call: reduce(callbackfn", "wait:", "wait:", "tree:"], ["call: reduce(", "Tab goes to a suggested change in line 6"], [], {}, {}, [], {"next.ts": "const name = [1].reduce;\n\n\n\n\noldName\n"}),
        ("so does JSON", "tsconfig.json", ["until:ask: trust", "reply:yes", "open:double.json", "until:Duplicate object key", "open:tsconfig.json", "hover:4", "until:hover:"], ["host: true", "problem: double.json:1:"], [], {}),
        ("JSON finds errors in the chosen language", "double.json", ["until:ask: trust", "reply:yes", "until:Duplicate object key", *GERMAN, "until:Doppelter"], ["problem: double.json:1:"], [], {}, {}, ["words"]),
        ("a script of npm runs as a task", "b.other", ["run:workbench.action.tasks.runTask", "reply:yes", "query:npm", "enter:", "until:line: npm: hello", "query:hello", "enter:", "until:task terminal: npm: hello ended"], [], [], {"ready.txt": "hi\n"}, {}, [], {"package.json": '{"scripts": {"hello": "echo hi > ready.txt"}}'}),
        ("TypeScript builds as a task", "b.other", ["run:workbench.action.tasks.build", "reply:yes", "until:line: tsc: build - tsconfig.json"], [], [], {}),
        ("Emmet measures a picture, and a damaged one doesn't hold it up", "page.html", ["caret:15", "run:editor.emmet.action.updateImageSize", "reply:yes", "wait:", "caret:40", "run:editor.emmet.action.updateImageSize", "wait:", "run:workbench.action.files.save"], [], [],
         {"page.html": '<img src="bad.icns">\n<img src="pic.svg" width="30" height="20">\n'}, {}, [], {"page.html": '<img src="bad.icns">\n<img src="pic.svg">\n', "pic.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="20"/>', "bad.icns": "icns\0\0\0\x20ic07" + "\0" * 20}),
        ("Tab writes out an abbreviation, and is a plain Tab where there is none", "page.html", ["reply:yes", "caret:5", "tab", "wait:", "wait:", "wait:", "type:one", "caret:39", "tab", "wait:", "wait:", "type:x", "run:workbench.action.files.save"], [], [],
         {"page.html": "<ul>\n    <li>one</li>\n</ul>\nplain text, x"}, {"emmet.triggerExpansionOnTab": True}, [], {"page.html": "ul>li\nplain text,"}),
        ("a style in a page has abbreviations of its own", "page.html", ["reply:yes", "caret:12", "tab", "wait:", "wait:", "wait:", "run:workbench.action.files.save"], [], [], {"page.html": "<style>a{margin: 10px;}</style>\n"}, {"emmet.triggerExpansionOnTab": True}, [], {"page.html": "<style>a{m10}</style>\n"}),
        ("another language borrows the abbreviations of HTML", "a.plain", ["reply:yes", "caret:5", "run:editor.emmet.action.expandAbbreviation", "wait:", "wait:", "wait:", "run:workbench.action.files.save"], [], [], {"a.plain": "<ul>\n    <li></li>\n</ul>\n"}, {"emmet.includeLanguages": {"plain": "html"}}, [], {"a.plain": "ul>li\n"}),
        ("those can be turned off, but not removed", "b.other", ["run:workbench.extensions.action.showInstalledExtensions", "query:Emmet", "until:line: Emmet", "pick:0", "until:line: Turn off"], ["host: false"], ["line: Remove"], {}),
        ("a script in Python starts none of them", "d.py", ["wait:"], ["host: false"], ["ask: trust"], {}),
    ]
CASES += [tuple([*c[1:6], c[6], *c[7:], c[0]] if len(c) > 7 else [*c[1:7], {}, c[0]]) for c in OTHERS if all(x in others for x in c[0])]
TYPES = {"d.py": "import os\nn: int = 'x'\nos.get\n", "c.jsx": "imp\n", "a.ts": "twice(2)\nimport { twice } from './lib'\nconst n: number = 'x'\n", "b.ts": "twic\n", "lib.ts": "export function twice(n: number) { return n * 2 }\n", "tsconfig.json": '{ "compilerOptions": { "strict": true }, "files": ["a.ts", "b.ts"] }\n', "double.json": '{ "n": 1, "n": 2 }\n', "ugly.js": "var a = 1\nf( {b:a} )\n", "eslint.config.js": "module.exports = [{ rules: { 'no-var': 'error' } }];\n"}


def check(case):
    name, file, steps, wants, bans, after, *more = case
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top:
        top = os.path.realpath(top)
        root, home = os.path.join(top, DEEP if "long path" in name else "root"), os.path.join(top, "extensions")
        os.makedirs(root + "/.vscode")
        files = {"a.plain": "teh cat\n  teh é teh\n", "b.other": "teh\n", "other.plain": "teh\n", "shut.txt": "one\n", ".vscode/settings.json": json.dumps(more[0] if more else {}), **TYPES, **(more[2] if len(more) > 2 else {})}
        for path, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
            with open(os.path.join(root, path), "w") as f:
                f.write(text)
        if len(more) > 3:
            # What Git has staged, which is not what is on disk.
            git = ["git", "-C", root]
            subprocess.run([*git, "init", "-q"], check=True)
            for path, text in more[3].items():
                made = subprocess.run([*git, "hash-object", "-w", "--stdin"], input=text, text=True, capture_output=True, check=True).stdout.strip()
                subprocess.run([*git, "update-index", "--add", "--cacheinfo", f"100644,{made},{path}"], check=True)
        os.mkfifo(root + "/more.fifo")
        packed(os.path.join(here, "extension"), top + "/check.vsix")
        subprocess.run([extprobe, home, "install", top + "/check.vsix", "darwin-arm64"], check=True, capture_output=True)
        for x in more[1] if len(more) > 1 else []:
            packed(others[x], f"{top}/{x}.vsix", PARTS[x])
            subprocess.run([extprobe, home, "install", f"{top}/{x}.vsix", "darwin-arm64"], check=True, capture_output=True)
            if x == TS:
                # It looks for the compiler beside the extensions, as in VS Code.
                os.symlink(os.path.join(others[x], "../node_modules"), home + "/node_modules")
            if x == LINT:
                os.symlink(os.path.join(others[x], "node_modules"), root + "/node_modules")
        agent = os.path.join(top, "programs/claude-agent-acp")
        os.makedirs(os.path.dirname(agent))
        server = os.path.join(top, "programs/copilot-language-server")
        with open(server, "w") as f:
            f.write(f'#!/bin/sh\nexec "{sys.executable}" "{here}/fake_suggest.py"\n')
        os.chmod(server, 0o700)
        with open(agent, "w") as f:
            f.write(f'#!/bin/sh\nexec "{sys.executable}" "{here}/fake_agent.py" --full\n')
        os.chmod(agent, 0o700)
        words = [bloodcode, "--shell", shell, "--integration", os.path.join(here, "../shell"), "--host", host, "--extensions", home, "--store", STORE, "--shot", os.path.join(top, "end.png"), "--say", "", "--choose", "refuse" if "refused" in name else "allow"]
        for s in steps:
            words += ["--again", s]
        # On a Mac the keychain is in the real home. Without one macOS shows a dialog, and the window waits for it.
        env = {**os.environ, "PATH": os.path.dirname(agent) + ":" + os.environ["PATH"], **({} if sys.platform == "darwin" else {"HOME": top})}
        try:
            got = subprocess.run([*words, os.path.join(root, file)], capture_output=True, text=True, timeout=120, env=env)
        except subprocess.TimeoutExpired as late:
            return name, ["it did not end"], (late.stdout or b"").decode(errors="replace")
        said = got.stdout + got.stderr
        wrong = [f"missing {w}" for w in wants if w not in said] + [f"should not say {b}" for b in bans if b in said]
        for path, text in after.items():
            now = None
            if os.path.exists(os.path.join(root, path)):
                with open(os.path.join(root, path), newline="") as f:
                    now = f.read()
            if now != text:
                wrong.append(f"{path} is {now!r}")
        if os.environ.get("PICTURES"):
            os.makedirs(os.environ["PICTURES"], exist_ok=True)
            if os.path.exists(top + "/end.png"):
                os.replace(top + "/end.png", os.path.join(os.environ["PICTURES"], name.replace(" ", "-").replace(",", "") + ".png")) if os.stat(top).st_dev == os.stat(os.environ["PICTURES"]).st_dev else None
        if got.returncode:
            wrong.append(f"exit {got.returncode}")
        if "no time was left for" in said:
            wrong.append("it ended before its last step")
        return name, wrong, said


only = os.environ.get("ONLY", "")
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    bad = 0
    for name, wrong, said in pool.map(check, [c for c in CASES if only in c[0]]):
        print("FAIL" if wrong else "ok  ", name)
        if wrong:
            bad += 1
            print("\n".join(wrong), "\n", said)
sys.exit(1 if bad else 0)
