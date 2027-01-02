#!/usr/bin/env python3
"""A small Agent Client Protocol agent with no model behind it.

It treats each prompt as a command: it starts the tool server the editor gave it, runs the prompt with
`run_in_terminal`, and says what came back. A prompt that starts with "other:" asks for permission to
use a different tool instead. One that starts with "tools:" is a JSON list of calls, each with a tool's name without its end
and what it is given, or a number of seconds to wait. One that starts with "never ask:" first turns on the mode in which it
never asks. With `--signed-in FILE` it wants a sign-in until the file is there, and `--login` makes it, unless FILE.no was there."""
import json, os, pathlib, subprocess, sys, time

server = None
# What a fuller agent offers. It is one when it is started as one of the agents that the editor knows.
full = "--full" in sys.argv
signed_in = pathlib.Path(sys.argv[sys.argv.index("--signed-in") + 1]) if "--signed-in" in sys.argv else None
if "--login" in sys.argv:
    no = signed_in.with_name(signed_in.name + ".no")
    if no.exists(): no.unlink(); sys.exit("no sign-in")
    signed_in.touch()
    sys.exit()
# Models that it offers besides its own, as of when it started. The first is the one it starts with.
offered = [m for m in os.environ.get("FAKE_MODELS", "").split() if m]
now = {"model": offered[0] if offered else "small", "mode": "default"}
sessions = 0


def choices():
    return [{"type": "select", "id": "model", "name": "Model", "category": "model", "currentValue": now["model"], "options": [*({"value": m, "name": m} for m in offered), {"value": "small", "name": "Small"}, {"value": "large", "name": "Large", "description": "For hard work"}]},
            {"type": "select", "id": "mode", "name": "Mode", "category": "mode", "currentValue": now["mode"], "options": [{"value": "default", "name": "Manual"}, {"value": "plan", "name": "Plan"}, {"value": "bypassPermissions", "name": "Bypass permissions"}]}]


def send(message, to=sys.stdout):
    to.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
    to.flush()


MARKDOWN = """## What changed

I made the branch `side-panel` and **checked it out**, so *new commits* go there. The old branch is still at [the last release](https://example.com/releases).

1. Read `app/panel.blood`
2. Ran the tests:
   - 84 passed
   - none failed

```sh
git switch -c side-panel
git status --short
```

| File | Lines |
|---|---|
| `panel.blood` | 12 |
| `app.blood` | 3 |

| Setting | What it does | Where it is kept |
|---|---|---|
| editor.fontSize | The size of the text in every editor | settings.json |

> Nothing was pushed.
"""


def update(session, **what):
    send({"method": "session/update", "params": {"sessionId": session, "update": what}})


def say(session, text):
    update(session, sessionUpdate="agent_message_chunk", content={"type": "text", "text": text})


def tool(method, params, id):
    send({"id": id, "method": method, "params": params}, server.stdin)
    return json.loads(server.stdout.readline())["result"]


