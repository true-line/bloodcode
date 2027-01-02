"""Writes app/pack_words.blood: where VS Code's language packs have the texts that BloodCode shows.

    python3 tools/vscode/words.py VSCODE_CHECKOUT PACK_FOLDER... > app/pack_words.blood

Each PACK_FOLDER is an unpacked language pack, `extension/` in its .vsix. VS Code often has the same English under several names.
The one whose translation most of the others share, in most packs, is taken. The texts for Git and for
merge conflicts are those of VS Code's own extensions for them. Small words that are in the file already stay there, such as "{0} days ago".
"""
import collections, glob, json, os, re, sys

here = os.path.dirname(os.path.abspath(__file__)) + "/../../"
source = sys.argv[1] + "/src/"
packs = []
for folder in sys.argv[2:]:
    with open(folder + "/translations/main.i18n.json") as f:
        packs.append(json.load(f)["contents"])
TEXT = r"""("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)"""
CALL = re.compile(r"\blocalize2?\(\s*(?:\{\s*key:\s*" + TEXT + r".*?\}|" + TEXT + r")\s*,\s*" + TEXT, re.S)


def plain(text):
    """Without the letter for the keyboard, which packs for Chinese and Japanese have in brackets."""
    return re.sub(r"\s*\(&&.\)", "", text).replace("&&", "").replace("…", "...")


def said(text):
    return text[1:-1].replace("\\'", "'").replace('\\"', '"').replace("\\n", "\n")


english = collections.defaultdict(list)
for file in sorted(glob.glob(source + "vs/**/*.ts", recursive=True)):
    if "/test/" in file:
        continue
    module = file[len(source):-3]
    with open(file) as f:
        for a, b, text in CALL.findall(f.read()):
            key = (a or b)[1:-1]
            if all(key in p.get(module, {}) for p in packs):
                english[plain(said(text))].append((module, key))

# Two of VS Code's own extensions have their texts in files of their own: those of commands by name, and Git's others by their
# English. Each calls its first part `package`, so all but Git's goes by the extension's name too.
for name, part in (("git", "package"), ("merge-conflict", "vscode.merge-conflict/package")):
    with open(sys.argv[1] + "/extensions/" + name + "/package.nls.json") as f:
        for key, text in json.load(f).items():
            english[plain(text if isinstance(text, str) else text["message"])].append((part, key))
    for p, folder in zip(packs, sys.argv[2:]):
        with open(folder + "/translations/extensions/vscode." + name + ".i18n.json") as f:
            texts = json.load(f)["contents"]
        p[part] = texts["package"]
        if name == "git":
            p["bundle"] = texts["bundle"]
for key in packs[0]["bundle"]:
    english[plain(key)].append(("bundle", key))
own = ("package", "bundle", "vscode.merge-conflict/package")
for text in list(english):
    places = [(m, k) for m, k in english[text] if all(k in p.get(m, {}) for p in packs)]
    # What VS Code itself has goes first.
    english[text] = [x for x in places if x[0] not in own] or places

ours = set()
for file in sorted(glob.glob(here + "app/*.blood") + glob.glob(here + "textview/*.blood") + [here + "extstore/gifts.blood"]):
    if file.endswith("_tests.blood") or file.endswith("pack_words.blood"):
        continue
    with open(file) as f:
        code = re.sub(r"^\s*//.*", "", f.read(), flags=re.M)
    for text in re.findall(r'"((?:[^"\\]|\\.)*)"', code):
        text = said('"' + text + '"')
        ours.update([text, *text.split(": ", 1), *(text.split("/") if text[:1].isupper() else [])])

with open(here + "app/pack_words.blood") as f:
    kept = {row[2]: tuple(row[:2]) for row in (json.loads("[" + x + "]") for x in re.findall(r"^    \((.*)\)$", f.read().replace("$$", "$"), re.M))}

rows = []
for text in sorted(ours):
    # A word in small letters is a name in the code far more often than something to read.
    if not re.search(r"[A-Z]", text) and text not in kept or not english.get(text):
        continue
    places = english[text]
    if text in kept and kept[text] in places and not re.search(r"[A-Z]", text):
        places = [kept[text]]
    votes = collections.Counter()
    for p in packs:
        words = collections.Counter(plain(p[m][k]) for m, k in places)
        for at in places:
            votes[at] += words[plain(p[at[0]][at[1]])]
    module, key = max(places, key=lambda at: votes[at])
    rows.append((module, key, text))

print("""/// Where VS Code's language packs have the texts that BloodCode shows: the file, the name in it, and the English. Written by
/// tools/vscode/words.py. VS Code's licence is in VSCODE-LICENSE.txt.
namespace bloodcode

pub const PACK_WORDS: [(str, str, str); %d] = [""" % len(rows))
for row in sorted(rows):
    print("    (%s)" % ", ".join(json.dumps(x, ensure_ascii=False).replace("$", "$$") for x in row))
print("]")
