// Runs in an agent's container.
//
//     node inside.mjs hub [PORT...]     carries everything that goes out over its own input and output. Each PORT is one of the
//                                       person's computer, which shows here too
//     node inside.mjs look TOP          says how closed the container is that has the worktree TOP
//     node inside.mjs tools             a tool server for the agent, which is really BloodCode's outside
//     node inside.mjs bash -lc COMMAND  what FreeHand finds as its shell: the command waits for a card outside, and runs in the
//                                       terminal that the person sees
//     node inside.mjs bash --agent-asks more|last   its hook, which asks first
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import { OPEN, READY, Wire } from './wire.mjs';

const SOCKET = '/bloodcode/hub.sock', COMMANDS = '/bloodcode/commands.sock';

function tools() {
	const line = net.connect(SOCKET);
	line.on('error', () => process.exit(1));
	line.on('close', () => process.exit());
	process.stdin.on('error', () => process.exit(1)).pipe(line);
	line.pipe(process.stdout);
}

function bash(args) {
	const gone = () => { process.stderr.write('BloodCode\'s window has closed.\n'); process.exit(126); };
	if (args.length !== 2 || !['-lc', '--agent-asks'].includes(args[0])) { process.stderr.write('BloodCode only takes bash -lc COMMAND.\n'); process.exit(126); }
	const asks = args[0] === '--agent-asks';
	const line = net.connect(COMMANDS), parts = [];
	line.on('error', gone);
	line.on('data', d => parts.push(d));
	line.on('close', () => {
		try {
			const { code, said } = JSON.parse(Buffer.concat(parts).toString());
			said.forEach((s, i) => fs.writeSync(i + 1, Buffer.from(s, 'base64')));
			process.exitCode = code;
		} catch { gone(); }
	});
	// The line stays open, so that outside it shows when this program is stopped.
	line.write(`${JSON.stringify({ kind: asks ? args[1] : 'run', text: asks ? fs.readFileSync(0, 'utf8') : args[1] })}\n`);
}

/** A request without encryption. It takes the same way as all others, through the proxy itself. */
function plain(asked, answer) {
	const no = () => { if (!answer.headersSent) { answer.writeHead(403); } answer.end('The container may not reach that, or nothing answers there.\n'); };
	let to;
	try { to = new URL(asked.url); } catch { return no(); }
	if (to.protocol !== 'http:') { return no(); }
	const way = http.request({ host: '127.0.0.1', port: 3128, method: 'CONNECT', path: `${to.hostname}:${to.port || 80}`, agent: false });
	way.on('error', no);
	way.on('connect', (_, socket) => {
		const headers = { ...asked.headers, connection: 'close' };
		delete headers['proxy-connection']; delete headers['proxy-authorization'];
		const next = http.request({ createConnection: () => socket, method: asked.method, path: to.pathname + to.search, headers }, got => { answer.writeHead(got.statusCode, got.headers); got.pipe(answer); });
		next.on('error', no);
		answer.on('close', () => socket.destroy());
		asked.pipe(next);
	});
	way.end();
}

function hub(ports) {
	let last = 0;
	const next = () => (last = last % 0xffffffff + 1);
	const waits = new Map();
	const wire = new Wire(process.stdin, process.stdout, (id, _, kind) => { if (kind === READY) { waits.get(id)?.(); } }, () => end());
	// The window is gone, and with it all that ran here. The container ends with its last program.
	const end = () => { try { process.kill(-1, 'SIGKILL'); } catch { } process.exit(); };
	process.stdin.on('end', end);
	process.stdout.on('error', end);
	const listen = (at, to, then) => {
		fs.rmSync(at, { force: true });
		net.createServer({ allowHalfOpen: true }, line => { const id = next(); wire.send(OPEN, id, Buffer.from(to)); wire.join(id, line, line); }).listen(at, then);
	};
	listen(COMMANDS, 'command', () => listen(SOCKET, 'tools', () => {
		for (const port of ports) {
			net.createServer({ allowHalfOpen: true }, line => { const id = next(); wire.send(OPEN, id, Buffer.from(`net localhost:${port}`)); wire.join(id, line, line); }).on('error', () => { }).listen(Number(port), '127.0.0.1');
		}
		// There is no network here but this. Outside decides what it reaches.
		const proxy = http.createServer(plain);
		proxy.on('connect', (asked, line, head) => {
			const id = next();
			line.on('error', () => { });
			waits.set(id, () => { waits.delete(id); line.write('HTTP/1.1 200 OK\r\n\r\n'); if (head.length) { line.unshift(head); } wire.join(id, line, line); });
			// Before it is open, only a refusal can come.
			wire.lines.set(id, { from: line, into: line, over: () => waits.delete(id) });
			wire.send(OPEN, id, Buffer.from(`net ${asked.url}`));
		});
		proxy.listen(3128, '127.0.0.1', () => wire.send(READY, 0));
	}));
}

function look(top) {
	const writes = [`${top}/.git`, '/opt/bloodcode/objects/bloodcode'].filter(at => { try { fs.closeSync(fs.openSync(at, 'a')); return true; } catch { return false; } });
	const near = Object.entries(os.networkInterfaces()).filter(([, all]) => all.some(a => !a.internal)).map(([name]) => name);
	process.stdout.write(JSON.stringify({ cover: fs.readFileSync(`${top}/.git`, 'utf8'), writes, near }));
}

switch (process.argv[2]) {
	case 'look': look(process.argv[3]); break;
	case 'hub': hub(process.argv.slice(3)); break;
	case 'bash': bash(process.argv.slice(3)); break;
	default: tools();
}
