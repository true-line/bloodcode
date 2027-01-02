// Bundles VS Code's own extension host into one file that needs nothing beside it but Node.
//
//     node tools/exthost/bundle.mjs VSCODE_DIR OUT.mjs
//
// `build.sh` beside this file fetches VSCODE_DIR and runs this. The host's few native packages are replaced: they only log,
// watch for the window's end a second time, or serve Windows and Kerberos proxies. Some things in its own code are changed:
//
// - The address that an HTML panel loads its files from, because a Mac's web view lets no program answer for an https address.
// - When an output channel comes on screen, what was written just before is told too.
// - The window hears which extension makes a call, so that it can name who asks for something that it does not have.
// - Files are moved and copied in this process, as it reads and writes them. VS Code's window does that, and ours would have to
//   keep an extension in a container from reaching out of it.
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
// [what the file's path ends with, [what is there, what comes in its place, how often it is there]...]
const changes = [
	// Without it each start would report an error. A timer in the same place ends the process with the window.
	['api/node/extensionHostProcess.ts', ["watchdog = require('@vscode/native-watchdog');", 'watchdog = nativeWatchdog;']],
	['contrib/webview/common/webview.ts', ['scheme: Schemas.https,', `scheme: 'bloodcode-file',`], ['https://*.${webviewResourceBaseHost}`', 'bloodcode-file://*.${webviewResourceBaseHost}`']],
	['api/common/extHostOutput.ts', ['channel.visible = id === this.visibleChannelId;', `channel.visible = id === this.visibleChannelId;
			if (channel.visible) { channel.logger.flush(); channel.proxy.$update(channel.id, OutputChannelUpdateMode.Append); }`]],
	// Some calls of each kind are looked at, and each pair is told once. Nearly all kinds are for the start of an extension.
	['api/common/extensionHostMain.ts', ['errors.errorHandler.addListener(err => {', `const looked = new Map(), told = new Set();
		globalThis.__bloodcodeCaller = (proxy, method) => {
			const name = proxy + method, times = looked.get(name) ?? 0;
			if (times >= 20 || method === '$usedBy') { return; }
			looked.set(name, times + 1);
			const here = new Error();
			void here.stack;
			const id = extensionErrors.get(here)?.extensionIdentifier?.value;
			if (!id || told.has(name + id)) { return; }
			told.add(name + id);
			mainThreadErrors.$usedBy(proxy, method, id);
		};
		errors.errorHandler.addListener(err => {`]],
	['extensions/common/rpcProtocol.ts', ['private _remoteCall(rpcId: number, methodName: string, args: any[]): Promise<any> {', `private _remoteCall(rpcId: number, methodName: string, args: any[]): Promise<any> {
		globalThis.__bloodcodeCaller?.(getStringIdentifierForProxy(rpcId), methodName);`]],
	['api/common/extHostFileSystemConsumer.ts',
		['that._fileSystemProvider.get(uri.scheme)', 'await that._providerOf(uri.scheme)', 6],
		['return await that._proxy.$rename(oldUri, newUri, { ...{ overwrite: false }, ...options });', 'return await that._carry(oldUri, newUri, !!options?.overwrite, true);'],
		['return await that._proxy.$copy(source, destination, { ...{ overwrite: false }, ...options });', 'return await that._carry(source, destination, !!options?.overwrite, false);'],
		['private _ensureActivation(', `// An extension that has these files may not have started yet.
	private async _providerOf(scheme) {
		if (!this._fileSystemProvider.has(scheme) && scheme !== 'vscode') { await this._proxy.$ensureActivation(scheme); }
		return this._fileSystemProvider.get(scheme);
	}

	// As fileService.move and copy in VS Code's window.
	private async _carry(from, to, overwrite, move) {
		const a = await this._providerOf(from.scheme), b = await this._providerOf(to.scheme);
		if (!a || !b) { throw FileSystemError.Unavailable('ENOPRO: nobody has files of the kind ' + (a ? to : from).scheme); }
		if (b.isReadonly || move && a.isReadonly) { throw FileSystemError.NoPermissions(move && a.isReadonly ? from : to); }
		await this._ensureActivation(from.scheme, a);
		await this._ensureActivation(to.scheme, b);
		const names = b.extUri, one = a === b, same = one && names.isEqual(from, to);
		const source = await a.impl.stat(from);
		if (one && from.toString() === to.toString()) { return; }
		if (one && !same && names.isEqualOrParent(to, from)) { throw new FileSystemError('Unable to move or copy ' + from.path + ' into itself'); }
		const there = await b.impl.stat(to).then(() => true, e => {
			if (files.toFileSystemProviderErrorCode(e) === files.FileSystemProviderErrorCode.FileNotFound || e?.code === 'FileNotFound') { return false; }
			throw e;
		});
		if (same && !move) { throw FileSystemError.FileExists(to); }
		if (there && !same) {
			if (!overwrite) { throw FileSystemError.FileExists(to); }
			if (one && names.isEqualOrParent(from, to)) { throw new FileSystemError('Unable to replace ' + to.path + ', which ' + from.path + ' is in'); }
			await b.impl.delete(to, { recursive: true });
		}
		await this.mkdirp(b.impl, names, names.dirname(to));
		if (one && move) { return await a.impl.rename(from, to, { overwrite }); }
		if (one && a.impl.copy) { return await a.impl.copy(from, to, { overwrite }); }
		await this._copyTree(a, from, source.type, b, to);
		if (move) { await a.impl.delete(from, { recursive: true }); }
	}

	private async _copyTree(a, from, type, b, to) {
		if (!(type & files.FileType.Directory)) { return await b.impl.writeFile(to, await a.impl.readFile(from), { create: true, overwrite: true }); }
		await b.impl.createDirectory(to);
		for (const [name, kind] of await a.impl.readDirectory(from)) { await this._copyTree(a, a.extUri.joinPath(from, name), kind, b, b.extUri.joinPath(to, name)); }
	}

	private _ensureActivation(`]],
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
			const names = changes.map(c => c[0].replaceAll('/', '\\/').replaceAll('.', '\\.')).join('|');
			b.onLoad({ filter: new RegExp(`(${names})$`) }, async a => {
				let contents = await readFile(a.path, 'utf8');
				for (const [from, to, times = 1] of changes.find(c => a.path.endsWith(c[0])).slice(1)) {
					if (contents.split(from).length !== times + 1) { throw new Error(`${a.path} has changed: ${from}`); }
					contents = contents.replaceAll(from, () => to);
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
