// Bundles the extensions that VS Code itself comes with and that others need: TypeScript, JSON, CSS, HTML, Emmet, Git,
// signing in to GitHub, the tasks of npm, Grunt, Gulp and Jake, Jupyter's files, and all that only describe a language.
//
//     node tools/exthost/extensions.mjs VSCODE_DIR OUT_DIR
//
// `build.sh` beside this file fetches VSCODE_DIR and runs this. VS Code's own `esbuild.mts` files say what to bundle. Two
// packages are replaced, because they only report to Microsoft: telemetry and experiments.
import { build } from 'esbuild';
import { licences } from './licences.mjs';
import { cp, mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { join, resolve } from 'node:path';

const [root, out] = process.argv.slice(2).map(p => resolve(p));
const from = join(root, 'extensions'), modules = join(import.meta.dirname, 'node_modules');

const stubs = {
	'@vscode/extension-telemetry': `
		export class TelemetryReporter {
			telemetryLevel = 'off'; onDidChangeTelemetryLevel() { return { dispose() { } }; }
			sendTelemetryEvent() { } sendRawTelemetryEvent() { } sendDangerousTelemetryEvent() { }
			sendTelemetryErrorEvent() { } sendDangerousTelemetryErrorEvent() { } dispose() { return Promise.resolve(); }
		}
		export default TelemetryReporter;`,
	'vscode-tas-client': `
		export const TargetPopulation = { Team: 'team', Internal: 'internal', Insiders: 'insider', Public: 'public' };
		const none = { initializePromise: Promise.resolve(), initialFetch: Promise.resolve(), isFlightEnabled: () => false, isCachedFlightEnabled: async () => false,
			isFlightEnabledAsync: async () => false, getTreatmentVariable: () => undefined, getTreatmentVariableAsync: async () => undefined };
		export const getExperimentationService = () => none;
		export const getExperimentationServiceAsync = async () => none;`,
	// It copies on write with a native package. Node does that by itself where the disk can.
	'@vscode/fs-copyfile': `import { constants } from 'node:fs'; import * as fs from 'node:fs/promises';
		export const cp = (a, b, how) => fs.cp(a, b, { ...how, mode: constants.COPYFILE_FICLONE });`,
	// Emmet is written for version 1, which also takes the path of a file, and hangs on a damaged .icns file.
	'image-size': `import { imageSize as read } from 'image-size'; import { imageSizeFromFile } from 'image-size/fromFile';
		export const imageSize = (from, done) => typeof from === 'string' ? void imageSizeFromFile(from).then(size => done(null, size), done) : read(from);`,
};
const plugin = {
	name: 'stubs',
	setup(b) {
		b.onResolve({ filter: new RegExp(`^(${Object.keys(stubs).join('|')})$`) }, a => a.namespace === 'stub' ? undefined : { path: a.path, namespace: 'stub' });
		b.onLoad({ filter: /.*/, namespace: 'stub' }, a => ({ contents: stubs[a.path], loader: 'js', resolveDir: import.meta.dirname }));
	},
};
const results = [];
const bundle = async (id, entryPoints, outdir, more = {}) => results.push(await build({
	entryPoints: Object.fromEntries(Object.entries(entryPoints).map(([k, v]) => [k, join(from, id, v)])), outdir: join(out, id, outdir), nodePaths: [modules],
	bundle: true, minify: true, platform: 'node', format: 'cjs', target: 'es2024', mainFields: ['module', 'main'], external: ['vscode', 'electron', 'supports-color', '@vscode/internal-github'],
	logLevel: 'error', plugins: [plugin], metafile: true, ...more,
}));
// A language's client runs with the extensions, and its server in a process of its own.
const served = name => async id => {
	await bundle(id, { [`${name}ClientMain`]: `client/src/node/${name}ClientMain.ts` }, 'client/dist/node', { tsconfig: join(from, id, 'client/tsconfig.json') });
	await bundle(id, { [`${name}ServerMain`]: `server/src/node/${name}ServerNodeMain.ts` }, 'server/dist/node', {
		tsconfig: join(from, id, 'server/tsconfig.json'), format: 'esm', external: ['vscode', 'typescript', 'fs'],
		banner: { js: `import { createRequire } from 'module'; const require = createRequire(import.meta.url);` },
	});
};
const programs = {
	'typescript-language-features': id => bundle(id, { extension: 'src/extension.ts' }, 'dist'),
	'json-language-features': served('json'),
	'css-language-features': served('css'),
	'html-language-features': served('html'),
	'emmet': id => bundle(id, { emmetNodeMain: 'src/node/emmetNodeMain.ts' }, 'dist/node'),
	'git-base': id => bundle(id, { extension: 'src/extension.ts' }, 'dist'),
	'git': async id => {
		await bundle(id, { 'main': 'src/main.ts', 'askpass-main': 'src/askpass-main.ts', 'git-editor-main': 'src/git-editor-main.ts' }, 'dist');
		for (const f of await readdir(join(from, id, 'src'))) { if (f.endsWith('.sh')) { await cp(join(from, id, 'src', f), join(out, id, 'dist', f)); } }
	},
	'github-authentication': id => bundle(id, { extension: 'src/extension.ts' }, 'dist'),
	// It reads and writes Jupyter's files.
	'ipynb': id => bundle(id, { 'ipynbMain.node': 'src/ipynbMain.node.ts', notebookSerializerWorker: 'src/notebookSerializerWorker.ts' }, 'dist'),
	'npm': id => bundle(id, { npmMain: 'src/npmMain.ts' }, 'dist'),
	...Object.fromEntries(['grunt', 'gulp', 'jake'].map(name => [name, id => bundle(id, { main: 'src/main.ts' }, 'dist')])),
};
// Folders with source and tests, which nothing reads when the extension runs.
const LEFT = new Set(['src', 'test', 'build', 'dist', 'out', 'client', 'server', 'node_modules', 'test-workspace', 'web', 'notebook-src', 'notebook-out']);

await rm(out, { recursive: true, force: true });
await mkdir(out, { recursive: true });
let n = 0;
for (const id of (await readdir(from)).sort()) {
	const file = join(from, id, 'package.json');
	if (!existsSync(file)) { continue; }
	const about = JSON.parse(await readFile(file, 'utf8'));
	const program = programs[id];
	// File icons wait until BloodCode can use them.
	if (!about.name || id === 'theme-seti' || id === 'theme-modern-icons' || (!program && (about.main || about.browser || id === 'notebook-renderers'))) { continue; }
	await cp(join(from, id), join(out, id), { recursive: true, filter: p => {
		const [top] = p.slice(join(from, id).length + 1).split('/');
		return !LEFT.has(top) && !/(\.mts|tsconfig(?!\.schema)[^/]*\.json|cgmanifest\.json|\.md|\.vscodeignore)$/.test(p);
	} });
	if (program) {
		await program(id);
		// VS Code's own build puts the bundles in this folder as well.
		about.main = about.main.replace(/(^|\/)out\//, '$1dist/');
		delete about.browser; delete about.scripts; delete about.dependencies; delete about.devDependencies;
		await writeFile(join(out, id, 'package.json'), JSON.stringify(about));
	}
	n++;
}
// Where the extension for HTML has the type definitions for scripts in a page.
await cp(join(from, 'html-language-features/server/lib'), join(out, 'html-language-features/server/lib'), { recursive: true });
// The TypeScript extension looks for the compiler here, and so does the one for HTML.
await cp(join(modules, 'typescript'), join(out, 'node_modules/typescript'), { recursive: true, filter: p => !/\/lib\/([a-z]{2}(-[a-z]+)?$|_tsc\.js|tsc\.js)/.test(p) });
await licences(results, join(out, 'licences.txt'));
console.log(`${n} extensions`);
