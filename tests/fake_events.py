"""A tool server with two kinds of events (the extension Events of MCP): `mail.received` comes by itself, and `tick` is asked for.
As a program it talks over its input and output, and `serve()` starts one on the web. A new subscription gets one event. One
that goes on from there gets that event once more and then a new one, and with LOST=1 it hears that some are missing."""
import http.server, json, os, sys, threading, time

KINDS = [
    {"name": "mail.received", "title": "Mail", "description": "New mail", "delivery": ["push", "webhook"],
     "inputSchema": {"type": "object", "properties": {"box": {"type": "string", "description": "Which box"}}, "required": ["box"]}},
    {"name": "tick", "delivery": ["poll"], "inputSchema": {"type": "object"}},
    {"name": "hook", "delivery": ["webhook"]},
]


def event(n, p):
    return {"eventId": f"e{n}", "name": p["name"], "timestamp": "2027-01-01T00:00:00Z", "data": {"subject": f"Hello {n} in {(p.get('arguments') or {}).get('box', p['name'])}".replace("Hello 1 ", "Hello ")}, "cursor": f"c{n}"}


def answer(q, send):
    """Sends all that belongs to the question `q`, and gives back whether a stream stays open."""
    p = q.get("params") or {}
    method, cursor = q["method"], p.get("cursor")
    done = lambda **result: send({"jsonrpc": "2.0", "id": q["id"], "result": {"resultType": "complete", **result}})
    if method == "server/discover":
        done(supportedVersions=["2026-07-28"], capabilities={"tools": {}, "extensions": {"io.modelcontextprotocol/events": {}}}, serverInfo={"name": "mail", "version": "1"})
    elif method == "events/list":
        done(events=KINDS)
    elif method == "events/poll":
        if cursor is None: done(events=[], cursor="c0", nextPollMs=100)
        elif cursor == "c0": done(events=[event(1, p)], cursor="c1", nextPollMs=100)
        else: done(events=[], cursor=cursor, nextPollMs=1000)
    elif method == "events/stream":
        def tell(what, **more):
            send({"jsonrpc": "2.0", "method": f"notifications/events/{what}", "params": {**more, "_meta": {"io.modelcontextprotocol/subscriptionId": q["id"]}}})
        tell("active", cursor=cursor or "c0", truncated=cursor is not None and "LOST" in os.environ, heartbeatMs=15000)
        for n in ([1] if cursor is None else [1, 2]): tell("event", **event(n, p))
        return True
    elif "id" in q:
        send({"jsonrpc": "2.0", "id": q["id"], "error": {"code": -32601, "message": "Method not found"}})
    return False


class Web(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a): pass

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        fits = self.headers["X-Key"] == "k" and self.headers["Mcp-Method"] == q["method"] and self.headers["MCP-Protocol-Version"] == "2026-07-28"
        self.send_response(200 if fits else 400)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        if not fits: return
        def send(m):
            self.wfile.write(f"data: {json.dumps(m)}\n\n".encode())
            self.wfile.flush()
        try:
            stays = answer(q, send)
            while stays:
                time.sleep(0.2)
                self.wfile.write(b": still here\n\n")
        except OSError: pass  # Whoever listened has gone, which is how a stream ends.


def serve():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/mcp"


if __name__ == "__main__":
    for line in sys.stdin: answer(json.loads(line), lambda m: print(json.dumps(m), flush=True))
