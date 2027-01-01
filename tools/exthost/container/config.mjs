// Says what the dev container of a folder gets and what it runs on this computer, so that the person can look at it first.
//
//     node config.mjs FOLDER DOCKER PRIVATE_DIR
//
// It prints JSON: `mounts` are the folders that the container gets, `sum` stands for all of it, and the rest is to be shown.
// What the person agrees to is also kept in PRIVATE_DIR, where no container gets at it, and up.mjs starts only that. So
// nothing that changes in the folder after the look counts.
// A program in the container can change these files, and Git's. So nothing here asks Git where the repository is.
import { createHash } from 'node:crypto';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { isApple, unfit } from './apple.mjs';
import json from './jsonc-parser/lib/umd/main.js';

const MOST_FILES = 500, MOST_BYTES = 20_000_000, MOST_SHOWN = 40_000;
const isIn = (inner, outer) => inner === outer || inner.startsWith(outer === '/' ? '/' : `${outer}/`);
// The system's own one also knows a name that is written in other letters.
const real = p => { try { return fs.realpathSync.native(p); } catch { return ''; } };
/** Opens a file once, for its size and its bytes, so that both are of the same one. Undefined for anything else, also a pipe. */
function opened(file, use) {
	let fd;
	try { fd = fs.openSync(file, fs.constants.O_RDONLY | fs.constants.O_NONBLOCK); } catch (e) { if (['ENOENT', 'ENOTDIR', 'ENXIO', 'EOPNOTSUPP'].includes(e.code)) { return; } throw e; }
	try { const s = fs.fstatSync(fd); return s.isFile() ? use(fd, s.size) : undefined; } finally { fs.closeSync(fd); }
}
const read = p => { try { return opened(p, fd => fs.readFileSync(fd, 'utf8')) ?? ''; } catch { return ''; } };

/** JSON with comments and with commas before closing brackets, read as the program that starts containers reads it. */
export function parse(text) {
	const wrong = [], value = json.parse(text.replace(/^\uFEFF/, ''), wrong, { allowTrailingComma: true });
	if (wrong.length) { throw new Error('not JSON'); }
	return value;
}

/** Calls `change` for each text in a value, and gives the value with what comes back. */
const each = (v, change) => typeof v === 'string' ? change(v) : Array.isArray(v) ? v.map(x => each(x, change)) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, each(x, change)])) : v;
const hash = (...parts) => { const h = createHash('sha256'); for (const p of parts) { h.update(`${Buffer.byteLength(p)} `).update(p); } return h.digest('hex'); };
/** What is kept about a folder. */
export const kept = (dir, folder, what) => path.join(dir, `${what}-${hash(folder)}.json`);

/** The repository's own folder, for a `.git` file that leads out of `top`. Only if it leads back, because anyone can write such a file. */
function gitFolder(top) {
	const file = path.join(top, '.git'), to = /^gitdir: (.+?)\n*$/.exec(read(file))?.[1];
	if (!to) { return ''; }
	const at = path.resolve(top, to);
	if (path.basename(path.dirname(at)) === 'worktrees') {
		const back = read(path.join(at, 'gitdir')).trim();
		return back && real(path.resolve(at, back)) === real(file) ? path.dirname(path.dirname(at)) : '';
	}
	// A submodule.
	let back = '';
	try { back = execFileSync('git', ['config', '--file', path.join(at, 'config'), 'core.worktree'], { encoding: 'utf8', cwd: '/', stdio: ['ignore', 'pipe', 'ignore'] }).trim(); } catch { }
	return back && real(path.resolve(at, back)) === real(top) ? at : '';
}

/** The folder's repository, and for a worktree also the one that it belongs to. */
export function places(folder, home = process.env.HOME || '') {
	let top = folder;
	while (!fs.lstatSync(path.join(top, '.git'), { throwIfNoEntry: false })) {
		if (top === path.dirname(top)) { return [folder]; }
		top = path.dirname(top);
	}
	// Someone who keeps all of their home folder in Git does not mean to give it away.
	if (top !== folder && home && (isIn(home, top) || isIn(real(home), real(top)))) { return [folder]; }
	const git = gitFolder(top);
	// One in the folder comes with it. A link there could be another one by the time that Docker looks.
	return git && !isIn(git, top) && !isIn(real(git), real(top)) ? [top, git] : [top];
}

