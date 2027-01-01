// Says what the dev container of a folder gets and what it runs on this computer, so that the person can look at it first.
//
//     node config.mjs FOLDER
//
// It prints JSON: `mounts` are the folders that the container gets, `sum` stands for all of it, and the rest is to be shown.
// A program in the container can change these files, and Git's. So nothing here asks Git where the repository is.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const MOST_FILES = 500, MOST_BYTES = 20_000_000;
const isIn = (inner, outer) => inner === outer || inner.startsWith(outer === '/' ? '/' : `${outer}/`);
// The system's own one also knows a name that is written in other letters.
const real = p => { try { return fs.realpathSync.native(p); } catch { return ''; } };
const read = p => { try { return fs.statSync(p).isFile() ? fs.readFileSync(p, 'utf8') : ''; } catch { return ''; } };

/** JSON with comments and with commas before closing brackets. */
export function parse(text) {
	return JSON.parse(text.replace(/^\uFEFF/, '')
		.replace(/("(?:[^"\\]|\\.)*")|\/\/[^\n]*|\/\*[^]*?\*\//g, (_, string) => string ?? ' ')
		.replace(/("(?:[^"\\]|\\.)*")|,(?=\s*[\]}])/g, (_, string) => string ?? ''));
}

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
function gather(folder, config, given) {
	const found = new Map(), out = { files: found, unsure: false };
	let bytes = 0;
	const add = file => {
		if (found.has(file)) { return ''; }
		const s = fs.statSync(file, { throwIfNoEntry: false });
		if (!s?.isFile()) { return ''; }
		bytes += s.size;
		if (found.size >= MOST_FILES || bytes > MOST_BYTES) { out.unsure = true; return ''; }
		const text = fs.readFileSync(file);
		found.set(file, text);
		return text.toString();
	};
	const walk = dir => {
		for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
			const at = path.join(dir, e.name);
			if (out.unsure) { return; }
			if (e.isDirectory()) { walk(at); } else if (e.isSymbolicLink() && fs.statSync(at, { throwIfNoEntry: false })?.isDirectory()) { out.unsure = true; } else { add(at); }
		}
	};
	add(config);
	const dir = path.dirname(config);
	if (path.basename(dir) === '.devcontainer') { walk(dir); }
	const docker = given.build?.dockerfile ?? given.dockerFile;
	if (typeof docker === 'string') { add(path.resolve(dir, docker)); }
	// A compose file can name others, and files with variables.
	const composed = [];
	const compose = file => {
		const text = add(file);
		if (!text) { return; }
		composed.push(file);
		for (const [word] of text.matchAll(/[^\s'":,[\]{}]+/g)) {
			if (/\.ya?ml$/.test(word)) { compose(path.resolve(path.dirname(file), word)); } else if (/env|docker/i.test(word)) { add(path.resolve(path.dirname(file), word)); }
		}
		add(path.join(path.dirname(file), '.env'));
		add(path.join(path.dirname(file), 'Dockerfile'));
	};
	for (const f of [given.dockerComposeFile ?? []].flat()) { if (typeof f === 'string') { compose(path.resolve(dir, f)); } }
	return { ...out, composed };
}

export function look(folder) {
	const config = ['.devcontainer/devcontainer.json', '.devcontainer.json'].map(n => path.join(folder, n)).find(p => fs.existsSync(p));
	if (!config) { return { error: 'This folder has no .devcontainer/devcontainer.json.' }; }
	const text = read(config);
	let given;
	try { given = parse(text); } catch { given = undefined; }
	if (!given || typeof given !== 'object' || Array.isArray(given)) { return { error: 'There is a mistake in devcontainer.json.' }; }
	const mounts = places(folder), { files, unsure, composed } = gather(folder, config, given);
	const sum = createHash('sha256');
	for (const part of [...mounts, ...[...files.keys()].sort()]) {
		const bytes = files.get(part) ?? Buffer.alloc(0);
		sum.update(`${Buffer.byteLength(part)} ${part} ${bytes.length} `).update(bytes);
	}
	// What can't be seen must not hide, or look like something else.
	const plain = s => s.replace(/\r\n/g, '\n').replace(/[^\P{C}\n\t]/gu, '\uFFFD');
	const line = v => plain(typeof v === 'string' ? v : JSON.stringify(v)).replace(/\n/g, ' ');
	const first = given.initializeCommand;
	return {
		sum: sum.digest('hex'), mounts,
		// The command can run files of the project, which are not in the sum.
		always: unsure || first !== undefined,
		runs: first === undefined ? [] : first && typeof first === 'object' && !Array.isArray(first) ? Object.values(first).map(line) : [line(first)],
		options: ['mounts', 'workspaceMount', 'runArgs', 'privileged', 'capAdd', 'securityOpt', 'appPort', 'features'].filter(k => given[k] !== undefined).map(k => `${k}: ${line(given[k])}`)
			.concat(given.build?.options === undefined ? [] : [`build.options: ${line(given.build.options)}`]),
		takes: [...new Set([...text.matchAll(/\$\{(?:localEnv|env):([^}:]+)/g)].map(m => line(m[1])))],
		files: [config, ...composed].map(f => ({ name: line(path.relative(folder, f)), text: plain(files.get(f)?.toString() ?? '').slice(0, 40_000) })),
	};
}

if (process.argv[1] && real(process.argv[1]) === fileURLToPath(import.meta.url)) { process.stdout.write(JSON.stringify(look(process.argv[2]))); }
