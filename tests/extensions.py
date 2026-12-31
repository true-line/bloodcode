"""Runs tests/extension in VS Code's real extension host, driven by exthostprobe.

    python3 tests/extensions.py EXTHOSTPROBE HOST.mjs
"""
import os, subprocess, sys, tempfile, time

probe, host = map(os.path.abspath, sys.argv[1:3])
here = os.path.dirname(os.path.abspath(__file__))


def run(folder, *steps):
    file = os.path.join(folder, "a.plain")
    with open(file, "w") as f:
        f.write("teh cat\nsat on teh mat\n")
    out = subprocess.run([probe, host, folder, file, "plain", os.path.join(here, "extension"), "--", *steps],
                         capture_output=True, text=True, timeout=60)
    print(out.stdout, out.stderr, file=sys.stderr)
    assert out.returncode == 0
    return out.stdout


def has(text, *parts):
    for part in parts:
        assert part in text, f"missing: {part}"


with tempfile.TemporaryDirectory() as folder:
    folder = os.path.realpath(folder)
    said = run(folder, "hover", "2", "5", "define", "1", "1", "refs", "1", "1", "complete", "1", "1", "format",
               "type", "1", "1", "teh ", "run", "check.count", "[2]", "press", "Again")
    has(said, "Started { id: BloodCode.check }",
        '"teh" is misspelt', "Severity.Warning",
        "hover: Answer.Hover { texts: [**on** at 1:4] }",
        "define: Answer.Places { places: [Place { path: " + folder + "/a.plain, span: Span { from: Spot { line: 3, column: 4 }",
        "refs: Answer.Places", "label: the,", "insert: then $1, snippet: true",
        "format: Answer.Edits", "text: the }",
        "text: Counted 2", 'chose Again', 'Keep { shared: true, id: BloodCode.check, json: {"count":2} }')
    # The change moved both words and added one.
    has(said.split("format:")[1], "Spot { line: 1, column: 1 }", "Spot { line: 1, column: 5 }", "Spot { line: 2, column: 8 }")

    said = run(folder, "until", "misspelt", "rename", "1", "1", "the", "named", "1", "5", "fixes", "1", "1", "more", "Spell it right", "calls", "1", "1", "outline")
    has(said, "rename: Answer.Changes { changes: [Change.Text { path: " + folder + "/a.plain, edits: [", "named: Answer.No { why: Only misspelt words }",
        "fixes: Answer.Actions { list: [Action { title: Spell it right, kind: quickfix, preferred: true", "more: Answer.Actions", "text: the }",
        "Hint { label: sit(on, mat), text: Sits., parts: [(4, 6), (8, 11)], part: 1, notes: [, ] }", "name: sat on teh mat")

    said = run(folder, "until", "misspelt", "show", "check.fruits", "fold", "check.fruits", "Citrus", "fold", "check.fruits", "Sour", "run", "check.tree", "[]", "until", "revealed",
               "take", "check.fruits", "Grape", "pick", "check.fruits", "Lemon", "check.fruit", "hide", "check.fruits")
    has(said, "tree check.fruits []: 0-Berries 1Grape 0+Citrus\n", "why: Too sour", "Event.Word { key: check.ripe, json: true }",
        "tree check.fruits [Two kinds] 3: 0-Berries 1Grape 1Currant 0-Citrus 1Lemon* 1-Sour\n", '"revealed Lemon"', '"chose Grape"', '"picked Grape by row"', '"picked Lemon"', '"fruits hidden"')

    said = run(folder, "run", "check.account", "[]", "until", "Ask", "allow", "no", "until", "Ask", "allow", "yes", "until", "third")
    has(said, "AccountAct.Ask { request:", "extension: bloodcode.check, name: BloodCode check, provider: Check Accounts, account:",
        "first User did not consent to login.", "value: (hidden)", "account: someone, extension: bloodcode.check }", "second someone", "third someone")
    assert "accessToken" not in said

    # A tool runs once the person has said yes, whoever asks for it.
    said = run(folder, "tool", "none", "{}", "tool", "check_words", '{"text":"one two"}', "until", "Count?", "wait", "500", "allow", "no", "until", "refused",
               "tool", "check_words", '{"text":"one two"}', "until", "Count?", "allow", "yes", "until", "2 words",
               "tool", "check_words", '{"text":"bad"}', "until", "no such text",
               "run", "check.tool", "[]", "until", "Count?", "allow", "no", "until", "Count?", "allow", "yes", "until", "third", "until", "Count?", "allow", "yes", "until", "stopped counting")
    has(said, "no such tool", "title: Count?, text: All of **one two**, input: {\"text\":\"one two\"}, inside: false",
        "text: 2 words", "data of the type image/png", r'offered Counts the words in a text. [\"text\"]', "inside: true",
        "first The user refused this tool.", "second 3 words", "AiAct.Gone", "third Canceled", "fourth Canceled", "stopped counting")
    assert said.count("counting one two") == 1 and said.index("refused") < said.index("counting one two")
    assert 'counting a b"' not in said and "counting never" not in said

    # Servers are shown as the extension finishes them, without what may be secret.
    said = run(folder, "servers", "until", "server: Option.None")
    has(said, "label: local, extension: BloodCode.check, launch: Launch.Program { command: node, args: [a b.js], env: [(KEY, (hidden)), (PORT, (hidden))], dir:  }",
        "label: far, extension: BloodCode.check, launch: Launch.Page { url: https://a.test/m%20p?x=1, heads: [(Authorization, (hidden))] }")
    assert "hush" not in said

    # When the window dies, the host must not stay behind.
    window = subprocess.Popen([probe, host, folder, folder + "/a.plain", "plain", os.path.join(here, "extension"), "--", "wait", "60000"],
                              stdout=subprocess.DEVNULL)
    kids = lambda: subprocess.run(["pgrep", "-f", "^node " + host], capture_output=True, text=True).stdout.split()
    time.sleep(3)
    assert kids(), "no host started"
    window.kill()
    window.wait()
    end = time.time() + 10
    while kids() and time.time() < end:
        time.sleep(0.5)
    assert not kids(), "the extension host outlived its window"
print("ok")
