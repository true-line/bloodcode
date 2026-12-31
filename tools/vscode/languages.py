"""Writes exthub/languages.blood: the languages that VS Code knows without any extension from outside.

    python3 tools/vscode/languages.py VSCODE_CHECKOUT > exthub/languages.blood
"""
import glob, json, re, sys


def plain(text):
    """JSON without the comments and trailing commas that VS Code allows."""
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m[1] or "", text, flags=re.S)
    return re.sub(r",(\s*[\]}])", r"\1", text)


found = {}
for file in sorted(glob.glob(sys.argv[1] + "/extensions/*/package.json")):
    with open(file) as f:
        about = json.loads(plain(f.read()))
    for one in about.get("contributes", {}).get("languages", []):
        for kept, field in zip(found.setdefault(one["id"], ([], [], [])), ("extensions", "filenames", "filenamePatterns")):
            for word in one.get(field, []):
                if word.lower() not in kept:
                    kept.append(word.lower())

print("""/// The languages that VS Code knows without any extension from outside, by the end of a file's name, by
/// the whole name, or by patterns for the name or the path. Written by tools/vscode/languages.py. VS Code's licence is in VSCODE-LICENSE.txt.
namespace exthub

priv const LANGUAGES: [(str, str, str, str); %d] = [""" % sum(any(kept) for kept in found.values()))
for id, kept in sorted(found.items()):
    if any(kept):
        print('    ("%s", "%s", "%s", "%s")' % (id, *map(" ".join, kept)))
print("]")
