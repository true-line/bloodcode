// Bundles parts of VS Code's source for a browser, with the npm packages it uses left empty, and opens
// a page that takes itself for a Mac. The tools beside this one share it.
//
// Needs esbuild and playwright where Node can find them.
import { build } from 'esbuild';
import { chromium } from 'playwright';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const empty = {
	name: 'empty',
	setup(b) {
		b.onResolve({ filter: /.*/ }, a => a.kind === 'url-token' ? { path: a.path, external: true } : undefined);
		b.onResolve({ filter: /^[@a-z]/ }, a => a.kind === 'entry-point' ? undefined : { path: a.path, namespace: 'empty' });
		b.onLoad({ filter: /.*/, namespace: 'empty' }, () => ({
			contents: `const p = new Proxy(function () {}, { get: (t, k) => k === 'prototype' ? t.prototype : k === Symbol.toPrimitive ? () => '' : k === '__esModule' ? false : k === 'then' ? undefined : p, apply: () => p, construct: () => ({}) }); module.exports = p;`,
		}));
	},
};

/** Bundles `source`, which imports as if it were a file in VS Code's `src/vs`. Gives the script's and the style sheet's paths. */
export async function bundle(root, name, source) {
	const outfile = join(tmpdir(), `bloodcode-${process.pid}-${name}.js`);
	await build({
		stdin: { contents: source, resolveDir: join(root, 'src/vs'), loader: 'ts' }, outfile,
		bundle: true, platform: 'browser', format: 'iife', target: 'es2024', logLevel: 'error', absWorkingDir: root, plugins: [empty],
		loader: { '.css': 'css', '.ttf': 'empty', '.svg': 'empty', '.png': 'empty', '.html': 'empty', '.mp3': 'empty', '.scm': 'text' },
		tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
	});
	return { script: outfile, style: outfile.replace(/js$/, 'css') };
}

/** An empty page at `http://localhost/`, where the clipboard works. Nothing it asks for reaches a network. */
export async function macPage() {
	const browser = await chromium.launch();
	const context = await browser.newContext({ userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36' });
	await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: 'http://localhost' });
	const page = await context.newPage();
	await page.route('**/*', r => r.request().url() === 'http://localhost/' ? r.fulfill({ contentType: 'text/html', body: '<!doctype html>' }) : r.abort());
	// The editor asks for suggestions in a file that was closed since.
	page.on('pageerror', e => { if (!String(e).includes('Model is disposed')) console.error(String(e.stack).slice(0, 600)); });
	return { browser, page };
}
