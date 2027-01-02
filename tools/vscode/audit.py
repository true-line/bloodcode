"""Compares VS Code's settings and commands with what BloodCode has, by name.

    python3 tools/vscode/audit.py LISTS VSCODE_DIR CALLS.json

LISTS is what registry.mjs wrote, CALLS.json what calls.py did. Run it in the repository, with `blood` on the PATH: the test "the
base set of commands is there" in app/base_tests.blood writes down our commands when the folder OURS is there.

A name that is found says nothing yet about its effect. tools/vscode/base_settings.txt holds what was looked up by hand.
"""
import collections, glob, json, os, pathlib, re, subprocess, sys

OURS = '/tmp/bloodcode-audit'
ANSWERED = re.compile(r'"(\w+)", \.\w+, "\$\$provide|"(PrepareRename)"')


def ours():
    os.makedirs(OURS, exist_ok=True)
    # Those of an earlier run would be counted if the test could not write.
    if os.path.exists(f'{OURS}/commands.txt'):
        os.remove(f'{OURS}/commands.txt')
    subprocess.run(['blood', 'test', 'app'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    return {line.strip() for line in open(f'{OURS}/commands.txt')}


def read(pattern):
    """Our code. The translations, the list behind the help in settings.json and the one of what all profiles share only name them."""
    return ''.join(pathlib.Path(f).read_text() for f in glob.glob(pattern) if not f.endswith(('_tests.blood', 'pack_words.blood', 'profiles.blood', 'setting_list.blood', 'setting_help.blood')))


def for_extensions(have):
    """Those that an extension can run: the list beside `.Run`, `App.does`, and questions to other extensions."""
    text = read('app/extensions.blood')
    found = re.search(r'let safe: Vec<str> = \[(.*?)\]', text, re.S)
    able = set(re.findall(r'"([^"]+)"', found[1])) if found else set(have)
    able |= {'vscode.open', 'vscode.diff', 'vscode.changes', 'setContext'} | set(re.findall(r'^\s+\("([\w.]+)", "', read('app/reach.blood'), re.M))
    return able | {'vscode.execute' + (a or b) for a, b in ANSWERED.findall(read('exthost/polls.blood'))}


def main(lists, root, calls):
    load = lambda name: json.load(open(f'{lists}/{name}.json'))
    have, calls = ours(), json.load(open(calls))
    able = for_extensions(have)
    palette, keys = {c['id'] for c in load('commands')}, {s['command'] for s in load('shortcuts') if not s['command'].startswith('-')}
    every = set(load('ids')) | palette
    print(f'commands: {len(every)}, ours with the same name {len(every & have)}')
    print(f'  in the palette: {len(palette)}, ours {len(palette & have)}')
    print(f'  with a shortcut on a Mac: {len(keys)}, ours {len(keys & have)}')
    used = calls['commands']
    runs = lambda c: c in able or c.endswith('.focus') or c.startswith('workbench.view.extension.')
    print(f"  run by {calls['read']} extensions: {len(used)}, they can run {sum(map(runs, used))}, and {sum(c in have and not runs(c) for c in used)} more are ours but closed to them")
    print('  missing, by how many extensions run them:', ', '.join(f'{c} {n}' for c, n in used.items() if n > 1 and not runs(c) and c not in have))
    print('  ours but closed to extensions:', ', '.join(f'{c} {n}' for c, n in used.items() if n > 1 and not runs(c) and c in have))

    text = read('app/*.blood') + read('textview/*.blood') + read('native/*.blood') + read('exthub/*.blood')
    named = set(re.findall(r'"([\w\-]+(?:\.[\w\-]+)+)"', text)) | {'zenMode.' + n for n in re.findall(r'zen_rule\(root, "(\w+)"', text)}
    base = {}
    for line in open('tools/vscode/base_settings.txt'):
        if line.strip() and not line.startswith('#'):
            name, state, *note = line.split(None, 2)
            base[name] = (state, note[0].strip() if note else '')
    core = {s['name'] for s in load('settings')}
    print(f'settings: {len(core)}, named in our code {len(core & named)}')
    theirs = collections.Counter()
    for f in glob.glob(f'{root}/extensions/*/package.json'):
        part = f.split('/')[-2]
        groups = json.load(open(f)).get('contributes', {}).get('configuration', [])
        for g in groups if isinstance(groups, list) else [groups]:
            if not part.startswith('vscode-'):
                theirs[part] += len(g.get('properties', {}))
    print('  of its built-in extensions:', ', '.join(f'{a} {b}' for a, b in theirs.most_common(9)), f'and others, {sum(theirs.values())} in all')
    states = collections.Counter(s for s, _ in base.values())
    print(f"  base set: {len(base)}, {', '.join(f'{b} {a}' for a, b in states.items())}")
    wrong = [n for n, (s, _) in base.items() if s == 'works' and n not in named]
    grown = [n for n, (s, _) in base.items() if s == 'no' and n in named]
    print('  missing:', ', '.join(n for n, (s, _) in base.items() if s == 'no'))
    print('  in part:', '; '.join(f'{n} ({note})' for n, (s, note) in base.items() if s == 'part'))
    if grown:
        print('  now named in our code, so look again:', ', '.join(grown))
    if wrong:
        sys.exit('said to work, but not named in our code any more: ' + ', '.join(wrong))


if __name__ == '__main__':
    main(*sys.argv[1:4])
