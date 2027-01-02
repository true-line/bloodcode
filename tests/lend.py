#!/usr/bin/env python3
"""Lends a terminal to an agent with `bloodcode terminal`, in a real pseudoterminal and with a window that nobody sees.

usage: lend.py BLOODCODE SHELL"""
import concurrent.futures, contextlib, fcntl, os, pathlib, pty, select, struct, subprocess, sys, tempfile, termios, time

bloodcode, shell = (str(pathlib.Path(p).resolve()) for p in sys.argv[1:3])
root = pathlib.Path(__file__).resolve().parent.parent
FAKE = [sys.executable, str(root / "tests/fake_agent.py"), "--full"]


class Terminal:
    """One of the person's own."""

    def __init__(self, home, folder, *command):
        self.text = ""
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            # Or the others would not notice that theirs is closed.
            os.closerange(3, 256)
            os.chdir(folder)
            os.environ.update(HOME=home, ZDOTDIR=home, SHELL=shell, TERM="xterm-256color", PS1="> ")
            time.sleep(0.2)
            os.execv(command[0], command)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))

    def read(self, wait=0.05):
        while select.select([self.fd], [], [], wait)[0]:
            try: got = os.read(self.fd, 65536)
            except OSError: return
            if not got: return
            self.text += got.decode(errors="replace")

    def until(self, text, most=40):
        end = time.time() + most
        while text not in self.text:
            if time.time() > end: raise AssertionError(f"never came: {text!r}, but {self.text[-1500:]!r}")
            self.read()

    def type(self, text): os.write(self.fd, text.encode())

    def close(self):
        """As when its window is closed."""
        # A case may have closed it already.
        with contextlib.suppress(OSError): os.close(self.fd)
        with contextlib.suppress(ChildProcessError): os.waitpid(self.pid, 0)


def case(steps, act, wants, two=False):
    """Runs a window through `steps` while `act` is at the terminal, and looks for `wants` in what the window prints."""
    with tempfile.TemporaryDirectory() as top:
        home, folder = f"{top}/home", os.path.realpath(top) + "/open"
        for d in (home, folder): os.mkdir(d)
        pathlib.Path(home, ".zshrc").write_text("PS1='> '\n")
        pathlib.Path(folder, "a.txt").write_text("x\n")
        keep = f"{top}/keep"
        command = [bloodcode, "--shell", shell, "--integration", str(root / "shell"), "--shot", f"{top}/shot.png", "--say", "", "--choose", "allow", *(x for s in steps for x in ("--again", s)), "--keep", keep, folder + "/a.txt", *([] if two else ["--", *FAKE])]
        programs = pathlib.Path(top, "programs")
        programs.mkdir()
        programs.joinpath("claude-agent-acp").write_text(f'#!/bin/sh\nexec {" ".join(FAKE)}\n')
        programs.joinpath("claude-agent-acp").chmod(0o755)
        window = subprocess.Popen(command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "HOME": home, "ZDOTDIR": home, **({"PATH": f"{programs}:/usr/bin:/bin"} if two else {})})
        open_ones = []

        def terminal(*words):
            t = Terminal(home, folder, bloodcode, "terminal", "--keep", keep, *words)
            open_ones.append(t)
            return t
        try:
            end = time.time() + 30
            while not list(pathlib.Path(keep, "windows").glob("*.sock")) and time.time() < end: time.sleep(0.05)
            said = ""
            act(terminal)
            said = window.communicate(timeout=90)[0]
            missing = [w for w in wants if w not in said]
            if missing: raise AssertionError(f"not there: {missing}\n{said}\n{[t.text[-1500:] for t in open_ones]}")
        except BaseException:
            window.kill()
            if not said: print(window.communicate()[0])
            raise
        finally:
            for t in open_ones: t.close()


