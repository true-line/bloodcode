// Asks VS Code's own code whether each file pattern takes a path, and writes the answers back into the file.
// To add a case, add a line with `false` for its answer, and run this.
//
//     node tools/vscode/globs.mjs VSCODE_DIR FILE
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const [root, file] = process.argv.slice(2).map(p => resolve(p));
const { outputFiles } = await build({
	stdin: { contents: `export * from './base/common/glob.js';`, resolveDir: join(root, 'src/vs'), loader: 'ts' },
	bundle: true, write: false, platform: 'node', format: 'esm', tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
});
const { match } = await import('data:text/javascript;base64,' + Buffer.from(outputFiles[0].contents).toString('base64'));
writeFileSync(file, readFileSync(file, 'utf8').replace(/^    \("(.*?)", "(.*?)", (?:true|false)\)$/gm, (_, glob, path) => `    ("${glob}", "${path}", ${match(glob, path)})`));
