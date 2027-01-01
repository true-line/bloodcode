// Lets dev containers run on Apple's `container`. The program that starts them, @devcontainers/cli, only speaks Docker. This
// takes the few commands of Docker that it uses, and asks Apple's for the same.
//
//     node apple.mjs CONTAINER DOCKER_ARGUMENT...
//
// What Apple's can't do is never left out in silence: `cant` names it, and config.mjs says so before anything starts.
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { alone, builder } from './turn.mjs';

export const isApple = program => path.basename(program) === 'container';
const real = p => { try { return fs.realpathSync.native(p); } catch { return p; } };
const arch = process.arch === 'x64' ? 'amd64' : process.arch;

// Options of `docker run` that Apple's has too, with a value and without one.
const SAME = ['-e', '--env', '--env-file', '-u', '--user', '-w', '--workdir', '-l', '--label', '--entrypoint', '-m', '--memory', '--cap-add', '--cap-drop', '--tmpfs', '--shm-size', '--ulimit',
	'--dns', '--dns-option', '--dns-search', '-p', '--publish', '--name', '--platform'];
const PLAIN = ['--init', '--read-only'];
// These say where Docker prints, which is always the same here.
const PRINTS = ['-a', '--attach'];
const SILENT = ['-d', '--detach', '-t', '--tty', '-i', '--interactive', '-it', '--rm=false'];

/** Takes the options off the front of `words`, as pairs of a name and a value. */
function* options(words, flags) {
	while (words.length && words[0].startsWith('-')) {
		const word = words.shift(), at = word.startsWith('--') ? word.indexOf('=') : -1;
		if (at > 0) { yield [word.slice(0, at), word.slice(at + 1), word]; }
		else if (flags.includes(word)) { yield [word, undefined, word]; }
		else if (/^-[a-z]./.test(word) && !/^-[a-z]{2}$/.test(word)) { yield [word.slice(0, 2), word.slice(2), word]; }
		else { const value = words.shift() ?? ''; yield [word, value, `${word} ${value}`]; }
	}
}

// Apple's takes a path in place of a volume's name, and then shares that folder of this computer. Docker refuses such a name.
const isVolume = name => name === undefined || /^[a-zA-Z0-9][a-zA-Z0-9_.-]*$/.test(name);
// A colon would begin another part.
const isPlace = to => /^\/[^:]*$/.test(to ?? '');

/** A mount for Apple's, or why there is none. */
function mount(text) {
	const parts = Object.fromEntries(text.split(',').map(p => { const i = p.indexOf('='); return i < 0 ? [p, 'true'] : [p.slice(0, i), p.slice(i + 1)]; }));
	const type = parts.type ?? 'volume', from = parts.source ?? parts.src, to = parts.target ?? parts.dst ?? parts.destination;
	const only = ['readonly', 'ro'].some(k => parts[k] !== undefined && !/^(false|0)$/i.test(parts[k]));
	const odd = Object.keys(parts).find(k => !['type', 'source', 'src', 'target', 'dst', 'destination', 'readonly', 'ro', 'consistency', 'bind-propagation', 'external'].includes(k));
	if (odd || !isPlace(to) || !['bind', 'volume', 'tmpfs'].includes(type) || type === 'volume' && !isVolume(from)) { return { cant: `--mount ${text}` }; }
	if (type === 'tmpfs') { return { words: ['--tmpfs', to] }; }
	if (type === 'volume') { return { words: ['--volume', `${from ? `${from}:` : ''}${to}${only ? ':ro' : ''}`] }; }
	// Of a single file it would bring the whole folder into the virtual machine, which is more than was agreed to.
	if (!from || fs.existsSync(from) && !fs.statSync(from).isDirectory()) { return { cant: `--mount ${text}` }; }
	return { words: ['--mount', `type=bind,source=${from},target=${to}${only ? ',readonly' : ''}`] };
}

