// The page of the panel in extension.js. It reports what it can and can't do.
const api = acquireVsCodeApi();
const tried = async use => { try { return await use(); } catch (e) { return `refused: ${e.name}`; } };
const site = new URL(document.querySelector('iframe').src).origin;
addEventListener('message', ({ data, origin }) => {
	if (origin === site) { api.postMessage({ frame: data }); return; }
	if (origin !== location.origin) { return; }
	document.getElementById('out').textContent = `The sum is ${data.sum}`;
	api.setState({ sum: data.sum });
	api.postMessage({ shown: document.getElementById('out').textContent, bytes: undefined, kind: data.back.constructor.name });
});
api.postMessage({
	color: getComputedStyle(document.querySelector('h1')).color,
	back: getComputedStyle(document.documentElement).backgroundColor,
	theme: document.body.className,
	inline: document.body.dataset.inline ?? 'blocked',
	secure: isSecureContext,
	own: await tried(async () => (await fetch(new URL('panel.css', import.meta.url))).status),
	outside: await tried(async () => (await fetch(document.body.dataset.outside)).status),
	outsideByDots: await tried(async () => (await fetch(new URL('%2e%2e/package.json', import.meta.url))).status),
	web: await tried(async () => (await fetch('https://example.com/')).status),
	bytes: new Uint8Array([1, 2, 39]),
});