def lent_and_back():
    def act(terminal):
        t = terminal()
        t.until("now works in this terminal")
        t.until("ran this)")
        t.until("no longer works")
        t.type("echo mine-$((40 + 2))\r")
        t.until("mine-42")
        # What is printed can't ask for it.
        t.type(r"""kept=7; printf '\e]7711;bloodcode-terminal;{"name":"","folder":"/"}\a'; echo printed-$((1 + 1))""" + "\r")
        t.until("printed-2")
        t.read(1)
        assert "Say yes" not in t.text.split("mine-42")[1], t.text
        # Control-C at the question leaves the shell alone.
        t.text = ""
        t.type(f"'{bloodcode}' terminal\r")
        t.until("Say yes in BloodCode's window")
        time.sleep(1.5)
        t.type("\x03")
        t.until("Called off")
        t.type("echo kept-$kept\r")
        t.until("kept-7")
        # Once more in the same shell, which needs no `exit`.
        t.text = ""
        t.type(f"'{bloodcode}' terminal\r")
        t.until("now works in this terminal")
        t.until("again-7")
        t.type("exit\r")
        t.until("is back in BloodCode's own terminal")
    case(["until:ask: lend to", "yes", "until:lent: to", "echo first-$((1 + 1)); pwd", "run:bloodcode.agent.takeTerminal", "gone:lent: to", "until:ask: lend to", "gone:ask: lend to", "until:ask: lend to", "yes", "until:lent: to", "echo again-$((3 + 4))", "gone:lent: to", "echo own-$((4 + 4))"], act,
         ["first-2", "This ran in the user's own terminal, in /", "again-7", "own-8", "exit status 0"])


def waits_for_the_person():
    def act(terminal):
        t = terminal()
        t.until("ran this)")
        # Typed before the prompt is there.
        t.type("echo half")
        time.sleep(5)
        t.read()
        assert "late-3" not in t.text and t.text.count("ran this") == 1, t.text
        t.type("way\r")
        t.until("halfway\r\n")
        t.until("late-3")
    case(["until:ask: lend to", "yes", "until:lent: to", "sleep 1.5; echo", "echo late-$((1 + 2))"], act, ["late-3"])


def closed_while_it_runs():
    def act(terminal):
        t = terminal()
        t.until("ran this)")
        time.sleep(0.5)
        t.close()
        # So that the window gets to say that it waits.
        time.sleep(3)
        t = terminal()
        # Another terminal of the same program, and only one agent waits for its own.
        t.until("now works in this terminal")
        t.until("back-6")
    case(["until:ask: lend to", "yes", "until:lent: to", "sleep 20; echo never-$((1 + 1))", "until:waits for its terminal, bloodcode terminal", "until:lent: to", "echo back-$((3 + 3))"], act, ["so it was stopped and is not done", "back-6"])


def no_is_no():
    def act(terminal):
        t = terminal()
        t.until("The answer in BloodCode was no.")
        t = terminal("nobody")
        t.until("There is no agent called nobody")
        t = terminal()
        t.until("now works")
    case(["until:ask: lend to", "reply:no", "until:ask: lend to", "yes", "until:lent: to", "echo end-$((1 + 8))"], act, ["end-9"])


def not_from_an_agent():
    def act(terminal): pass
    case([f"'{bloodcode}' terminal --keep ../keep; echo code $?"], act, ["This terminal belongs to BloodCode", "code 1"])


def each_agent_has_its_own():
    def act(terminal):
        # By name, until both are there.
        while "The answer in BloodCode was no." not in (t := terminal("claude 2")).text:
            end = time.time() + 20
            while not any(w in t.text for w in ("o agent", "was no.")) and time.time() < end: t.read()
            if "was no." in t.text: break
            time.sleep(0.5)
        one = terminal()
        one.until("Which one? 1 to 2: ")
        one.type("2\r")
        one.until("Claude 2 now works in this terminal")
        other = terminal()
        other.until("Claude now works in this terminal")
        none = terminal()
        none.until("No agent in BloodCode can use this terminal now")
        one.until("second-4")
        other.until("first-6")
        # An agent that is closed gives its terminal back.
        other.until("Claude no longer works in this terminal")
        other.read(), one.read()
        assert "first-6" not in one.text and "second-4" not in other.text
    case(["run:bloodcode.agent.choose", "take:0", "say-it?", "run:bloodcode.agent.another", "take:0", "again?", "until:ask: lend to Claude 2", "reply:no", "until:ask: lend to Claude 2", "yes", "until:ask: lend to Claude in", "yes", "until:lent: to Claude\n", "echo second-$((2 + 2))", "run:bloodcode.agent.previous", "echo first-$((3 + 3))", "run:bloodcode.agent.close", "gone:lent: to Claude\n"], act, ["second-4"], two=True)


bad = 0
cases = [lent_and_back, waits_for_the_person, closed_while_it_runs, no_is_no, each_agent_has_its_own, not_from_an_agent]
only = os.environ.get("ONLY", "")
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    runs = [(c.__name__, pool.submit(c)) for c in cases if only in c.__name__]
    for name, run in runs:
        try: run.result(); print("ok  ", name.replace("_", " "))
        except Exception as e: bad += 1; print("FAIL", name.replace("_", " "), type(e).__name__, e)
sys.exit(bad)
