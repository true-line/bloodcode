// Writes the signs of VS Code's own icon font as SVG files, one for each name, and their licence.
//
//     node codicons.mjs OUT_DIR
//
// They are the work of Microsoft and others, under CC BY 4.0: https://github.com/microsoft/vscode-codicons
import { copyFile, mkdir, readFile, readdir } from 'node:fs/promises';
import { join } from 'node:path';

const out = process.argv[2], from = join(import.meta.dirname, 'node_modules/@vscode/codicons');
await mkdir(out, { recursive: true });
const there = new Set(await readdir(join(from, 'src/icons')));
for (const names of Object.values(JSON.parse(await readFile(join(from, 'src/template/mapping.json'), 'utf8')))) {
	const drawn = names.find(n => there.has(`${n}.svg`));
	if (!drawn) { throw new Error(`${names[0]} has no picture`); }
	for (const name of names) { await copyFile(join(from, 'src/icons', `${drawn}.svg`), join(out, `${name}.svg`)); }
}
await copyFile(join(from, 'LICENSE'), join(out, 'LICENSE'));
await copyFile(join(from, 'README.md'), join(out, 'README.md'));
