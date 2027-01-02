// Bundles VS Code's own extension host into one file that needs nothing beside it but Node.
//
//     node tools/exthost/bundle.mjs VSCODE_DIR OUT.mjs
//
// `build.sh` beside this file fetches VSCODE_DIR and runs this. The host's few native packages are replaced: they only log,
// watch for the window's end a second time, or serve Windows and Kerberos proxies. Two things in its own code are changed: the
// address that an HTML panel loads its files from, because a Mac's web view lets no program answer for an https address, and
// what happens when an output channel comes on screen: what was written just before is told too.
import { build } from 'esbuild';
import { licences } from './licences.mjs';
import { readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';

const [root, outfile] = process.argv.slice(2).map(p => resolve(p));
const stubs = {
	'@vscode/spdlog': `
		import { appendFileSync, renameSync, statSync } from 'node:fs';
		const names = ['trace', 'debug', 'info', 'warning', 'error', 'critical', 'off'];
		const two = (n, wide = 2) => String(n).padStart(wide, '0');
		function stamp() {
			const d = new Date();
			return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate()) + ' ' + two(d.getHours()) + ':' + two(d.getMinutes()) + ':' + two(d.getSeconds()) + '.' + two(d.getMilliseconds(), 3);
		}
		class Logger {
			constructor(path, most, files) {
				this.path = path; this.most = files > 1 ? most : Infinity; this.level = 2; this.held = ''; this.plain = false;
				try { this.size = statSync(path).size; } catch { this.size = 0; }
			}
			write(at, text) {
				if (at < this.level) { return; }
				if (!this.held) { setTimeout(() => this.flush(), 200).unref(); }
				this.held += this.plain ? text : stamp() + ' [' + names[at] + '] ' + text + '\\n';
			}
			trace(t) { this.write(0, t); } debug(t) { this.write(1, t); } info(t) { this.write(2, t); }
			warn(t) { this.write(3, t); } error(t) { this.write(4, t); } critical(t) { this.write(5, t); }
			getLevel() { return this.level; } setLevel(n) { this.level = n; }
			setPattern() { } clearFormatters() { this.plain = true; } drop() { this.flush(); }
			// The window is told of new text right after this, so it has to be in the file by then.
			flush() {
				const text = this.held;
				this.held = '';
				if (!text) { return; }
				try {
					if (this.size > this.most) { renameSync(this.path, this.path + '.1'); this.size = 0; }
					appendFileSync(this.path, text);
					this.size += Buffer.byteLength(text);
				} catch { }
			}
		}
		export const version = 0;
		export function setFlushOn() { } export function setLevel() { } export function shutdown() { }
		export async function createRotatingLogger(_name, path, most, files) { return new Logger(path, most, files); }
		export const createAsyncRotatingLogger = createRotatingLogger;`,
	'@vscode/native-watchdog': 'export function start() { }',
	'@vscode/windows-process-tree': 'export default {};',
	'@vscode/windows-ca-certs': 'export default {};',
	'kerberos': 'export default {};',
	// Text search runs in the window, which has its own.
	'@vscode/ripgrep-universal': `export const rgPath = 'rg';`,
};
// [what the file's path ends with, [what is there, what comes in its place]...]
const changes = [
	['contrib/webview/common/webview.ts', ['scheme: Schemas.https,', `scheme: 'bloodcode-file',`], ['https://*.${webviewResourceBaseHost}`', 'bloodcode-file://*.${webviewResourceBaseHost}`']],
	['api/common/extHostOutput.ts', ['channel.visible = id === this.visibleChannelId;', `channel.visible = id === this.visibleChannelId;
			if (channel.visible) { channel.logger.flush(); channel.proxy.$update(channel.id, OutputChannelUpdateMode.Append); }`]],
];
const result = await build({
	entryPoints: [join(root, 'src/vs/workbench/api/node/extensionHostProcess.ts')],
	outfile,
	nodePaths: [join(import.meta.dirname, 'node_modules')],
	bundle: true, minify: true, platform: 'node', format: 'esm', target: 'es2024', external: ['vscode'], metafile: true, logLevel: 'error',
	loader: { '.css': 'empty' },
	banner: { js: `import { createRequire as __createRequire } from 'node:module'; const require = __createRequire(import.meta.url);` },
	tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
	plugins: [{
		name: 'own-changes',
		setup(b) {
			b.onLoad({ filter: /(contrib\/webview\/common\/webview|api\/common\/extHostOutput)\.ts$/ }, async a => {
				let contents = await readFile(a.path, 'utf8');
				for (const [from, to] of changes.find(c => a.path.endsWith(c[0])).slice(1)) {
					if (contents.split(from).length !== 2) { throw new Error(`${a.path} has changed: ${from}`); }
					contents = contents.replace(from, () => to);
				}
				return { contents, loader: 'ts' };
			});
		},
	}, {
		name: 'native-stubs',
		setup(b) {
			const names = Object.keys(stubs).map(n => n.replace('/', '\\/')).join('|');
			b.onResolve({ filter: new RegExp(`^(${names})$`) }, a => ({ path: a.path, namespace: 'stub' }));
			b.onLoad({ filter: /.*/, namespace: 'stub' }, a => ({ contents: stubs[a.path], loader: 'js' }));
		},
	}],
});
await licences([result], outfile.replace(/[^/]*$/, 'host-licences.txt'));
console.log(Object.values(result.metafile.outputs).map(o => `${(o.bytes / 1e6).toFixed(1)} MB`).join(' '));