/** What is in the files, and whether some of it could not be looked at. */
function gather(config, more) {
	const found = new Map(), out = { files: found, unsure: false };
	let bytes = 0;
	const add = file => {
		if (found.has(file)) { return; }
		opened(file, (fd, size) => {
			bytes += size;
			if (found.size >= MOST_FILES || bytes > MOST_BYTES) { out.unsure = true; return; }
			found.set(file, fs.readFileSync(fd));
		});
	};
	const walk = dir => {
		for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
			const at = path.join(dir, e.name);
			if (out.unsure) { return; }
			// The program that starts containers writes this one itself.
			if (e.name === 'devcontainer-lock.json') { continue; }
			if (e.isDirectory()) { walk(at); } else if (e.isSymbolicLink() && fs.statSync(at, { throwIfNoEntry: false })?.isDirectory()) { out.unsure = true; } else { add(at); }
		}
	};
	const dir = path.dirname(config);
	if (path.basename(dir) === '.devcontainer') { walk(dir); }
	more.forEach(add);
	return out;
}

/** Compose can load files from elsewhere while it reads its own, with variables of this computer in the address. */
export const NO_REMOTE = { COMPOSE_EXPERIMENTAL_GIT_REMOTE: 'false', COMPOSE_EXPERIMENTAL_OCI_REMOTE: 'false' };

/**
 * All that Docker Compose makes of its files, the ones that they name, and the variables. Nothing is left to fill in.
 * The names of the variables that make a difference go into `takes`.
 */
function composed(folder, config, given, docker, project, takes) {
	const files = [given.dockerComposeFile].flat().map(f => path.resolve(path.dirname(config), String(f)));
	const own = name => /^(PATH|HOME|TMPDIR|DOCKER_(HOST|CONFIG|CONTEXT|TLS_VERIFY|CERT_PATH))$/.test(name);
	const read = names => spawnSync(docker, ['compose', '--project-name', project, ...files.flatMap(f => ['-f', f]), '--profile', '*', 'config', '--format', 'json'], {
		cwd: folder, encoding: 'utf8', timeout: 20_000, maxBuffer: MOST_BYTES,
		env: { ...Object.fromEntries(Object.entries(process.env).filter(([k]) => own(k) || names.includes(k))), PATH: `${path.dirname(docker)}:${process.env.PATH}`, ...NO_REMOTE },
	});
	let left = Object.keys(process.env).filter(k => !own(k) && !(k in NO_REMOTE)).sort();
	const ran = read(left), found = [], enough = names => { const r = read([...found, ...names]); return r.status === 0 && r.stdout === ran.stdout; };
	if (ran.status !== 0) { throw new Error(`Docker Compose can't read its files. ${(ran.stderr || ran.error?.message || '').trim()}`); }
	// The shortest start of the list that gives the same ends with one that counts.
	while (left.length && !enough([])) {
		let few = 0, many = left.length;
		while (many - few > 1) { const half = (few + many) >> 1; if (enough(left.slice(0, half))) { many = half; } else { few = half; } }
		found.push(left[many - 1]);
		left = left.slice(0, many - 1);
	}
	const compose = JSON.parse(ran.stdout);
	for (const name of [...found, ...fromVariables(compose)]) { takes.add(name); }
	return compose;
}

/** The variables that secrets and configs are made of, which Compose reads only at the start. */
export const fromVariables = compose => [compose.secrets, compose.configs].flatMap(all => Object.values(all ?? {})).map(s => s.environment).filter(Boolean);

