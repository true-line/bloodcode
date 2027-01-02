#!/usr/bin/env python3
"""A stand-in for `freehand acp`, with what matters for app/freehand.blood: it runs the `pre_bash` hooks of its settings, then
`bash -lc` from its PATH, and never asks over the protocol. The prompt is the command."""
import json, os, shutil, subprocess, sys, time

FOLDER = "/"
HOME = os.environ["FREEHAND_HOME"]
if sys.argv[1:] == ["models"]:
    if not os.path.exists(HOME + "/picked") and HOME != "/home/agent/.freehand": sys.exit("not the folder of this window")
    print("claude-small  (Small)\nclaude-mythos  (Mythos)")
    sys.exit()
VERSION = os.environ["FAKE_VERSION"]
if sys.argv[1:] in (["--version"], ["update"]):
    if sys.argv[1] == "update" or not os.path.exists(VERSION):
        with open(VERSION, "w") as out: out.write("0.2.2")
    with open(VERSION) as now: print("freehand " + now.read())
    sys.exit()
if sys.argv[1:2] == ["login"]:
    with open(HOME + "/auth.json", "w") as out: json.dump({"api_keys": {"ANTHROPIC_API_KEY": "k"}}, out)
    with open(HOME + "/config.json", "w") as out: json.dump({"provider": sys.argv[2]}, out)
    sys.exit()
SETTINGS, COUNT = {}, 0


def answers():
    """The settings are read once for each conversation, and no key means no answer."""
    return SETTINGS.get("provider") != "anthropic" or "ANTHROPIC_API_KEY" in os.environ


def send(**message): print(json.dumps({"jsonrpc": "2.0", **message}), flush=True)
def update(**what): send(method="session/update", params={"sessionId": f"s{COUNT}", "update": what})


def bash(command):
    try:
        with open(os.environ["FREEHAND_HOME"] + "/config.json") as settings: hooks = json.load(settings)["hooks"]["pre_bash"]
    except (OSError, ValueError):
        hooks = []
    for hook in hooks:
        if isinstance(hook, str): hook = {"command": hook, "timeout_s": 15}
        ran = subprocess.run(hook["command"], shell=True, input=json.dumps({"event": "pre_bash", "cwd": FOLDER, "command": command}), text=True, capture_output=True, cwd=FOLDER, timeout=hook["timeout_s"])
        if ran.returncode: return "blocked by hook: " + ran.stderr.strip(), False
    ran = subprocess.run([shutil.which("bash") or shutil.which("sh") or "bash", "-lc", command], cwd=FOLDER, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return f"{ran.stdout.strip()} [exit {ran.returncode}]", ran.returncode == 0


for line in sys.stdin:
    m = json.loads(line)
    if m.get("method") == "initialize": send(id=m["id"], result={"protocolVersion": 1, "agentInfo": {"name": "freehand"}, "agentCapabilities": {}})
    elif m.get("method") == "session/new":
        FOLDER = m["params"]["cwd"]
        assert m["params"]["mcpServers"] == []
        with open(HOME + "/config.json") as settings: SETTINGS = json.load(settings)
        COUNT += 1
        os.makedirs(f"{HOME}/sessions/s{COUNT}", exist_ok=True)
        with open(f"{HOME}/sessions/s{COUNT}/config.json", "w") as out: json.dump({"provider": SETTINGS.get("provider", "openai-responses"), "model": SETTINGS.get("model", "claude-default")}, out)
        send(id=m["id"], result={"sessionId": f"s{COUNT}"})
    elif m.get("method") == "session/prompt":
        update(sessionUpdate="tool_call", toolCallId="1", title="Run it", kind="execute", status="in_progress")
        asked = m["params"]["prompt"][0]["text"]
        if asked == "which model?":
            update(sessionUpdate="agent_message_chunk", content={"type": "text", "text": f"{SETTINGS.get('provider')} {SETTINGS.get('model')} {answers()}"})
            send(id=m["id"], result={"stopReason": "end_turn"})
            continue
        # Another agent starts first. That one leaves a file here.
        if asked.startswith("later: "):
            for _ in range(600):
                if os.path.exists(FOLDER + "/programs/started"): break
                time.sleep(0.05)
        try: text, ok = bash(asked.removeprefix("later: "))
        except OSError as bad: text, ok = f"no shell: {bad.strerror}", False
        update(sessionUpdate="tool_call_update", toolCallId="1", status="completed" if ok else "failed")
        update(sessionUpdate="agent_message_chunk", content={"type": "text", "text": text})
        send(id=m["id"], result={"stopReason": "end_turn"})
