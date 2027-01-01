// Loaded into @devcontainers/cli, which waits for its downloads without an end and without a word. A firewall that holds a
// connection back, as one that asks the person does, would look like a start that hangs.
import http from 'node:http';
import https from 'node:https';
import { syncBuiltinESMExports } from 'node:module';

// A list of features to warn of. Without an answer the program goes on with the one from before, or with none.
const EXTRA = 'containers.dev';
// Shorter in tests.
const unit = Number(process.env.BLOODCODE_BOX_SECOND) || 1000;

for (const kind of [http, https]) {
	const request = kind.request;
	kind.request = function (...args) {
		const asked = request.apply(this, args), to = String(asked.getHeader('host') ?? asked.host ?? '').replace(/:\d+$/, '') || 'a server';
		const extra = to === EXTRA, limit = extra ? 5 : 120;
		const word = setTimeout(() => { if (!extra) { process.stderr.write(`\x1b[1mWaiting for ${to}. A firewall may be asking you about it...\x1b[0m\n`); } }, 5 * unit);
		const end = setTimeout(() => {
			if (extra) { process.stderr.write(`${to} did not answer, so its list of features to warn of is not looked at.\n`); }
			const why = new Error(`${to} did not answer. Look whether a firewall holds it back, and try again.`), early = !asked.socket;
			asked.destroy(why);
			// Node only tells of it once there is a connection, and a proxy may not even give one.
			if (early) { asked.emit('error', why); }
		}, limit * unit);
		const over = () => { clearTimeout(word); clearTimeout(end); };
		asked.on('close', over);
		// It can also fall silent in the middle.
		asked.on('response', from => { over(); from.setTimeout(120 * unit, () => from.destroy(new Error(`${to} stopped answering.`))); });
		return asked;
	};
}
syncBuiltinESMExports();