// What gives a container nothing of this computer, or is listed in its own way. Everything else is told, so that what Compose
// learns later is told as well.
const HARMLESS = {
	compose: ['name', 'services', 'networks', 'volumes', 'secrets', 'configs'],
	service: ['annotations', 'attach', 'build', 'cap_drop', 'command', 'configs', 'container_name', 'cpu_count', 'cpu_percent', 'cpu_shares', 'cpus', 'cpuset', 'depends_on', 'dns', 'dns_opt', 'dns_search', 'domainname', 'entrypoint', 'environment',
		'expose', 'extra_hosts', 'healthcheck', 'hostname', 'image', 'init', 'labels', 'mem_limit', 'mem_reservation', 'mem_swappiness', 'memswap_limit', 'networks', 'oom_score_adj', 'pids_limit', 'platform', 'ports', 'profiles', 'provider', 'pull_policy',
		'read_only', 'restart', 'scale', 'secrets', 'shm_size', 'stdin_open', 'stop_grace_period', 'stop_signal', 'tmpfs', 'tty', 'ulimits', 'user', 'volumes', 'working_dir'],
	build: ['args', 'context', 'dockerfile', 'dockerfile_inline', 'extra_hosts', 'labels', 'no_cache', 'platforms', 'pull', 'shm_size', 'target'],
	networks: ['enable_ipv4', 'enable_ipv6', 'internal', 'ipam', 'labels'],
	volumes: ['labels'],
	secrets: ['labels'],
	configs: ['content', 'labels'],
};
const isNothing = v => v === undefined || v === null || v === false || v === '' || typeof v === 'object' && !Object.keys(v).length;

/** What Compose asks for that can give a container more of this computer. */
function told(compose, mounts) {
	const out = [], tell = (at, v, kind) => { for (const k of Object.keys(v ?? {})) { if (!HARMLESS[kind].includes(k) && !k.startsWith('x-') && !isNothing(v[k])) { out.push([`${at}${k}`, v[k]]); } } };
	tell('', compose, 'compose');
	for (const [name, s] of Object.entries(compose.services ?? {})) {
		const at = `services.${name}.`;
		for (const v of s.volumes ?? []) { if (v.type === 'bind') { out.push([`${at}volumes`, `${v.source} -> ${v.target}`]); } else if (v.type !== 'volume' && v.type !== 'tmpfs') { out.push([`${at}volumes`, v]); } }
		tell(at, s, 'service');
		tell(`${at}build.`, s.build, 'build');
	}
	for (const kind of ['networks', 'volumes', 'secrets', 'configs']) {
		for (const [name, { name: called, file, ...rest }] of Object.entries(compose[kind] ?? {}).map(([k, v]) => [k, v ?? {}])) {
			// Another name is one that something else may have made.
			if (called !== undefined && called !== `${compose.name}_${name}`) { out.push([`${kind}.${name}.name`, called]); }
			if (file !== undefined && !mounts.some(m => isIn(real(file) || file, real(m)))) { out.push([`${kind}.${name}.file`, file]); }
			tell(`${kind}.${name}.`, rest, kind);
		}
	}
	return out;
}

/** Starts the service of Apple's `container`. */
export const WAKE = ['container', 'system', 'start', '--enable-kernel-install'];

