// Makes the ports that programs in a dev container listen on reachable from this computer, and only from it. Everything goes
// over the input and output of one process in the container, which is this file again.
//
//     node ports.mjs DOCKER CONTAINER USER RUN NODE [PORT...]
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import { fileURLToPath } from 'node:url';

// What the container says is only believed so far: programs in it can write to this too.
const MOST_PORTS = 64, MOST_BYTES = 16 * 1024 * 1024;
const usable = p => Number.isInteger(p) && p >= 1024 && p <= 65535;

const OPEN = 0, DATA = 1, END = 2, GONE = 3, PORTS = 4;

/** Sends and reads parts: a kind, the number of a connection, and bytes. */
class Wire {
	constructor(from, to, heard) {
		this.to = to;
		let rest = Buffer.alloc(0);
		from.on('data', d => {
			rest = rest.length ? Buffer.concat([rest, d]) : d;
			if (rest.length >= 9 && rest.readUInt32LE(5) > MOST_BYTES) { console.log('The container sent something that makes no sense.'); process.exit(1); }
			while (rest.length >= 9 && rest.length >= 9 + rest.readUInt32LE(5)) {
				const end = 9 + rest.readUInt32LE(5);
				heard(rest[0], rest.readUInt32LE(1), rest.subarray(9, end));
				rest = rest.subarray(end);
			}
		});
	}
	send(kind, id, bytes = Buffer.alloc(0)) {
		const head = Buffer.alloc(9);
		head[0] = kind; head.writeUInt32LE(id, 1); head.writeUInt32LE(bytes.length, 5);
		this.to.write(head);
		return bytes.length ? this.to.write(bytes) : true;
	}
}

const lines = new Map();
/** Joins a connection to the wire. */
function join(wire, id, line) {
	lines.set(id, line);
	line.on('data', d => { if (!wire.send(DATA, id, d)) { line.pause(); wire.to.once('drain', () => line.resume()); } });
	line.on('end', () => wire.send(END, id));
	line.on('error', () => { });
	line.on('close', () => { if (lines.delete(id)) { wire.send(GONE, id); } });
}
function pass(kind, id, bytes) {
	const line = lines.get(id);
	if (!line) { return; }
	if (kind === DATA) { line.write(bytes); } else if (kind === END) { line.end(); } else if (kind === GONE) { lines.delete(id); line.destroy(); }
}

function inside() {
	const wire = new Wire(process.stdin, process.stdout, (kind, id, bytes) => {
		if (kind !== OPEN) { return pass(kind, id, bytes); }
		// Servers listen on either address, and `localhost` tries both.
		join(wire, id, net.connect({ port: bytes.readUInt16LE(0), host: 'localhost', autoSelectFamily: true, allowHalfOpen: true }));
	});
	process.stdin.on('end', () => process.exit());
	process.stdout.on('error', () => process.exit());
	let told = '';
	const look = () => {
		const found = new Set();
		for (const file of ['/proc/net/tcp', '/proc/net/tcp6']) {
			let text = '';
			try { text = fs.readFileSync(file, 'utf8'); } catch { }
			for (const line of text.split('\n').slice(1)) {
				const parts = line.trim().split(/\s+/);
				if (parts[3] === '0A') { found.add(parseInt(parts[1].split(':').pop(), 16)); }
			}
		}
		const all = JSON.stringify([...found].filter(usable).sort((a, b) => a - b));
		if (all !== told) { told = all; wire.send(PORTS, 0, Buffer.from(all)); }
	};
	look();
	setInterval(look, 2000);
}

function outside([docker, id, user, run, node, ...ports]) {
	const kid = spawn(docker, ['exec', '-i', '-u', user, id, run, node, fileURLToPath(import.meta.url), 'inside'], { stdio: ['pipe', 'pipe', 'inherit'] });
	const open = new Map();
	let last = 0;
	const wire = new Wire(kid.stdout, kid.stdin, (kind, at, bytes) => { if (kind === PORTS) { follow(read(bytes)); } else { pass(kind, at, bytes); } });
	kid.stdin.on('error', () => { });
	kid.on('error', e => { console.log(e.message); process.exit(1); });
	kid.on('close', () => process.exit());
	const wanted = ports.map(Number).filter(usable).slice(0, MOST_PORTS);
	const read = bytes => { try { const all = JSON.parse(bytes); return Array.isArray(all) ? all.filter(usable).slice(0, MOST_PORTS) : []; } catch { return []; } };
	const start = port => {
		if (open.has(port) || open.size >= 2 * MOST_PORTS) { return; }
		const server = net.createServer({ allowHalfOpen: true }, line => {
			last = last % 0xffffffff + 1;
			const to = Buffer.alloc(2);
			to.writeUInt16LE(port);
			wire.send(OPEN, last, to);
			join(wire, last, line);
		});
		open.set(port, server);
		// Another program can have the port here. Then any other one does.
		server.once('error', () => { server.listen(0, '127.0.0.1'); });
		server.on('listening', () => console.log(`Port ${port} of the container: http://localhost:${server.address().port}`));
		server.listen(port, '127.0.0.1');
	};
	const follow = now => {
		for (const [port, server] of open) { if (!now.includes(port) && !wanted.includes(port)) { server.close(); open.delete(port); console.log(`Port ${port} is closed.`); } }
		now.forEach(start);
	};
	console.log('Ports of the dev container show up here when a program in it listens on one.');
	wanted.forEach(start);
}

if (process.argv[2] === 'inside') { inside(); } else { outside(process.argv.slice(2)); }