function volume(text) {
	const [from, to, how, more] = text.split(':');
	if (to === undefined) { return isPlace(from) ? { words: ['--volume', text] } : { cant: `-v ${text}` }; }
	if (!isPlace(to) || more !== undefined || !from.startsWith('/') && !isVolume(from)) { return { cant: `-v ${text}` }; }
	if (!from.startsWith('/')) { return { words: ['--volume', `${from}:${to}${/\bro\b/.test(how ?? '') ? ':ro' : ''}`] }; }
	const found = mount(`type=bind,source=${from},target=${to}${/\bro\b/.test(how ?? '') ? ',readonly' : ''}`);
	return found.cant ? { cant: `-v ${text}` } : found;
}

/** The options of `docker run` in words for Apple's, and those that it has nothing for. `rest` is the image and what runs. */
export function running(args) {
	const rest = [...args], words = [], cant = [];
	for (const [name, value, whole] of options(rest, [...PLAIN, ...SILENT, '--privileged', '--rm', '-P', '--publish-all', '--no-healthcheck', '--oom-kill-disable'])) {
		if (PRINTS.includes(name) || name === '--sig-proxy' || SILENT.includes(whole)) { continue; }
		// It has neither of these limits, so there is nothing to lift.
		if (name === '--security-opt' && /^(seccomp[=:]unconfined|apparmor[=:]unconfined|label[=:].*)$/.test(value)) { continue; }
		if (PLAIN.includes(name) && (value === undefined || value === 'true')) { words.push(name); continue; }
		if (name === '--cpus' && Number(value) > 0) { words.push(name, String(Math.ceil(Number(value)))); continue; }
		const found = name === '--mount' ? mount(value) : name === '-v' || name === '--volume' ? volume(value) : undefined;
		if (found?.words) { words.push(...found.words); continue; }
		// Docker finds a port of its own when only one is given.
		const fine = SAME.includes(name) && value !== undefined && !(['-p', '--publish'].includes(name) && !value.includes(':'));
		if (fine) { words.push(name, value); } else { cant.push(found?.cant ?? whole); }
	}
	return { words, cant, rest };
}

const CONTENT = 'dev_container_feature_content_temp';
/** An image with the files of features, which the program builds first and then builds from. Each container gets one of its own. */
export const contentOf = name => `${CONTENT}:${name.toLowerCase()}`;

/** The same for `docker build`. `name` is the container that the image is for. */
export function building(args, name = '') {
	const rest = [...args], words = [], cant = [];
	for (const [option, value, whole] of options(rest, ['--load', '--no-cache', '--pull', '-q', '--quiet'])) {
		if (option === '--load' || option === '--cache-from' || value?.startsWith?.('BUILDKIT_INLINE_CACHE=')) { continue; }
		// A quiet build hangs without a terminal (`container` 1.8.0), so it is a build like any other.
		if (option === '-q' || option === '--quiet') { continue; }
		if (['--no-cache', '--pull'].includes(whole)) { words.push(option); continue; }
		// It does not build from behind a link, as a Mac's temporary folder is.
		if (option === '-f' || option === '--file') {
			words.push('--file', real(value));
			// The program wrote this one itself, in a folder of its own, with the name of that image in it.
			if (name && path.basename(value) === 'Dockerfile-with-features') { fs.writeFileSync(value, fs.readFileSync(value, 'utf8').replace(`\nFROM ${CONTENT} as `, `\nFROM ${contentOf(name)} as `)); }
			continue;
		}
		if (['-t', '--tag', '--build-arg', '--target', '--label', '--platform', '--secret', '--progress'].includes(option)) { words.push(option, name && value === CONTENT ? contentOf(name) : value); continue; }
		cant.push(whole);
	}
	return { words: [...words, ...rest.map(real)], cant };
}

/** What devcontainer.json asks for that Apple's has nothing for. */
export function unfit(given) {
	const text = v => typeof v === 'string' ? v : Object.entries(v ?? {}).map(([k, x]) => x === true ? k : `${k}=${x}`).join(',');
	return [
		...(given.dockerComposeFile !== undefined ? ['dockerComposeFile'] : []), ...(given.privileged === true ? ['privileged'] : []),
		...(given.hostRequirements?.gpu === true ? ['hostRequirements.gpu'] : []),
		...running([...(given.runArgs ?? []).map(String), ...(given.securityOpt ?? []).flatMap(v => ['--security-opt', String(v)]), ...(given.mounts ?? []).flatMap(m => ['--mount', text(m)]),
			...(given.workspaceMount ? ['--mount', text(given.workspaceMount)] : [])]).cant,
		...building([...(given.build?.options ?? []).map(String), '.']).cant,
	];
}

