#!/usr/bin/env python3
"""A stand-in for the Anthropic Messages API, so agents can be tested without an account.

usage: fake_model.py PORT

It first asks for the `run_in_terminal` tool, then repeats what the tool returned. It proves how an
agent, BloodCode and the shell fit together. It says nothing about how a real model behaves."""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COMMAND = "echo from-$TERM_PROGRAM-zsh-$ZSH_VERSION; git worktree list | wc -l"


def reply(body):
    last = body["messages"][-1]["content"]
    results = [b for b in last if b.get("type") == "tool_result"] if isinstance(last, list) else []
    if results:
        content = results[-1]["content"]
        text = content if isinstance(content, str) else "".join(b.get("text", "") for b in content)
        return {"type": "text", "text": "The terminal said: " + text}, "end_turn"
    tool = next((t["name"] for t in body.get("tools", []) if t["name"].endswith("run_in_terminal")), None)
    if tool:
        return {"type": "tool_use", "id": "toolu_1", "name": tool, "input": {"command": COMMAND}}, "tool_use"
    return {"type": "text", "text": "no terminal tool; saw " + ",".join(t["name"] for t in body.get("tools", []))}, "end_turn"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args): pass

    def send(self, kind, data):
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self): self.send("application/json", b'{"data":[],"has_more":false}')
    def do_HEAD(self): self.send("application/json", b"")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        if "count_tokens" in self.path:
            return self.send("application/json", b'{"input_tokens":10}')
        block, stop = reply(body)
        usage = {"input_tokens": 10, "output_tokens": 5}
        message = {"id": "msg_1", "type": "message", "role": "assistant", "model": body.get("model", "x"), "content": [block], "stop_reason": stop, "stop_sequence": None, "usage": usage}
        if not body.get("stream"):
            return self.send("application/json", json.dumps(message).encode())
        if block["type"] == "text":
            start, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": block["text"]}
        else:
            start, delta = {**block, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
        events = [
            {"type": "message_start", "message": {**message, "content": [], "stop_reason": None}},
            {"type": "content_block_start", "index": 0, "content_block": start},
            {"type": "content_block_delta", "index": 0, "delta": delta},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": usage},
            {"type": "message_stop"},
        ]
        self.send("text/event-stream", "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode())


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
