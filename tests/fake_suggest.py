#!/usr/bin/env python3
"""Stands in for Copilot's language server: signs in with a code, then suggests the same thing each time."""
import json, re, sys

signed = False
texts = {}


def say(**message):
    body = json.dumps({"jsonrpc": "2.0", **message}).encode()
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    sys.stdout.buffer.flush()


def status():
    say(method="didChangeStatus", params={"kind": "Normal" if signed else "Error", "message": "" if signed else "Not signed in"})


while True:
    size = 0
    while (line := sys.stdin.buffer.readline().strip()):
        size = int(line.split(b":")[1])
    if not size:
        break
    m = json.loads(sys.stdin.buffer.read(size))
    method, p = m.get("method"), m.get("params")
    if method == "initialize":
        say(id=m["id"], result={"capabilities": {}})
    elif method == "initialized":
        status()
    elif method == "checkStatus":
        say(id=m["id"], result={"status": "OK" if signed else "NotSignedIn"})
    elif method == "signIn":
        say(id=m["id"], result={"status": "AlreadySignedIn"} if signed else {"userCode": "AB12-CD34", "command": {"command": "finish", "arguments": []}})
    elif method == "workspace/executeCommand":
        say(id=m["id"], result=None)
        if p["command"] == "finish":
            signed = True
            status()
    elif method == "textDocument/didOpen":
        assert signed, "a file came before the sign-in"
        texts[p["textDocument"]["uri"]] = p["textDocument"]["text"]
    elif method == "textDocument/didChange":
        texts[p["textDocument"]["uri"]] = p["contentChanges"][0]["text"]
    elif method == "textDocument/inlineCompletion":
        at = p["position"]
        line = texts[p["textDocument"]["uri"]].split("\n")[at["line"]]
        # Two lines that the tests type the start of.
        start = line[:at["character"]].strip()
        known = [k for k in ("console.log('test');", "function delay(ms) {") if len(start) > 3 and k.startswith(start)]
        end = {"line": at["line"], "character": at["character"]}
        whole = texts[p["textDocument"]["uri"]]
        if whole.startswith("const ") and re.search(r"oldName", whole.split("\n", 1)[1]):
            say(id=m["id"], result={"items": []})
            continue
        say(id=m["id"], result={"items": [{"insertText": known[0] if known else line[:at["character"]] + "42 + x; ", "range": {"start": {**end, "character": 0}, "end": end}, "command": {"command": "took", "arguments": []}}]})
    elif method == "textDocument/copilotInlineEdit":
        # Once the first line has a new name, the other lines should have it too.
        lines = texts[p["textDocument"]["uri"]].split("\n")
        new = re.search(r"const (\w+)", lines[0])
        at = next((i for i, l in enumerate(lines) if i and re.search(r"\boldName\b", l)), None)
        edits = []
        if new and at is not None and new[1] != "oldName":
            edits = [{"text": re.sub(r"\boldName\b", new[1], lines[at]), "textDocument": p["textDocument"], "range": {"start": {"line": at, "character": 0}, "end": {"line": at, "character": len(lines[at])}}, "command": {"title": "", "command": "took", "arguments": ["id"]}}]
        say(id=m["id"], result={"edits": edits})
    elif "id" in m:
        say(id=m["id"], result=None)
