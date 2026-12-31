// Many connections over one input and one output.
export const OPEN = 0, DATA = 1, END = 2, GONE = 3, READY = 4;
// The other side can be anyone in the container, so there is an end to what one part, the connections and what waits can take.
const PART = 1 << 20, LINES = 256, WAITING = 1 << 26;

/** Sends and reads parts: a kind, the number of a connection, and bytes. */
export class Wire {
	lines = new Map();
	/** `opened` hears of new connections, and `broken` that the other side does not keep to this. */
	constructor(from, to, opened, broken) {
		this.to = to;
		let rest = Buffer.alloc(0);
		from.on('data', d => {
			rest = rest.length ? Buffer.concat([rest, d]) : d;
			while (rest.length >= 9) {
				if (rest.readUInt32LE(5) > PART) { from.removeAllListeners('data'); from.pause(); return broken(); }
				if (rest.length < 9 + rest.readUInt32LE(5)) { return; }
				const end = 9 + rest.readUInt32LE(5), kind = rest[0], id = rest.readUInt32LE(1), bytes = rest.subarray(9, end);
				if (kind === OPEN && (this.lines.has(id) || this.lines.size >= LINES)) { this.drop(id); this.send(GONE, id); } else if (kind === OPEN || kind === READY) { opened(id, bytes.toString(), kind); } else { this.#pass(kind, id, bytes); }
				rest = rest.subarray(end);
			}
		});
	}
	send(kind, id, bytes = Buffer.alloc(0)) {
		const head = Buffer.alloc(9);
		head[0] = kind; head.writeUInt32LE(id, 1); head.writeUInt32LE(bytes.length, 5);
		return this.to.write(bytes.length ? Buffer.concat([head, bytes]) : head);
	}
	/** Joins a connection to the wire: what is read from `from`, and what goes into `into`. */
	join(id, from, into, over) {
		this.lines.set(id, { from, into, over });
		from.on('data', d => {
			let fine = true;
			for (let i = 0; i < d.length; i += PART) { fine = this.send(DATA, id, d.subarray(i, i + PART)); }
			if (!fine) { from.pause(); this.to.once('drain', () => from.resume()); }
		});
		from.on('end', () => this.send(END, id));
		for (const s of new Set([from, into])) { s.on('error', () => this.drop(id)); }
		from.on('close', () => this.drop(id));
	}
	drop(id) { if (this.#cut(id)) { this.send(GONE, id); } }
	#cut(id) {
		const line = this.lines.get(id);
		if (!line) { return false; }
		this.lines.delete(id);
		line.from.destroy(); line.into.destroy(); line.over?.();
		return true;
	}
	#pass(kind, id, bytes) {
		const line = this.lines.get(id);
		if (!line) { return; }
		if (kind === DATA) { line.into.write(Buffer.from(bytes)); if (line.into.writableLength > WAITING) { this.drop(id); } } else if (kind === END) { line.into.end(); } else { this.#cut(id); }
	}
}
