"""A tool server whose tool `show` brings a page (MCP Apps). `again` is only for the page. `DEAF=1` ignores the end of its input,
SAID names a file for what the page tells its server, and the page tries to reach the web server at NET. With `leave`
in what `show` is given it goes to AWAY itself, and only with `open` it says that it needs the two."""
import json, os, sys, time, urllib.parse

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

for line in sys.stdin:
    q = json.loads(line)
    if "id" in q: print(json.dumps({"jsonrpc": "2.0", "id": q["id"], "result": answer(q)}), flush=True)
if os.environ.get("DEAF"): time.sleep(60)
