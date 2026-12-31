// Bundles VS Code's own extension host into one file that needs nothing beside it but Node.
//
//     node tools/exthost/bundle.mjs VSCODE_DIR OUT.mjs
//
// `build.sh` beside this file fetches VSCODE_DIR and runs this. The host's own code is not changed. Its few native packages are replaced: they only log,
// watch for the window's end a second time, or serve Windows and Kerberos proxies.
import { build } from 'esbuild';
import { join, resolve } from 'node:path';

const [root, outfile] = process.argv.slice(2).map(p => resolve(p));
const stubs = {
	'@vscode/spdlog': `
		import { appendFile } from 'node:fs';
		const names = ['trace', 'debug', 'info', 'warn', 'error', 'critical', 'off'];
		class Logger {
			constructor(path) { this.path = path; this.level = 2; this.held = ''; }
			write(at, text) {
				if (at < this.level) { return; }
				if (!this.held) { setTimeout(() => this.flush(), 200).unref(); }
				this.held += new Date().toISOString() + ' [' + names[at] + '] ' + text + '\\n';
			}
			trace(t) { this.write(0, t); } debug(t) { this.write(1, t); } info(t) { this.write(2, t); }
			warn(t) { this.write(3, t); } error(t) { this.write(4, t); } critical(t) { this.write(5, t); }
			getLevel() { return this.level; } setLevel(n) { this.level = n; }
			setPattern() { } clearFormatters() { } drop() { this.flush(); }
			flush() { const text = this.held; this.held = ''; if (text) { appendFile(this.path, text, () => { }); } }
		}
		export const version = 0;
		export function setFlushOn() { } export function setLevel() { } export function shutdown() { }
		export async function createRotatingLogger(_name, path) { return new Logger(path); }
		export const createAsyncRotatingLogger = createRotatingLogger;`,
	'@vscode/native-watchdog': 'export function start() { }',
	'@vscode/windows-process-tree': 'export default {};',
	'@vscode/windows-ca-certs': 'export default {};',
	'kerberos': 'export default {};',
	// Text search runs in the window, which has its own.
	'@vscode/ripgrep-universal': `export const rgPath = 'rg';`,
};
const result = await build({
	entryPoints: [join(root, 'src/vs/workbench/api/node/extensionHostProcess.ts')],
	outfile,
	nodePaths: [join(import.meta.dirname, 'node_modules')],
	bundle: true, minify: true, platform: 'node', format: 'esm', target: 'es2024', external: ['vscode'], metafile: true, logLevel: 'error',
	loader: { '.css': 'empty' },
	banner: { js: `import { createRequire as __createRequire } from 'node:module'; const require = __createRequire(import.meta.url);` },
	tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
	plugins: [{
		name: 'native-stubs',
		setup(b) {
			const names = Object.keys(stubs).map(n => n.replace('/', '\\/')).join('|');
			b.onResolve({ filter: new RegExp(`^(${names})$`) }, a => ({ path: a.path, namespace: 'stub' }));
			b.onLoad({ filter: /.*/, namespace: 'stub' }, a => ({ contents: stubs[a.path], loader: 'js' }));
		},
	}],
});
console.log(Object.values(result.metafile.outputs).map(o => `${(o.bytes / 1e6).toFixed(1)} MB`).join(' '));
