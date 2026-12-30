// Bundles VS Code's own extension host, unmodified, into one file for `exthostprobe`.
//
//     node tools/bundle-exthost.mjs VSCODE_DIR OUT.mjs
//
// Needs esbuild where Node can find it. The packages it prints must be installed next to OUT.mjs.
import { build } from 'esbuild';
import { builtinModules } from 'node:module';
import { join, resolve } from 'node:path';

const [root, outfile] = process.argv.slice(2).map(p => resolve(p));
const result = await build({
	entryPoints: [join(root, 'src/vs/workbench/api/node/extensionHostProcess.ts')],
	outfile,
	bundle: true, platform: 'node', format: 'esm', target: 'es2024', packages: 'external', metafile: true, logLevel: 'error',
	loader: { '.css': 'empty' },
	tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
});
const packages = new Set(Object.values(result.metafile.inputs).flatMap(i => i.imports).filter(i => i.external).map(i => i.path)
	.filter(p => /^[@a-z]/.test(p) && !p.startsWith('node:') && !builtinModules.includes(p)));
console.log([...packages].join(' '));
