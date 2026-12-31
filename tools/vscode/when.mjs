// Asks VS Code's own code whether each condition holds, and writes the answers back into the file.
// To add a case, add a line with `false` for its answer, and run this. It takes itself for a Mac.
//
//     node tools/vscode/when.mjs VSCODE_DIR FILE
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const [root, file] = process.argv.slice(2).map(p => resolve(p));
const { outputFiles } = await build({
	stdin: { contents: `export { ContextKeyExpr } from './platform/contextkey/common/contextkey.js';`, resolveDir: join(root, 'src/vs'), loader: 'ts' },
	bundle: true, write: false, platform: 'node', format: 'esm', tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
});
Object.defineProperty(process, 'platform', { value: 'darwin' });
const { ContextKeyExpr } = await import('data:text/javascript;base64,' + Buffer.from(outputFiles[0].contents).toString('base64'));
const text = s => JSON.parse(`"${s.replaceAll('$$', '$')}"`);
const source = readFileSync(file, 'utf8');
const keys = new Map([...source.matchAll(/^    \("(.*?)", "(.*)"\)$/gm)].map(([, key, json]) => [text(key), JSON.parse(text(json))]));
writeFileSync(file, source.replace(/^    \("(.*)", (?:true|false)\)$/gm, (_, when) => `    ("${when}", ${ContextKeyExpr.deserialize(text(when))?.evaluate({ getValue: key => keys.get(key) }) ?? true})`));
