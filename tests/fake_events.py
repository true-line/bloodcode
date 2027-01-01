"""A tool server with two kinds of events (the extension Events of MCP): `mail.received` comes by itself, and `tick` is asked for.
As a program it talks over its input and output, and `serve()` starts one on the web. A new subscription gets one event. One
that goes on from there gets that event once more and then a new one, and with LOST=1 it hears that some are missing.
`serve_older()` starts one that speaks an older revision, takes no streams, and wants a sign-in, with keys that soon run out."""
import base64, hashlib, http.server, json, os, secrets, sys, threading, time, urllib.parse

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


class Older(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a): pass

    def say(self, status, body=None, **heads):
        text = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        for k, v in {"Content-Type": "application/json", "Content-Length": str(len(text)), **heads}.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(text)

    def do_GET(self):
        s, at = self.server, urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(at.query))
        if at.path == "/.well-known/oauth-protected-resource": return self.say(200, {"resource": f"{s.base}/mcp", "authorization_servers": [s.base], "scopes_supported": ["mcp"]})
        if at.path == "/.well-known/oauth-authorization-server":
            return self.say(200, {"issuer": s.base, "authorization_endpoint": f"{s.base}/authorize", "token_endpoint": f"{s.base}/token", "registration_endpoint": f"{s.base}/register", "code_challenge_methods_supported": ["S256"], "token_endpoint_auth_methods_supported": ["none"], "authorization_response_iss_parameter_supported": True})
        if at.path == "/authorize" and s.clients.get(q.get("client_id")) == q.get("redirect_uri") and q.get("resource") == f"{s.base}/mcp" and q.get("code_challenge_method") == "S256":
            s.codes[code := secrets.token_urlsafe(8)] = q
            return self.say(302, Location=f"{q['redirect_uri']}?{urllib.parse.urlencode({'code': code, 'state': q['state'], 'iss': s.base})}")
        return self.say(404)

    def do_POST(self):
        s, text = self.server, self.rfile.read(int(self.headers["Content-Length"])).decode()
        if self.path == "/register":
            s.clients[name := secrets.token_hex(4)] = json.loads(text)["redirect_uris"][0]
            return self.say(201, {"client_id": name, "token_endpoint_auth_method": "none"})
        if self.path == "/token":
            q = dict(urllib.parse.parse_qsl(text))
            if q["grant_type"] == "refresh_token": fits = q["refresh_token"] == s.renews
            else:
                asked = s.codes.pop(q["code"], {})
                fits = asked.get("redirect_uri") == q["redirect_uri"] and asked["code_challenge"] == base64.urlsafe_b64encode(hashlib.sha256(q["code_verifier"].encode()).digest()).rstrip(b"=").decode()
            if not fits or q["resource"] != f"{s.base}/mcp": return self.say(400, {"error": "invalid_grant"})
            # The first key is good for a few requests only, and the next one comes from a new word each time.
            s.given += 1
            s.key, s.left, s.renews = secrets.token_hex(8), 5 if s.given == 1 else 1000, secrets.token_hex(8)
            return self.say(200, {"access_token": s.key, "token_type": "Bearer", "expires_in": 900, "refresh_token": s.renews})
        if self.headers["Authorization"] != f"Bearer {s.key}" or s.left == 0: return self.say(401, {"error": "invalid_token"}, WWW_Authenticate=f'Bearer resource_metadata="{s.base}/.well-known/oauth-protected-resource"')
        s.left -= 1
        q = json.loads(text)
        if s.tools: return s.tools(self, q)
        fault = lambda code: self.say(200, {"jsonrpc": "2.0", "id": q.get("id"), "error": {"code": code, "message": "no"}})
        if q["method"] == "server/discover": return fault(-32601)
        if q["method"] == "initialize":
            s.session = secrets.token_hex(4)
            return self.say(200, {"jsonrpc": "2.0", "id": q["id"], "result": {"protocolVersion": "2025-06-18", "capabilities": {"extensions": {"io.modelcontextprotocol/events": {}}}, "serverInfo": {"name": "mail", "version": "1"}}}, Mcp_Session_Id=s.session)
        if self.headers["Mcp-Session-Id"] != s.session: return self.say(404)
        if self.headers["MCP-Protocol-Version"] != "2025-06-18": return self.say(400)
        if q["method"] == "notifications/initialized": return self.say(202)
        if q["method"] == "events/stream": return fault(-32025)
        if q["method"] == "events/list": return self.say(200, {"jsonrpc": "2.0", "id": q["id"], "result": {"events": [{"name": "build", "delivery": ["push", "poll"], "inputSchema": {"type": "object"}}]}})
        # The event comes only once the first key has run out.
        if s.given > 1 and q["params"]["cursor"] == "c0": return answer({**q, "method": "events/poll"}, lambda m: self.say(200, m))
        return self.say(200, {"jsonrpc": "2.0", "id": q["id"], "result": {"resultType": "complete", "events": [], "cursor": q["params"]["cursor"] or "c0", "nextPollMs": 100}})


def serve_older(tools=None):
    """`tools` answers all that is signed in, in place of the events."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Older)
    server.daemon_threads, server.tools = True, tools
    server.base, server.clients, server.codes, server.key, server.left, server.renews, server.given, server.session = f"http://127.0.0.1:{server.server_port}", {}, {}, "", 0, "", 0, ""
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"{server.base}/mcp"


if __name__ == "__main__":
    for line in sys.stdin: answer(json.loads(line), lambda m: print(json.dumps(m), flush=True))
