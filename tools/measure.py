#!/usr/bin/env python3
"""Compares the memory and startup time of BloodCode's window with VS Code's. macOS only.

usage: measure.py WINDOWPROBE CODE_APP OUT_DIR

Memory is the physical footprint of every process, the figure that Activity Monitor shows. VS Code
runs with no added extensions, no saved state and no telemetry. The two are not equal yet:
BloodCode's window has none of VS Code's side bar, search, Git or extension host."""
import json, os, pathlib, re, subprocess, sys, tempfile, time

probe, app, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
work = pathlib.Path(tempfile.mkdtemp())
electron = next(p for p in (pathlib.Path(app) / "Contents/MacOS").iterdir() if os.access(p, os.X_OK))
line = "export function add(left: number, right: number): number { return left + right; } // {}\n"
files = {}
for name, size in (("small.ts", 40_000), ("large.ts", 100_000_000)):
    files[name] = work / name
    with open(files[name], "w") as f:
        f.write("".join(line.replace("{}", str(i)) for i in range(size // len(line))))


def settings():
    """A new VS Code profile."""
    home = pathlib.Path(tempfile.mkdtemp())
    (home / "data/User").mkdir(parents=True)
    (home / "data/User/settings.json").write_text(json.dumps({
        "telemetry.telemetryLevel": "off", "update.mode": "none", "workbench.startupEditor": "none",
        "security.workspace.trust.enabled": False, "extensions.autoCheckUpdates": False,
    }))
    return [str(electron), "--user-data-dir", str(home / "data"), "--extensions-dir", str(home / "ext"),
            "--skip-welcome", "--skip-release-notes", "--new-window"]


def family(root):
    """`root` and every process under it."""
    rows = [tuple(map(int, r.split())) for r in subprocess.check_output(["ps", "-axo", "pid=,ppid="], text=True).splitlines()]
    found = {root}
    while True:
        more = {p for p, parent in rows if parent in found} - found
        if not more:
            return sorted(found)
        found |= more


def footprint(pid):
    text = subprocess.run(["sudo", "footprint", str(pid)], capture_output=True, text=True).stdout
    m = re.search(r"Footprint: ([\d.]+) (B|KB|MB|GB)", text)
    return float(m[1]) * {"B": 1e-6, "KB": 1 / 1024, "MB": 1, "GB": 1024}[m[2]] if m else None


def memory(label, command, wait):
    p = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(wait)
    if p.poll() is not None:
        return f"{label}: ended early with {p.returncode}"
    parts = [(pid, footprint(pid)) for pid in family(p.pid)]
    subprocess.run(["screencapture", "-x", str(out / (re.sub(r"\W+", "-", label) + ".png"))])
    p.terminate()
    try:
        p.wait(10)
    except subprocess.TimeoutExpired:
        p.kill()
    missing = sum(1 for _, mb in parts if mb is None)
    total = sum(mb or 0 for _, mb in parts)
    return f"{label}: {total:.0f} MB in {len(parts)} processes" + (f", {missing} not measured" if missing else "")


lines = []
for name, path in files.items():
    lines.append(memory(f"BloodCode {name}", [probe, str(path)], 5))
    lines.append(memory(f"VS Code {name}", settings() + [str(path)], 25))
    print("\n".join(lines[-2:]), flush=True)
profile = settings()
for i in range(3):
    timers = work / f"timers{i}"
    try:
        subprocess.run(profile + ["--prof-append-timers", str(timers), str(files["small.ts"])], timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        pass
    lines.append(f"VS Code startup {i + 1}: " + (timers.read_text().split("\t")[0] + " ms" if timers.exists() else "no figure"))
    print(lines[-1], flush=True)
for name, path in files.items():
    r = subprocess.run([probe, str(path), "--shot", str(out / f"window-{name}.png")], capture_output=True, text=True)
    lines.append(f"BloodCode {name}\n{r.stderr.strip()}")
    print(lines[-1], flush=True)
(out / "results.txt").write_text("\n".join(lines) + "\n")
