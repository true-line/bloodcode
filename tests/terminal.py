#!/usr/bin/env python3
"""Drives `agentterm` as an agent would and checks what its terminal tool returns.

usage: terminal.py AGENTTERM SHELL"""
import json, pathlib, subprocess, sys, tempfile

agentterm, shell = sys.argv[1:3]
integration = pathlib.Path(__file__).resolve().parent.parent / "shell"
folder = tempfile.mkdtemp()
server = subprocess.Popen([agentterm, shell, str(integration), folder], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
count = 0


def send(message):
    server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
    server.stdin.flush()


def ask(method, params):
    global count
    count += 1
    send({"id": count, "method": method, "params": params})
    return json.loads(server.stdout.readline())


def run(command, seconds=20):
    reply = ask("tools/call", {"name": "run_in_terminal", "arguments": {"command": command, "timeout_seconds": seconds}})
    return reply["result"]["content"][0]["text"]


ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})
send({"method": "notifications/initialized"})

CASES = [
    ("state is kept", "X=5; echo set", "set\n\n[exit status 0]"),
    ("the exit status is reported", "echo $X; false", "5\n\n[exit status 1]"),
    ("the folder is kept", "cd /", "\n[exit status 0]"),
    ("the folder was kept", "pwd", "/\n\n[exit status 0]"),
    ("several lines are one command", "for i in 1 2; do\n\techo \"n $i\"\ndone", "n 1\nn 2\n\n[exit status 0]"),
    ("colours are removed", "print -P '%F{red}r%f'", "r\n\n[exit status 0]"),
    ("a forged mark is ignored", "print -n '\\e]133;D;0;bad\\a'; (exit 7)", "\n[exit status 7]"),
    ("the secret and our ZDOTDIR do not leak", "echo \"$BLOODCODE_MARK-$BLOODCODE_ZDOTDIR-\"", "--\n\n[exit status 0]"),
    ("a control character is refused", "echo x\x1b[201~", "The command has a control character at byte 6."),
]
bad = 0
for name, command, want in CASES:
    got = run(command)
    print("ok  " if got == want else "FAIL", name, "" if got == want else f"\n  want {want!r}\n  got  {got!r}")
    bad += got != want
got = run("sleep 30", 1)
print("ok  " if got == "\n[no exit status after 1 s]" else "FAIL", "a slow command times out", repr(got))
bad += got != "\n[no exit status after 1 s]"
server.stdin.close()
server.wait(10)
sys.exit(bad > 0)
