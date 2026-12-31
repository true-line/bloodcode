// Asks VS Code's own quick open how it orders files for each query, and writes the answers back into the file.
// To add a query, add a line without its answer, and run this.
//
//     node tools/vscode/quickopen.mjs VSCODE_DIR FILE
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const [root, file] = process.argv.slice(2).map(p => resolve(p));
const source = readFileSync(file, 'utf8');
const { outputFiles } = await build({
	stdin: { contents: `export * from './base/common/fuzzyScorer.js';`, resolveDir: join(root, 'src/vs'), loader: 'ts' },
	bundle: true, write: false, platform: 'node', format: 'esm', tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
});
const { prepareQuery, scoreItemFuzzy, compareItemsByFuzzyScore } = await import('data:text/javascript;base64,' + Buffer.from(outputFiles[0].contents).toString('base64'));

const paths = [...source.match(/PATHS: [^]*?= \[\n([^]*?)\n\]/)[1].matchAll(/"(.*?)"/g)].map(m => m[1]);
const slash = p => p.lastIndexOf('/');
const reads = { getItemLabel: p => p.slice(slash(p) + 1), getItemDescription: p => p.slice(0, Math.max(slash(p), 0)), getItemPath: p => p };
const best = text => {
	const query = prepareQuery(text), cache = {};
	return paths.filter(p => scoreItemFuzzy(p, query, true, reads, cache).score)
		.sort((a, b) => compareItemsByFuzzyScore(a, b, query, true, reads, cache)).slice(0, 5);
};
writeFileSync(file, source.replace(/^    \("(.*?)", (?:"[^"]*"|\?)\)$/gm, (_, q) => `    ("${q}", "${best(q.replaceAll('\\\\', '\\')).join(' ')}")`));