/** What the container of a folder is called, which is also the name of the computer in there. */
export function nameOf(folder, given) {
	const own = running((given.runArgs ?? []).map(String)).words, at = own.indexOf('--name');
	if (at >= 0) { return own[at + 1]; }
	const slug = path.basename(folder).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40) || 'dev';
	return `${slug}-${createHash('sha256').update(folder).digest('hex').slice(0, 8)}`;
}

/** How much memory it gets. Apple's gives each container 1 GB, too little for the extensions of a larger project. */
export function memory(given) {
	const [, n, unit] = /^(\d+)\s*([kmgt])b?$/i.exec(String(given.hostRequirements?.memory ?? '')) ?? [];
	const asked = n ? Number(n) * { k: 2 ** -20, m: 2 ** -10, g: 1, t: 1024 }[unit.toLowerCase()] : 0;
	return `${Math.ceil(Math.max(4, asked))}G`;
}

const pause = ms => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);

/** Builds when it is its turn. */
const build = (container, words) => alone(process.env.BLOODCODE_BOX_TURNS, async () => {
	const rest = builder(container);
	try {
		return await new Promise((good, bad) => spawn(container, ['build', ...words], { stdio: 'inherit' }).on('error', bad).on('close', code => good(code ?? 1)));
	} finally { rest(); }
}, () => fs.writeSync(2, 'Another image is being built. This one waits for it...\n'));

async function main(container, ...args) {
	const ask = (words, more = {}) => spawnSync(container, words, { stdio: ['inherit', 'pipe', 'inherit'], encoding: 'utf8', maxBuffer: 100_000_000, ...more });
	const pass = words => spawnSync(container, words, { stdio: 'inherit' }).status ?? 1;
	const json = words => { const r = ask(words); if (r.status !== 0) { process.exit(r.status ?? 1); } return JSON.parse(r.stdout || '[]'); };
	const print = v => { fs.writeSync(1, typeof v === 'string' ? `${v}\n` : `${JSON.stringify(v, null, 4)}\n`); return 0; };
	const refuse = cant => { fs.writeSync(2, `Apple's container can't do this: ${cant.join(', ')}\n`); return 125; };
	const [what, ...rest] = args;
	switch (what) {
		case '-v': case '--version': return print('Docker version 0.0.0, build apple');
		// Without these two the program builds in the plain way, which is the only one that Apple's has.
		case 'buildx': case 'version': return 1;
		case 'info': return ask(['system', 'status']).status ?? 1;
		case 'ps': {
			const words = ['list', '--format', 'json'], labels = [];
			for (const [name, value] of options(rest, ['-q', '-a'])) { if (name === '-a') { words.push('--all'); } else if (name === '--filter' && value.startsWith('label=')) { labels.push(value.slice(6)); } else if (name !== '-q') { return refuse([name]); } }
			const has = (c, l) => { const i = l.indexOf('='); return c.configuration?.labels?.[l.slice(0, i)] === l.slice(i + 1); };
			return fs.writeSync(1, json(words).filter(c => labels.every(l => has(c, l))).map(c => `${c.configuration.id}\n`).join('')) * 0;
		}
		case 'inspect': {
			const image = rest[1] === 'image', look = () => json([...(image ? ['image'] : []), 'inspect', ...rest.slice(2)]);
			let found = look();
			// Another window may be ending it. Until that is done it can't start again.
			for (let i = 0; i < 20 && found.some(c => c.status?.state === 'stopping'); i++) { pause(500); found = look(); }
			return print(found.map(image ? imageOf : containerOf));
		}
		case 'pull': return pass(['image', 'pull', ...rest]);
		case 'tag': return pass(['image', 'tag', ...rest]);
		case 'build': { const { words, cant } = building(rest, process.env.BLOODCODE_BOX_NAME); return cant.length ? refuse(cant) : await build(container, words); }
		case 'run': {
			const { words, cant, rest: then } = running(rest);
			if (cant.length) { return refuse(cant); }
			if (!words.includes('--name') && process.env.BLOODCODE_BOX_NAME) { words.unshift('--name', process.env.BLOODCODE_BOX_NAME); }
			if (!words.includes('-m') && !words.includes('--memory')) { words.unshift('--memory', process.env.BLOODCODE_BOX_MEMORY || '4G'); }
			const ran = ask(['run', '--detach', ...words, ...then]);
			// The program waits for the first words of the container, which nobody hears here.
			if (ran.status !== 0) { return ran.status ?? 1; }
			print('Container started');
			const started = process.env.BLOODCODE_BOX_STARTED;
			if (!started) { return 0; }
			const labels = words.flatMap((w, i) => ['-l', '--label'].includes(words[i - 1]) ? [[w.split('=')[0], w.slice(w.indexOf('=') + 1)]] : []);
			fs.writeFileSync(`${started}.half`, JSON.stringify({ Action: 'start', id: ran.stdout.trim(), Actor: { Attributes: Object.fromEntries(labels) } }));
			fs.renameSync(`${started}.half`, started);
			// With Docker this goes on for as long as the container. An end before the news of the start counts as a failure.
			for (let i = 0; i < 50 && !fs.existsSync(`${started}.told`); i++) { pause(200); }
			pause(500);
			return 0;
		}
		// It waits here until the container of `run` is there. Apple's has no news to listen to.
		case 'events': {
			const started = process.env.BLOODCODE_BOX_STARTED, parent = process.ppid;
			if (!started || !rest.includes('event=start')) { return refuse([args.join(' ')]); }
			// Who asked may be gone without a word.
			while (!fs.existsSync(started)) { if (process.ppid !== parent) { return 1; } pause(200); }
			print(fs.readFileSync(started, 'utf8'));
			fs.writeFileSync(`${started}.told`, '');
			return 0;
		}
		case 'rm': return pass(['delete', ...rest.map(w => w === '-f' ? '--force' : w)]);
		case 'start': case 'stop': case 'exec': return pass([what, ...rest]);
		default: return refuse([what]);
	}
}

