#!/usr/bin/env python3
"""Checks the whole window without showing it: the agent asks, the person allows or refuses, and the
command runs in the terminal on screen.

usage: window.py BLOODCODE SHELL [PICTURES_DIR]"""
import pathlib, subprocess, sys, tempfile

bloodcode, shell = sys.argv[1:3]
root = pathlib.Path(__file__).resolve().parent.parent
out = pathlib.Path(sys.argv[3] if len(sys.argv) > 3 else tempfile.mkdtemp())
out.mkdir(parents=True, exist_ok=True)

CASES = [
    ("an allowed command runs", "allow", "echo $TERM_PROGRAM; false", ["end: exit status 1", "text: bloodcode\n\n[exit status 1]"], 1),
    ("a refused command does not", "refuse", "touch ran", ["end: refused", "text: error: The person refused this command."], 1),
    ("a file that a command changed is reloaded", "allow", "echo changed > hello.ts", ["end: exit status 0", "tab: hello.ts, 8 bytes"], 1),
    ("a slow command is not waited for", "allow", "sleep 30", ["end: no exit status yet", "text: [no exit status yet]"], 1),
    ("a control character is refused without asking", "allow", "echo \x1b[201~", ["end: not run", "control character at byte 5"], 0),
    ("the agent keeps its terminal when another opens", "allow", "kept=yes", ["text: kept is yes\n\n[exit status 0]"], 2, "echo kept is $kept"),
    ("the agent's own shell is off", "allow", "own shell?", ["text: off"], 0),
    ("an answer's Markdown is drawn", "allow", "markdown?", ["text: ## What changed", "> Nothing was pushed."], 0),
    ("a command allowed for the session is not asked about again", "session", "echo once", ["by: you allowed it for this session"], 1, "echo once"),
    ("another command still is", "session", "echo once", ["by: you allowed it for this session"], 2, "echo once "),
    ("so is the same command in another folder", "session", "cd ..", ["by: you allowed it for this session"], 2, "cd .."),
    ("nobody is asked when the agent never asks", "refuse", "never ask:echo $TERM_PROGRAM", ["end: exit status 0", "text: bloodcode\n\n[exit status 0]"], 0),
    ("another tool is asked about and allowed once", "allow", "other:rm x # bloodcode: run_in_terminal", ["text: chose yes"], 1),
    ("another tool can be refused", "refuse", "other:Write", ["text: chose no"], 1),
]
bad = 0
for number, (name, choice, say, wants, cards, *again) in enumerate(CASES):
    with tempfile.TemporaryDirectory() as folder:
        file = pathlib.Path(folder, "hello.ts")
        file.write_text("export const hello = 'world';\n")
        shot = out / f"case{number}.png"
        command = [bloodcode, "--shell", shell, "--integration", str(root / "shell"), "--shot", str(shot), "--say", say, "--choose", choice, *(["--again", *again] if again else []), str(file), "--", sys.executable, str(root / "tests/fake_agent.py")]
        run = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=120)
        asked = len(list(out.glob(f"case{number}.png.card*.png")))
        ok = run.returncode == 0 and all(w in run.stdout for w in wants) and asked == cards and shot.stat().st_size > 0 and not pathlib.Path(folder, "ran").exists()
        print("ok  " if ok else "FAIL", name, "" if ok else f"\n  exit {run.returncode}, {asked} cards\n{run.stdout}{run.stderr}")
        bad += not ok
sys.exit(bad > 0)
