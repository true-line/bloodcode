"""A tool server whose tool `show` brings a page (MCP Apps). `again` is only for the page. `DEAF=1` ignores the end of its input,
SAID names a file for what the page tells its server, and the page tries to reach the web server at NET. With `leave`
in what `show` is given it goes to AWAY itself, and only with `open` it says that it needs the two."""
import http.server, json, os, sys, threading, time, urllib.parse

PAGE = """<!doctype html><body><h1 id=t>waiting</h1><input id=i style="width:90%;height:200px"><script>
let n = 0; const ask = (method, params) => parent.postMessage({jsonrpc: "2.0", id: ++n, method, params}, "*");
const tell = words => ask("resources/read", {uri: "ui://said/" + encodeURIComponent(words)});
const net = "NET", away = "AWAY";
addEventListener("message", async e => { if (e.data.method == "ui/notifications/tool-result") {
    t.textContent = e.data.params.content[0].text;
    let apart = "apart"; try { if (parent.document) apart = "together"; } catch { }
    new Image().src = net + "/image";
    const got = await fetch(net + "/fetch", {mode: "no-cors"}).then(() => "open", () => "shut");
    tell(`${t.textContent}, ${apart}, net ${got}`);
    // This ends the page, also when it gets nowhere.
    if (t.textContent.includes("leave")) setTimeout(() => location = away, 1000); }
  if (e.data.id == 1) parent.postMessage({jsonrpc: "2.0", method: "ui/notifications/initialized", params: {}}, "*"); });
i.oninput = () => tell("typed " + i.value);
ask("ui/initialize", {protocolVersion: "2026-01-26", appInfo: {name: "chart", version: "1"}, appCapabilities: {}});
</script>""".replace("NET", os.environ.get("NET", "http://127.0.0.1:9")).replace("AWAY", os.environ.get("AWAY", "https://127.0.0.1:9"))
open_net = {}
TOOLS = [
    {"name": "show", "title": "Chart", "inputSchema": {"type": "object"}, "_meta": {"ui": {"resourceUri": "ui://chart"}}},
    {"name": "again", "inputSchema": {"type": "object"}, "_meta": {"ui": {"visibility": ["app"]}}},
    {"name": "plain", "inputSchema": {"type": "object"}},
]

def answer(q):
    m, p = q["method"], q.get("params") or {}
    if m == "tools/call":
        open_net.clear()
        if (p.get("arguments") or {}).get("open"): open_net.update({"connectDomains": [os.environ["NET"]], "resourceDomains": [os.environ["NET"]], "frameDomains": [os.environ["AWAY"]]})
    if m == "initialize":
        return {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "chart", "version": "1"}, "seen": p.get("capabilities")}
    if m == "tools/list": return {"tools": TOOLS}
    if m == "tools/call": return {"content": [{"type": "text", "text": f"{p['name']} {json.dumps(p.get('arguments'))}" + "x" * int((p.get("arguments") or {}).get("size", 0))}]}
    if m == "resources/read" and p["uri"].startswith("ui://said/"):
        if "SAID" in os.environ:
            with open(os.environ["SAID"], "a") as said: said.write(urllib.parse.unquote(p["uri"][10:]) + "\n")
        return {"contents": []}
    if m == "resources/read": return {"contents": [{"uri": p["uri"], "mimeType": "text/html;profile=mcp-app", "text": PAGE, "_meta": {"ui": {"csp": open_net}}}]}
    return None

class Web(http.server.BaseHTTPRequestHandler):
    """The same server on the web, with a session. `signs_in` wants a sign-in, and `forgets` loses the session once."""
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def say(self, status, body=b"", **heads):
        self.send_response(status)
        for k, v in {**heads, "Content-Length": str(len(body))}.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.server.seen.append(("GET", "")); self.say(405)
    def do_DELETE(self): self.server.seen.append(("DELETE", self.headers["Mcp-Session-Id"])); self.say(200)
    def do_POST(self): self.take(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
    def take(self, q):
        s = self.server; m = q.get("method", ""); s.seen.append((m, self.headers["Mcp-Session-Id"]))
        if s.signs_in or self.headers["X-Key"] != "k": self.say(401, WWW_Authenticate="Bearer"); return
        if m == "initialize":
            s.session = f"s{len(s.seen)}"
            self.say(200, json.dumps({"jsonrpc": "2.0", "id": q["id"], "result": answer(q)}).encode(), Content_Type="application/json", Mcp_Session_Id=s.session); return
        if not self.headers["Mcp-Session-Id"]: self.say(400, b'{"jsonrpc":"2.0","error":{"code":-32000,"message":"No session"},"id":null}', Content_Type="application/json"); return
        if s.forgets and m == "tools/call": s.forgets = False; s.session = ""
        if self.headers["Mcp-Session-Id"] != s.session: self.say(404); return
        if "id" not in q: self.say(202); return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
        self.wfile.write(f"event: message\ndata: {json.dumps({'jsonrpc': '2.0', 'id': q['id'], 'result': answer(q)})}\n\n".encode())

def serve(signs_in=False, forgets=False):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web)
    s.daemon_threads, s.signs_in, s.forgets, s.session, s.seen = True, signs_in, forgets, "", []
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_port}/mcp"

def behind_a_sign_in():
    """The same behind the sign-in of `fake_events.serve_older`, whose first key is good for five requests."""
    import fake_events
    def take(h, q):
        s = h.server
        if not hasattr(s, "seen"): s.signs_in, s.forgets, s.seen = False, False, []
        h.__class__ = type("Both", (Web,), {})
        try: h.take(q)
        finally: h.__class__ = fake_events.Older
    return fake_events.serve_older(take)

if __name__ == "__main__":
    for line in sys.stdin:
        q = json.loads(line)
        if "id" in q: print(json.dumps({"jsonrpc": "2.0", "id": q["id"], "result": answer(q)}), flush=True)
    if os.environ.get("DEAF"): time.sleep(60)
