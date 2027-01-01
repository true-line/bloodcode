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
import json from './jsonc-parser/lib/umd/main.js';

const MOST_FILES = 500, MOST_BYTES = 20_000_000, MOST_SHOWN = 40_000;
const isIn = (inner, outer) => inner === outer || inner.startsWith(outer === '/' ? '/' : `${outer}/`);
// The system's own one also knows a name that is written in other letters.
const real = p => { try { return fs.realpathSync.native(p); } catch { return ''; } };
const read = p => { try { return fs.statSync(p).isFile() ? fs.readFileSync(p, 'utf8') : ''; } catch { return ''; } };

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
		const s = fs.statSync(file, { throwIfNoEntry: false });
		if (!s?.isFile()) { return; }
		bytes += s.size;
		if (found.size >= MOST_FILES || bytes > MOST_BYTES) { out.unsure = true; return; }
		found.set(file, fs.readFileSync(file));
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

/** All that Docker Compose makes of its files, the ones that they name, and the variables. Nothing is left to fill in. */
function composed(folder, config, given, docker, project) {
	const files = [given.dockerComposeFile].flat().map(f => path.resolve(path.dirname(config), String(f)));
	const ran = spawnSync(docker, ['compose', '--project-name', project, ...files.flatMap(f => ['-f', f]), '--profile', '*', 'config', '--format', 'json'], { cwd: folder, encoding: 'utf8', timeout: 20_000, maxBuffer: MOST_BYTES, env: { ...process.env, PATH: `${path.dirname(docker)}:${process.env.PATH}` } });
	if (ran.status !== 0) { throw new Error(`Docker Compose can't read its files. ${(ran.stderr || ran.error?.message || '').trim()}`); }
	return JSON.parse(ran.stdout);
}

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
	const first = given.initializeCommand;
	delete given.initializeCommand;

	let compose, project = '';
	if (given.dockerComposeFile !== undefined) {
		if (![given.dockerComposeFile].flat().length) { return { error: 'The dockerComposeFile in devcontainer.json names no file.' }; }
		// Folders of the same name must not share their containers.
		project = `${path.basename(folder).toLowerCase().replace(/[^a-z0-9]/g, '') || 'box'}-${hash(folder).slice(0, 8)}`;
		try { compose = composed(folder, config, given, docker, project); } catch (e) { return { error: e.message }; }
	}
	const services = Object.entries(compose?.services ?? {});
	const builds = compose ? services.filter(([, s]) => s.build).map(([name, s]) => [`services.${name}.build.context`, s.build.context, path.resolve(s.build.context ?? '/', s.build.dockerfile ?? 'Dockerfile')])
		: [given.build?.dockerfile ?? given.dockerFile].filter(d => typeof d === 'string').map(d => ['build.context', path.resolve(base, String(given.build?.context ?? given.context ?? '.')), path.resolve(base, d)]);
	const { files, unsure } = gather(config, builds.map(b => b[2]));

	// What can't be seen must not hide, or look like something else.
	const plain = s => s.replace(/\r\n/g, '\n').replace(/[^\P{C}\n\t]/gu, '\uFFFD');
	const line = v => plain(typeof v === 'string' ? v : JSON.stringify(v)).replace(/\n/g, ' ');
	const runs = first === undefined ? [] : first && typeof first === 'object' && !Array.isArray(first) ? Object.values(first).map(line) : [line(first)];
	const options = ['mounts', 'workspaceMount', 'runArgs', 'privileged', 'capAdd', 'securityOpt', 'appPort', 'features', 'hostRequirements'].filter(k => given[k] !== undefined).map(k => `${k}: ${line(given[k])}`);
	if (given.build?.options !== undefined) { options.push(`build.options: ${line(given.build.options)}`); }
	for (const [name, context] of builds) { if (typeof context === 'string' && !mounts.some(m => isIn(real(context) || context, real(m)))) { options.push(`${name}: ${line(context)}`); } }
	for (const [name, s] of services) {
		// Compose looks for a program of that name, here.
		if (s.provider) { runs.push(line(`services.${name}.provider: ${JSON.stringify(s.provider)}`)); }
		for (const v of s.volumes ?? []) { if (v.type === 'bind') { options.push(`services.${name}.volumes: ${line(v.source)} -> ${line(v.target)}`); } }
		for (const k of ['privileged', 'cap_add', 'security_opt', 'devices', 'pid', 'ipc', 'network_mode', 'userns_mode', 'volumes_from', 'use_api_socket']) { if (s[k] !== undefined && s[k] !== false) { options.push(`services.${name}.${k}: ${line(s[k])}`); } }
	}

	const agreed = { mounts, config, given, first, compose, project };
	const under = hash(JSON.stringify(agreed), ...[...files.keys()].sort().flatMap(f => [f, files.get(f)]));
	// What gate.mjs found in the image the last time, if it was for the same files.
	let adds = [];
	try { const old = JSON.parse(read(kept(dir, folder, 'adds'))); if (old.under === under) { adds = old.adds; } } catch { }
	const sum = adds.length ? hash(under, ...adds) : under;
	fs.mkdirSync(dir, { recursive: true });
	const file = kept(dir, folder, 'agreed');
	// It can hold passwords, from variables.
	fs.writeFileSync(`${file}.${process.pid}`, JSON.stringify({ sum, under, adds, ...agreed }), { mode: 0o600 });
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
