#!/usr/bin/env python3
"""A small Agent Client Protocol agent with no model behind it.

It treats each prompt as a command: it starts the tool server the editor gave it, runs the prompt with
`run_in_terminal`, and says what came back. A prompt that starts with "other:" asks for permission to
use a different tool instead."""
import json, subprocess, sys

server = None


def send(message, to=sys.stdout):
    to.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
    to.flush()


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
        send({"id": m["id"], "result": {"protocolVersion": 1, "agentInfo": {"name": "fake", "version": "1"}}})
    elif method == "session/new":
        s = params["mcpServers"][0]
        server = subprocess.Popen([s["command"], *s["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        tool("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "fake", "version": "1"}}, 1)
        send({"method": "notifications/initialized"}, server.stdin)
        send({"id": m["id"], "result": {"sessionId": "one"}})
    elif method == "session/prompt":
        text = params["prompt"][0]["text"]
        if text.startswith("other:"):
            call = {"toolCallId": "t", "title": text[6:], "rawInput": {"path": "x"}}
            options = [{"optionId": "always", "kind": "allow_always", "name": "a"}, {"optionId": "yes", "kind": "allow_once", "name": "b"}, {"optionId": "no", "kind": "reject_once", "name": "c"}]
            send({"id": 99, "method": "session/request_permission", "params": {"sessionId": "one", "toolCall": call, "options": options}})
            say("one", "chose " + json.loads(sys.stdin.readline())["result"]["outcome"]["optionId"])
        else:
            result = tool("tools/call", {"name": "run_in_terminal", "arguments": {"command": text, "timeout_seconds": 2}}, 2)
            say("one", ("error: " if result.get("isError") else "") + result["content"][0]["text"])
        send({"id": m["id"], "result": {"stopReason": "end_turn"}})