export function look(folder, docker, dir) {
	const config = ['.devcontainer/devcontainer.json', '.devcontainer.json'].map(n => path.join(folder, n)).find(p => fs.existsSync(p));
	if (!config) { return { error: 'This folder has no .devcontainer/devcontainer.json.' }; }
	const text = read(config);
	let given;
	try { given = parse(text); } catch { given = undefined; }
	if (!given || typeof given !== 'object' || Array.isArray(given)) { return { error: 'There is a mistake in devcontainer.json.' }; }
	const mounts = places(folder), base = path.dirname(config), takes = new Set();
	// Filled in here, so that the person sees what it is, and that no other variable can be taken later.
	given = each(given, s => s.replace(/\$\{(?:localEnv|env):([^}:]*)(?::([^}]*))?\}/g, (_, name, other) => { takes.add(name); return process.env[name] ?? other ?? ''; })
		.replaceAll('${localWorkspaceFolder}', folder).replaceAll('${localWorkspaceFolderBasename}', path.basename(folder)));
	const apple = isApple(docker), cant = apple ? unfit(given) : [];
	if (cant.length) { return { error: `Apple's container can't do what devcontainer.json asks for, so this needs Docker: ${cant.join(', ')}` }; }
	const first = given.initializeCommand;
	delete given.initializeCommand;

	let compose, project = '';
	if (given.dockerComposeFile !== undefined) {
		if (![given.dockerComposeFile].flat().length) { return { error: 'The dockerComposeFile in devcontainer.json names no file.' }; }
		// Folders of the same name must not share their containers.
		project = `${path.basename(folder).toLowerCase().replace(/[^a-z0-9]/g, '') || 'box'}-${hash(folder).slice(0, 8)}`;
		try { compose = composed(folder, config, given, docker, project, takes); } catch (e) { return { error: e.message }; }
	}
	const services = Object.entries(compose?.services ?? {});
	const builds = compose ? services.filter(([, s]) => s.build).map(([name, s]) => [`services.${name}.build.context`, s.build.context, path.resolve(s.build.context ?? '/', s.build.dockerfile ?? 'Dockerfile')])
		: [given.build?.dockerfile ?? given.dockerFile].filter(d => typeof d === 'string').map(d => ['build.context', path.resolve(base, String(given.build?.context ?? given.context ?? '.')), path.resolve(base, d)]);
	const { files, unsure } = gather(config, builds.map(b => b[2]));

	// What can't be seen must not hide, or look like something else.
	const plain = s => s.replace(/\r\n/g, '\n').replace(/[^\P{C}\n\t]/gu, '\uFFFD');
	const line = v => plain(typeof v === 'string' ? v : JSON.stringify(v)).replace(/\n/g, ' ');
	const runs = first === undefined ? [] : first && typeof first === 'object' && !Array.isArray(first) ? Object.values(first).map(line) : [line(first)];
	// The person's yes is for this as well. It can also get a Linux kernel from the internet, so it is never done without one.
	const wake = apple && spawnSync(docker, ['system', 'status'], { stdio: 'ignore' }).status !== 0;
	if (wake) { runs.push(WAKE.join(' ')); }
	const options = ['mounts', 'workspaceMount', 'runArgs', 'privileged', 'capAdd', 'securityOpt', 'appPort', 'features', 'hostRequirements'].filter(k => given[k] !== undefined).map(k => `${k}: ${line(given[k])}`);
	if (given.build?.options !== undefined) { options.push(`build.options: ${line(given.build.options)}`); }
	for (const [name, context] of builds) { if (typeof context === 'string' && !mounts.some(m => isIn(real(context) || context, real(m)))) { options.push(`${name}: ${line(context)}`); } }
	for (const [name, s] of services) {
		// Compose looks for a program of that name, here.
		if (s.provider) { runs.push(line(`services.${name}.provider: ${JSON.stringify(s.provider)}`)); }
	}
	for (const [at, v] of compose ? told(compose, mounts) : []) { options.push(`${line(at)}: ${line(v)}`); }

	const agreed = { mounts, config, given, first, compose, project };
	const under = hash(JSON.stringify(agreed), ...[...files.keys()].sort().flatMap(f => [f, files.get(f)]));
	// What gate.mjs found in the image the last time, if it was for the same files.
	let adds = [];
	try { const old = JSON.parse(read(kept(dir, folder, 'adds'))); if (old.under === under) { adds = old.adds; } } catch { }
	const sum = adds.length ? hash(under, ...adds) : under;
	fs.mkdirSync(dir, { recursive: true });
	const file = kept(dir, folder, 'agreed');
	// It can hold passwords, from variables.
	fs.writeFileSync(`${file}.${process.pid}`, JSON.stringify({ sum, under, adds, wake, ...agreed }), { mode: 0o600 });
	fs.renameSync(`${file}.${process.pid}`, file);

	const shown = (name, text) => ({ name: line(name), text: plain(text).slice(0, MOST_SHOWN), cut: plain(text).length > MOST_SHOWN });
	return {
		sum, mounts, runs, options, adds: adds.map(line), takes: [...takes].map(line),
		// A command can run files of the project, which are not in the sum.
		always: unsure || runs.length > 0,
		files: [shown(path.relative(folder, config), text), ...[...new Set(builds.map(b => b[2]))].filter(f => files.has(f)).map(f => shown(path.relative(folder, f), files.get(f).toString())), ...(compose ? [shown('docker compose config', JSON.stringify(compose, null, 2))] : [])],
	};
}

if (process.argv[1] && real(process.argv[1]) === fileURLToPath(import.meta.url)) { process.stdout.write(JSON.stringify(look(...process.argv.slice(2)))); }
