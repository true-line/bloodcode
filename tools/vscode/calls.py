"""Counts which of VS Code's commands and settings the most downloaded extensions of Open VSX use by name.

    python3 -I tools/vscode/calls.py LISTS OUT.json [HOW_MANY]

LISTS is what registry.mjs wrote. The extensions are downloaded and only read, never run. A command counts when the code passes
its name to `executeCommand`, or when package.json has it in a menu or a shortcut. Names that are put together while an
extension runs are not seen, so the numbers are the least that can be said. Packs of colours, icons and languages are left out.
"""
import collections, concurrent.futures, io, json, re, sys, urllib.request, zipfile

STORE = 'https://open-vsx.org/api/'
MOST = 200_000_000
LEFT_OUT = ('MS-CEINTL.', 'PKief.', 'vscode-icons', 'zhuangtongfa')
RUN = re.compile(r'''executeCommand\(\s*["'`]([A-Za-z_][\w.\-]*)["'`]''')
PART = re.compile(r'''getConfiguration\(\s*["']([\w.\-]+)["'][^;]{0,60}?\)\s*\.\s*(?:get|inspect|update)(?:<[^>]*>)?\(\s*["']([\w.\-]+)["']''')
WHOLE = re.compile(r'''getConfiguration\(\s*(?:void 0|undefined|null)?[^)"']{0,40}\)\s*\.\s*(?:get|inspect|update)\(\s*["']([\w.\-]+)["']''')


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'curl/8'}), timeout=120) as r:
        return r.read(MOST + 1)


def used(url):
    data = fetch(url)
    if len(data) > MOST:
        raise ValueError('too large')
    pack = zipfile.ZipFile(io.BytesIO(data))
    gives = json.loads(pack.read('extension/package.json').decode('utf-8-sig')).get('contributes') or {}
    commands, settings = set(), set()
    for rows in [gives.get('keybindings') or [], *(gives.get('menus') or {}).values()]:
        commands |= {r['command'] for r in (rows if isinstance(rows, list) else [rows]) if isinstance(r, dict) and r.get('command')}
    for key, value in (gives.get('configurationDefaults') or {}).items():
        settings |= set(value) if key.startswith('[') and isinstance(value, dict) else {key}
    settings |= set(re.findall(r'config\.([\w.\-]+)', json.dumps([gives.get('menus'), gives.get('keybindings')])))
    for f in pack.infolist():
        if f.filename.endswith(('.js', '.cjs', '.mjs')) and f.file_size < 40_000_000 and '/webview' not in f.filename:
            text = pack.read(f).decode('utf-8', 'replace')
            commands |= set(RUN.findall(text))
            settings |= {f'{a}.{b}' for a, b in PART.findall(text)} | set(WHOLE.findall(text))
    return commands, settings


def main(lists, out, most=150):
    core = {c for c in json.load(open(f'{lists}/ids.json'))} | {c['id'] for c in json.load(open(f'{lists}/commands.json'))}
    known = {s['name'] for s in json.load(open(f'{lists}/settings.json'))}
    top = []
    for at in range(0, most, 50):
        page = json.loads(fetch(f'{STORE}-/search?size=50&offset={at}&sortBy=downloadCount&sortOrder=desc'))
        top += [(e['namespace'] + '.' + e['name'], e['files']['download']) for e in page['extensions'] if e['files'].get('download')]
    top = [t for t in top if not t[0].startswith(LEFT_OUT)]
    commands, settings, read = collections.Counter(), collections.Counter(), 0
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for name, job in [(n, pool.submit(used, url)) for n, url in top]:
            try:
                a, b = job.result()
            except Exception as why:
                print(f'not read: {name}: {why}', file=sys.stderr)
                continue
            read += 1
            # Those that the editor makes only once a window runs have these names too.
            commands.update(c for c in a if c in core or c.startswith(('vscode.', 'workbench.', 'editor.action.')))
            settings.update(s for s in b if s in known)
    with open(out, 'w') as f:
        json.dump({'read': read, 'commands': dict(sorted(commands.items(), key=lambda x: (-x[1], x[0]))),
                   'settings': dict(sorted(settings.items(), key=lambda x: (-x[1], x[0])))}, f, indent=1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:4]))
