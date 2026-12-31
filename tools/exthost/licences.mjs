// Writes the licences of the npm packages that went into a bundle, because their files don't come along.
import { readFile, readdir, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';

export async function licences(results, file) {
	const dirs = new Set();
	for (const input of results.flatMap(r => Object.keys(r.metafile.inputs))) {
		// The innermost package that a file is in.
		const m = /^(.*\/node_modules\/(?:@[^/]+\/)?[^/]+)\//.exec(resolve(input));
		if (m) { dirs.add(m[1]); }
	}
	const out = [];
	for (const dir of [...dirs].sort()) {
		const about = JSON.parse(await readFile(join(dir, 'package.json'), 'utf8'));
		const texts = (await readdir(dir)).filter(f => /^(licen[cs]e|copying|notice|thirdparty)/i.test(f)).sort();
		const said = typeof about.license === 'string' ? about.license : about.license?.type;
		if (!texts.length && !said) { throw new Error(`${about.name} has no licence`); }
		const author = typeof about.author === 'string' ? about.author : about.author?.name ?? '';
		out.push(`${about.name} ${about.version}\n${said ?? ''}\n`, ...await Promise.all(texts.map(f => readFile(join(dir, f), 'utf8'))), texts.length ? '' : `${author}\n`);
	}
	await writeFile(file, out.join('\n---\n'));
}
