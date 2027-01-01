"""The signs of icon fonts that come along with the extension host.

    python3 tests/glyphs.py HOST_DIR

HOST_DIR is what tools/exthost/build.sh made. The fonts for this are made here: a box with a hole as sign f101.
"""
import os, re, struct, subprocess, sys, tempfile, zlib

host = sys.argv[1]


def tables(points, ends):
    flat = b"".join(struct.pack(">h", points[i][k] - (points[i - 1][k] if i else 0)) for k in (0, 1) for i in range(len(points)))
    glyph = struct.pack(">5h", len(ends), 0, 0, 1000, 1000) + b"".join(struct.pack(">H", e) for e in ends) + b"\0\0" + bytes(1 if p[2] else 0 for p in points) + flat
    glyph += b"\0" * (-len(glyph) % 4)
    segments = struct.pack(">7H", 4, 32, 0, 4, 4, 1, 0) + struct.pack(">2H", 0xF101, 0xFFFF) + b"\0\0" + struct.pack(">2H", 0xF101, 0xFFFF) + struct.pack(">2H", (1 - 0xF101) & 0xFFFF, 1) + b"\0" * 4
    return {
        b"cmap": struct.pack(">HHHHI", 0, 1, 3, 1, 12) + segments,
        b"glyf": glyph,
        b"head": b"\0" * 18 + struct.pack(">H", 1000) + b"\0" * 30 + struct.pack(">hh", 1, 0),
        b"hhea": struct.pack(">Ihh", 0x10000, 1000, 0) + b"\0" * 26 + struct.pack(">H", 2),
        b"hmtx": struct.pack(">HhHh", 1000, 0, 1000, 0),
        b"loca": struct.pack(">3I", 0, 0, len(glyph)),
    }


def plain(t):
    head, body = struct.pack(">I4H", 0x10000, len(t), 0, 0, 0), b""
    for name, data in sorted(t.items()):
        head += name + struct.pack(">3I", 0, 12 + 16 * len(t) + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    return head + body


def woff(t):
    head, body = b"wOFF" + struct.pack(">I", 0x10000) + b"\0" * 4 + struct.pack(">H", len(t)) + b"\0" * 30, b""
    for name, data in sorted(t.items()):
        small = min(data, zlib.compress(data), key=len)
        head += name + struct.pack(">4I", 44 + 20 * len(t) + len(body), len(small), len(data), 0)
        body += small + b"\0" * (-len(small) % 4)
    return head + body


def draw(font, sign="f101"):
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/font", "wb").write(font)
        # Homebrew's path to it goes through a link.
        os.symlink(os.path.abspath(host), f"{d}/host")
        r = subprocess.run(["node", f"{d}/host/glyphs.mjs", f"{d}/font", sign, f"{d}/out.svg"], capture_output=True, text=True, timeout=60)
        made = open(f"{d}/out.svg").read() if os.path.exists(f"{d}/out.svg") else None
        assert (r.returncode == 0) == (made is not None), r.stderr
        return made


box = tables([(0, 0, 1), (0, 1000, 1), (1000, 1000, 1), (1000, 0, 1), (250, 250, 1), (750, 250, 1), (750, 750, 1), (250, 750, 1)], [3, 7])
want = 'viewBox="0 -1000 1000 1000"><path d="M0 0L0 -1000L1000 -1000L1000 0ZM250 -250L750 -250L750 -750L250 -750Z"/>'
for kind in (plain, woff):
    got = draw(kind(box))
    assert got and want in got.replace("-0", "0"), got
# Only points that are off the line: a round sign, which starts between two of them.
got = draw(plain(tables([(0, 0, 0), (0, 1000, 0), (1000, 1000, 0), (1000, 0, 0)], [3])))
assert got and re.search(r'd="M500 -?0Q0 -?0 0 -500Q0 -1000 500 -1000Q1000 -1000 1000 -500Q1000 -?0 500 -?0Z"', got), got
font = plain(box)
assert draw(font, "f102") is None and draw(font, "x") is None and draw(b"") is None
for at in range(0, len(font), 7):
    assert draw(font[:at]) is None or at > len(font) - 8, at
for name in ("github", "git-pull-request", "notebook", "add", "gist-new"):
    assert "<svg" in open(f"{host}/codicons/{name}.svg").read(), name
assert "Attribution 4.0" in open(f"{host}/codicons/LICENSE", encoding="utf-8-sig").read()
print("ok")