print("a stray line that is not JSON", flush=True)
for line in sys.stdin:
    m = json.loads(line)
    method, params = m.get("method"), m.get("params", {})
    if method == "initialize":
        send({"id": m["id"], "result": {"protocolVersion": 1, "agentInfo": {"name": "fake", "version": "1"},
              **({"authMethods": [{"id": "login", "name": "Log in", "type": "terminal", "args": ["--login"]}]} if signed_in else {}),
              **({"agentCapabilities": {"loadSession": True, "sessionCapabilities": {"list": {}}}} if full else {})}})
    elif method == "session/list":
        send({"id": m["id"], "result": {"sessions": [{"sessionId": "old", "cwd": params["cwd"], "title": "Fix the\nbuild", "updatedAt": "2026-12-30T10:00:00Z"}]}})
    elif method == "session/load" and params["sessionId"] in ("old", "one"):
        update(params["sessionId"], sessionUpdate="user_message_chunk", content={"type": "text", "text": "Why does it fail?"})
        say(params["sessionId"], "A file was missing.")
        send({"id": m["id"], "result": {"configOptions": choices()}})
    elif method == "session/set_config_option":
        now[params["configId"]] = params["value"]
        send({"id": m["id"], "result": {"configOptions": choices()}})
    elif method == "session/new" and signed_in and not signed_in.exists():
        send({"id": m["id"], "error": {"code": -32000, "message": "Authentication required"}})
    elif method == "session/new":
        s = params["mcpServers"][0]
        server = subprocess.Popen([s["command"], *s["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        tool("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "fake", "version": "1"}}, 1)
        send({"method": "notifications/initialized"}, server.stdin)
        # The names end differently at each start of the editor.
        names = {t["name"].rpartition("_")[0]: t["name"] for t in tool("tools/list", {}, 3)["tools"]}
        # It has no shell of its own, but says whether the editor asked for that to be off.
        own_shell_off = "Bash" in params["_meta"]["claudeCode"]["options"]["disallowedTools"]
        modes = {"currentModeId": "default", "availableModes": [{"id": "default", "name": "Manual"}, {"id": "bypassPermissions", "name": "Bypass permissions"}]}
        sessions += 1
        servers = [s["name"] for s in params["mcpServers"]]
        extra = params["mcpServers"][1:]
        send({"id": m["id"], "result": {"sessionId": "one", **({"configOptions": choices()} if full else {"modes": modes})}})
    elif method == "session/prompt":
        text = params["prompt"][0]["text"]
        if "gone" in now["model"] or text.startswith("fails"):
            if text.startswith("fails late"): say("one", "I begin.")
            send({"id": m["id"], "error": {"code": -32603, "message": "Internal error: Model unavailable: " + now["model"] if "gone" in now["model"] else "The service is busy"}})
            continue
        if text.startswith("other:"):
            call = {"toolCallId": "t", "title": text[6:], "rawInput": {"path": "x"}}
            options = [{"optionId": "always", "kind": "allow_always", "name": "a"}, {"optionId": "yes", "kind": "allow_once", "name": "b"}, {"optionId": "no", "kind": "reject_once", "name": "c"}]
            send({"id": 99, "method": "session/request_permission", "params": {"sessionId": "one", "toolCall": call, "options": options}})
            say("one", "chose " + json.loads(sys.stdin.readline())["result"]["outcome"]["optionId"])
        elif text.startswith("page:"):
            # Asks for a web page, and can't get it.
            call = {"toolCallId": "w", "title": "Fetching " + text[5:], "kind": "fetch", "rawInput": {"url": text[5:]}}
            update("one", sessionUpdate="tool_call", status="pending", **call)
            send({"id": 98, "method": "session/request_permission", "params": {"sessionId": "one", "toolCall": call, "options": [{"optionId": "yes", "kind": "allow_once", "name": "b"}, {"optionId": "no", "kind": "reject_once", "name": "c"}]}})
            sys.stdin.readline()
            update("one", sessionUpdate="tool_call_update", toolCallId="w", status="failed")
            say("one", "No page.")
        elif text == "markdown?":
            for part in MARKDOWN.splitlines(keepends=True):
                say("one", part)
        elif text.startswith("tools:"):
            for number, step in enumerate(json.loads(text[6:])):
                if isinstance(step, (int, float)):
                    time.sleep(step)
                    continue
                result = tool("tools/call", {"name": names[step[0]], "arguments": step[1]}, 10 + number)
                say("one", ("error: " if result.get("isError") else "") + result["content"][0]["text"] + "\n")
        elif text.startswith("Write a commit message"):
            say("one", "```\nGreet everyone\n```")
        elif text == "think?":
            update("one", sessionUpdate="agent_thought_chunk", content={"type": "text", "text": "**Reading the loop**\n\nThe loop looks wrong."})
            say("one", "It ends one step early.")
        elif text == "plan?":
            steps = [("Read the code", "completed"), ("Fix the bug", "in_progress"), ("Run the tests", "pending")]
            update("one", sessionUpdate="plan", entries=[{"content": c, "status": s, "priority": "medium"} for c, s in steps])
            update("one", sessionUpdate="agent_thought_chunk", content={"type": "text", "text": "The loop looks wrong."})
            update("one", sessionUpdate="usage_update", used=42000, size=200000)
            say("one", "Working on it.\n\n" + "\n\n".join(f"Line {i}" for i in range(60)))
        elif text == "edit?":
            # Changes one file and makes another, as an agent with its own tools does.
            for number, (name, old, new) in enumerate([("hello.ts", "world", "you"), ("made.ts", None, "made\n")]):
                file = pathlib.Path.cwd() / name
                diff = {"type": "diff", "path": str(file), "oldText": old, "newText": new}
                update("one", sessionUpdate="tool_call", toolCallId=f"e{number}", title=f"Edit {name}", kind="edit", status="pending", content=[diff])
                time.sleep(0.3)
                file.write_text(file.read_text().replace(old, new) if old else new)
                update("one", sessionUpdate="tool_call_update", toolCallId=f"e{number}", status="completed")
            say("one", "Done.")
        elif text == "quick?":
            # As Claude does when it asks nobody: the file is written before anyone hears of it.
            file = pathlib.Path.cwd().resolve() / "hello.ts"
            was = file.read_text()
            file.write_text("")
            diff = {"type": "diff", "path": str(file), "oldText": was, "newText": ""}
            update("one", sessionUpdate="tool_call", toolCallId="q", title="Edit hello.ts", kind="edit", status="pending", content=[diff])
            update("one", sessionUpdate="tool_call_update", toolCallId="q", status="completed")
            update("one", sessionUpdate="tool_call_update", toolCallId="q", _meta={"claudeCode": {"toolResponse": {"filePath": str(file), "originalFile": was}}})
            say("one", "Done.")
        elif text.startswith("app:"):
            # Calls the first tool of the folder's own server, which may bring a page. The server goes on running.
            s = extra[0]
            ours, server = server, subprocess.Popen([s["command"], *s["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**os.environ, **{e["name"]: e["value"] for e in s["env"]}})
            tool("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "fake", "version": "1"}}, 1)
            offered = [t["name"] for t in tool("tools/list", {}, 2)["tools"]]
            say("one", f"{offered} " + tool("tools/call", {"name": offered[0], "arguments": json.loads(text[4:])}, 3)["content"][0]["text"])
            server = ours
        elif text == "got?":
            say("one", "got: " + json.dumps(params["prompt"][1:]))
        elif text == "full?":
            say("one", "API Error: 529 Overloaded")
        elif text == "names?":
            say("one", ", ".join(sorted(names)))
        elif text == "ways?":
            say("one", "ways: " + ", ".join(("a program that knows where" if "http:" in json.dumps(s) else "a program") if "command" in s else s["url"].split(":")[0] for s in extra))
        elif text == "servers?":
            say("one", "servers: " + ", ".join(servers))
        elif text == "model?":
            say(params["sessionId"], f"{now['model']}, {now['mode']}, session {sessions}, " + " ".join(p["type"] for p in params["prompt"]))
        elif text == "own shell?":
            say("one", "off" if own_shell_off else "on")
        else:
            if text.startswith("never ask:"):
                update("one", sessionUpdate="current_mode_update", currentModeId="bypassPermissions")
                text = text[10:]
            result = tool("tools/call", {"name": names["run_in_terminal"], "arguments": {"command": text, "timeout_seconds": 2}}, 2)
            say("one", ("error: " if result.get("isError") else "") + result["content"][0]["text"])
        send({"id": m["id"], "result": {"stopReason": "end_turn"}})
