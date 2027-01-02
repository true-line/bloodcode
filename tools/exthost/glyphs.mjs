// Writes one sign of an icon font as an SVG picture, for icons that an extension names from a font of its own.
//
//     node glyphs.mjs FONT HEX OUT.svg
//     node glyphs.mjs FONT HEX,HEX,... OUT.txt
//
// The second way writes all of them, each in a line after its number. One that the font doesn't have is left out.
// FONT is a TrueType font as it is, or as WOFF or WOFF2, and HEX is the sign's number. Anything else ends with an error and no file.
import { constants, fstatSync, openSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { brotliDecompressSync, inflateSync } from 'node:zlib';

const MOST = 8_000_000;

/** The tables that a sign needs, by name. In a WOFF2 the outlines are packed in a way of their own, and then `packed` is set. */
function tablesOf(b) {
	const out = {};
	const kind = b.toString('latin1', 0, 4);
	if (kind === 'wOF2') {
		const known = ['cmap', 'head', 'hhea', 'hmtx', 'maxp', 'name', 'OS/2', 'post', 'cvt ', 'fpgm', 'glyf', 'loca'];
		let at = 48, from = 0;
		const number = () => {
			let n = 0;
			for (let i = 0; i < 5; i++) { const c = b.readUInt8(at++); n = n * 128 + (c & 127); if (c < 128) { return n; } }
			throw new Error('a length is damaged');
		};
		const list = [];
		for (let i = b.readUInt16BE(12); i > 0; i--) {
			const flags = b.readUInt8(at++);
			let name = known[flags & 63] ?? '';
			if ((flags & 63) === 63) { name = b.toString('latin1', at, at + 4); at += 4; }
			let size = number();
			const outline = name === 'glyf' || name === 'loca';
			const packed = outline ? flags >> 6 === 0 : flags >> 6 !== 0;
			if (packed) { size = number(); }
			list.push({ name, size, packed, from });
			from += size;
		}
		const all = brotliDecompressSync(b.subarray(at, at + b.readUInt32BE(20)), { maxOutputLength: MOST });
		for (const t of list) { out[t.name] = { data: all.subarray(t.from, t.from + t.size), packed: t.packed }; }
		return out;
	}
	const woff = kind === 'wOFF';
	for (let i = 0, at = woff ? 44 : 12; i < b.readUInt16BE(woff ? 12 : 4); i++, at += woff ? 20 : 16) {
		const from = b.readUInt32BE(at + (woff ? 4 : 8)), size = b.readUInt32BE(at + (woff ? 8 : 12));
		const data = b.subarray(from, from + size);
		out[b.toString('latin1', at, at + 4)] = { data: woff && size < b.readUInt32BE(at + 12) ? inflateSync(data, { maxOutputLength: MOST }) : data, packed: false };
	}
	return out;
}

/** The place in the font of the sign with this number. */
function glyphOf(cmap, sign) {
	for (let i = 0; i < cmap.readUInt16BE(2); i++) {
		const t = cmap.subarray(cmap.readUInt32BE(8 + 8 * i));
		const format = t.readUInt16BE(0);
		if (format === 12) {
			for (let k = 0, at = 16; k < t.readUInt32BE(12); k++, at += 12) {
				if (sign >= t.readUInt32BE(at) && sign <= t.readUInt32BE(at + 4)) { return t.readUInt32BE(at + 8) + sign - t.readUInt32BE(at); }
			}
		} else if (format === 4) {
			const twice = t.readUInt16BE(6);
			for (let k = 0; k < twice; k += 2) {
				if (sign > t.readUInt16BE(14 + k)) { continue; }
				const start = t.readUInt16BE(16 + twice + k);
				if (sign < start) { break; }
				const delta = t.readUInt16BE(16 + 2 * twice + k), place = 16 + 3 * twice + k, over = t.readUInt16BE(place);
				const glyph = over ? t.readUInt16BE(place + over + 2 * (sign - start)) : sign;
				if (glyph) { return glyph + delta & 0xffff; }
				break;
			}
		}
	}
	throw new Error('the font has no such sign');
}

/** The rings of a sign, each a list of points `[x, y, whether it is on the line]`. */
function plainRings(tables, glyph) {
	const long = tables.head.data.readInt16BE(50) !== 0, loca = tables.loca.data;
	const place = i => long ? loca.readUInt32BE(4 * i) : 2 * loca.readUInt16BE(2 * i);
	const g = tables.glyf.data.subarray(place(glyph), place(glyph + 1));
	const count = g.length ? g.readInt16BE(0) : 0;
	if (count <= 0) { throw new Error('the sign is empty, or made of others'); }
	const ends = [];
	let at = 10;
	for (let i = 0; i < count; i++, at += 2) { ends.push(g.readUInt16BE(at)); }
	at += 2 + g.readUInt16BE(at);
	const flags = [];
	while (flags.length <= ends[count - 1]) {
		const f = g.readUInt8(at++);
		flags.push(f);
		if (f & 8) { for (let n = g.readUInt8(at++); n > 0; n--) { flags.push(f); } }
	}
	const line = (short, same) => {
		let v = 0;
		return flags.map(f => {
			if (f & short) { const d = g.readUInt8(at++); v += f & same ? d : -d; } else if (!(f & same)) { v += g.readInt16BE(at); at += 2; }
			return v;
		});
	};
	const xs = line(2, 16), ys = line(4, 32);
	return ends.map((end, i) => { const ring = []; for (let k = i ? ends[i - 1] + 1 : 0; k <= end; k++) { ring.push([xs[k], ys[k], (flags[k] & 1) === 1]); } return ring; });
}

/** The same from a WOFF2's own table, where the signs can only be read one after another. */
function packedRings(b, glyph) {
	let from = 36;
	const [counts, points, flags, places] = [8, 12, 16, 20].map(p => { const size = b.readUInt32BE(p); from += size; return { data: b.subarray(from - size, from), at: 0 }; });
	const byte = s => s.data.readUInt8(s.at++);
	const number = s => { const c = byte(s); return c === 253 ? byte(s) * 256 + byte(s) : c === 255 ? byte(s) + 253 : c === 254 ? byte(s) + 506 : c; };
	const sign = (f, v) => f & 1 ? v : -v;
	for (let i = 0; ; i++) {
		const count = counts.data.readInt16BE(2 * i);
		if (count <= 0) {
			if (i === glyph || count < 0) { throw new Error('the sign is empty, or made of others'); }
			continue;
		}
		let x = 0, y = 0;
		const rings = [];
		const sizes = Array.from({ length: count }, () => number(points));
		for (const size of sizes) {
			const ring = [];
			for (let k = 0; k < size; k++) {
				const flag = byte(flags), f = flag & 127, a = byte(places);
				if (f < 10) { y += sign(f, ((f & 14) << 7) + a); }
				else if (f < 20) { x += sign(f, ((f - 10 & 14) << 7) + a); }
				else if (f < 84) { const n = f - 20; x += sign(f, 1 + (n & 48) + (a >> 4)); y += sign(f >> 1, 1 + ((n & 12) << 2) + (a & 15)); }
				else if (f < 120) { const n = f - 84; x += sign(f, 1 + (Math.floor(n / 12) << 8) + a); y += sign(f >> 1, 1 + (n % 12 >> 2 << 8) + byte(places)); }
				else if (f < 124) { const c = byte(places); x += sign(f, (a << 4) + (c >> 4)); y += sign(f >> 1, ((c & 15) << 8) + byte(places)); }
				else { x += sign(f, (a << 8) + byte(places)); y += sign(f >> 1, (byte(places) << 8) + byte(places)); }
				ring.push([x, y, flag < 128]);
			}
			rings.push(ring);
		}
		// How long its instructions are. They are elsewhere.
		number(places);
		if (i === glyph) { return rings; }
	}
}

/** A ring as a path. Between two points that are off the line there is one on it, in the middle. */
function pathOf(ring) {
	const middle = (p, q) => [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, true];
	const say = p => `${p[0]} ${-p[1]}`;
	if (ring.length < 2) { return ''; }
	const first = ring.findIndex(p => p[2]);
	const points = first < 0 ? [middle(ring[ring.length - 1], ring[0]), ...ring] : [...ring.slice(first), ...ring.slice(0, first)];
	let out = `M${say(points[0])}`;
	for (let i = 1; i < points.length; i++) {
		const p = points[i], next = points[(i + 1) % points.length];
		if (p[2]) { out += `L${say(p)}`; } else if (next[2]) { out += `Q${say(p)} ${say(next)}`; i++; } else { out += `Q${say(p)} ${say(middle(p, next))}`; }
	}
	return `${out}Z`;
}

function picture(tables, sign) {
	const glyph = glyphOf(tables.cmap.data, sign);
	const rings = tables.glyf.packed ? packedRings(tables.glyf.data, glyph) : plainRings(tables, glyph);
	const em = tables.head.data.readUInt16BE(18), hhea = tables.hhea.data;
	const last = Math.min(glyph, hhea.readUInt16BE(34) - 1);
	const wide = tables.hmtx.packed ? tables.hmtx.data.readUInt16BE(1 + 2 * last) : tables.hmtx.data.readUInt16BE(4 * last);
	// As a browser sets one sign in a box of the font's own size: in the middle, by the height that the font gives its lines.
	const top = -(hhea.readInt16BE(4) + hhea.readInt16BE(6)) / 2 - em / 2;
	return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${(wide - em) / 2} ${top} ${em} ${em}"><path d="${rings.map(pathOf).join('')}"/></svg>\n`;
}

const [font, hex, out] = process.argv.slice(2);
// Opening a pipe must not wait for its other end.
const file = openSync(font, constants.O_RDONLY | constants.O_NONBLOCK), about = fstatSync(file);
if (!about.isFile() || about.size > MOST) { throw new Error('no font of a fair size'); }
const tables = tablesOf(readFileSync(file)), signs = hex.split(',');
writeFileSync(`${out}.${process.pid}`, out.endsWith('.svg') ? picture(tables, parseInt(hex, 16)) : signs.map(one => {
	// The words beside it give it its colour, unless the theme does.
	try { return `${one} ${picture(tables, parseInt(one, 16)).replace('<path ', '<path fill="currentColor" ')}`; } catch { return ''; }
}).join(''));
renameSync(`${out}.${process.pid}`, out);