const named = list => Object.fromEntries(Object.entries(list ?? {}).map(([k, v]) => [k.toLowerCase(), v]));

function imageOf(image) {
	const of = image.variants?.find(v => v.platform?.os === 'linux' && v.platform?.architecture === arch) ?? image.variants?.find(v => v.platform?.os === 'linux');
	const c = named(of?.config?.config);
	return {
		Id: image.configuration?.descriptor?.digest ?? `sha256:${image.id}`, RepoTags: [image.configuration?.name], Created: of?.config?.created ?? '',
		Os: of?.platform?.os ?? 'linux', Architecture: of?.platform?.architecture ?? arch, Variant: of?.platform?.variant,
		Config: { User: c.user ?? '', Env: c.env ?? [], Labels: c.labels ?? {}, Entrypoint: c.entrypoint ?? null, Cmd: c.cmd ?? null, WorkingDir: c.workingdir ?? '' },
	};
}

function containerOf({ id, configuration: c, status }) {
	const user = c.initProcess?.user, by = user?.raw?.userString ?? (user?.id ? `${user.id.uid}:${user.id.gid}` : '');
	return {
		Id: id, Name: `/${id}`, Created: String(c.creationDate ?? ''), Image: c.image?.descriptor?.digest ?? '',
		State: { Status: { stopped: 'exited', stopping: 'exited' }[status?.state] ?? status?.state, Running: status?.state === 'running', StartedAt: String(status?.startedDate ?? '') },
		Config: { Image: c.image?.reference ?? '', User: by, Env: c.initProcess?.environment ?? [], Labels: c.labels ?? {} },
		Mounts: (c.mounts ?? []).map(m => ({ Type: m.type?.volume ? 'volume' : 'bind', Name: m.type?.volume?.name, Source: m.source, Destination: m.destination })),
		NetworkSettings: { Ports: Object.fromEntries((c.publishedPorts ?? []).map(p => [`${p.containerPort}/${p.proto ?? 'tcp'}`, [{ HostIp: String(p.hostAddress ?? ''), HostPort: String(p.hostPort) }]])) },
	};
}

if (process.argv[1] && real(process.argv[1]) === fileURLToPath(import.meta.url)) { process.exitCode = await main(...process.argv.slice(2)); }
