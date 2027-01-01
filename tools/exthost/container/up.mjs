// Starts the dev container of a folder and makes it ready for BloodCode. Its progress goes to the terminal it runs in.
//
//     node up.mjs DOCKER FOLDER HOST_DIR SHELL_DIR CACHE_DIR ANSWER_FILE SUM NOTE_DIR [rebuild]
//
// SUM is what config.mjs said of the folder when the person agreed. NOTE_DIR is what Git's guard knows about the container.
// The folder is in the container a second time, at the path that it has outside. So a path means the same on both sides.
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { look } from './config.mjs';

const [docker, folder, hostDir, shellDir, cacheDir, answerFile, sum, noteDir, how] = process.argv.slice(2);
const cli = path.join(hostDir, 'devcontainer', 'devcontainer.js');
const NODE = { version: 'v24.24.0', sums: { x64: 'dde10a3a9dc4b3a942ecd0aef322dd9ed3ad869eebe7988cfba8101efd6ea937', arm64: 'b6f6681e3560e4d61ffbcd6686e25640624276f4b6b28015647bbeee0fb9a5a8' } };
const say = text => process.stderr.write(`\x1b[1m${text}\x1b[0m\n`);

function stop(why) {
	say(why);
	fs.writeFileSync(answerFile, JSON.stringify({ error: why }));
	process.exit(1);
}

/** Runs a program to its end and gives what it printed. */
function run(program, args, more = {}) {
	return new Promise((done, failed) => {
		const kid = spawn(program, args, { stdio: [more.input === undefined ? 'inherit' : 'pipe', 'pipe', more.quiet ? 'ignore' : 'inherit'], env: { ...process.env, PATH: `${path.dirname(docker)}:${process.env.PATH}` } });
		const out = [];
		kid.stdout.on('data', d => out.push(d));
		kid.on('error', failed);
		kid.on('close', code => code && !more.any ? failed(new Error(`${path.basename(program)} ${args[0]} ended with ${code}`)) : done(more.raw ? Buffer.concat(out) : Buffer.concat(out).toString()));
		if (more.input !== undefined) { kid.stdin.on('error', () => { }); kid.stdin.end(more.input); }
	});
}

const quote = text => `'${text.replaceAll('\'', '\'\\\'\'')}'`;
// A first build can take long, and until the container is there only this says that one is coming.
setInterval(() => { try { fs.writeFileSync(path.join(noteDir, 'used'), ''); } catch { } }, 60_000).unref();

async function getNode(arch) {
	// The container says this, and it becomes part of the name of a folder here.
	if (!Object.hasOwn(NODE.sums, arch)) { stop(`The container has no Node, and there is none for ${arch}.`); }
	const name = `node-${NODE.version}-linux-${arch}`, dir = path.join(cacheDir, name);
	if (fs.existsSync(path.join(dir, 'bin', 'node'))) { return dir; }
	say('The container has no Node, which extensions need. Fetching it...');
	const bytes = await run('curl', ['--silent', '--show-error', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https', `https://nodejs.org/dist/${NODE.version}/${name}.tar.gz`], { raw: true });
	if (createHash('sha256').update(bytes).digest('hex') !== NODE.sums[arch]) { stop('What came for Node is not what was expected.'); }
	fs.mkdirSync(cacheDir, { recursive: true });
	const half = fs.mkdtempSync(path.join(cacheDir, 'half-'));
	await run('tar', ['-xzf', '-', '-C', half, `${name}/bin/node`, `${name}/LICENSE`], { input: bytes });
	fs.renameSync(path.join(half, name), dir);
	fs.rmdirSync(half);
	return dir;
}

async function main() {
	if (spawnSync(docker, ['info'], { stdio: 'ignore' }).status) { stop('Docker does not answer. Start it and try again.'); }
	const now = look(folder), mounts = now.mounts;
	if (now.sum !== sum) { stop('The files of the dev container changed after you agreed to them. Start it again to see them.'); }
	if (mounts.some(p => /[,"\n]/.test(p))) { stop('Docker can\'t show a folder with a comma, a quote or a line break in its name.'); }
	// Containers of other editors do not have the folder at its own path, so BloodCode marks and finds its own.
	const label = `bloodcode.folder=${folder}`;
	const which = ['--workspace-folder', folder, '--id-label', label, '--docker-path', docker];
	say(how === 'rebuild' ? 'Building the dev container again...' : 'Starting the dev container...');
	const printed = await run(process.execPath, [cli, 'up', ...which, ...mounts.flatMap(p => ['--mount', `type=bind,source=${p},target=${p}`]),
		'--include-configuration', '--include-merged-configuration', ...(how === 'rebuild' ? ['--remove-existing-container'] : [])], { any: true });
	let up;
	try { up = JSON.parse(printed.trim().split('\n').pop()); } catch { stop('The dev container did not start.'); }
	if (up.outcome !== 'success') {
		// The container of a failed command is there, and in VS Code one can go on with it as well.
		if (!up.containerId) { stop(up.description || up.message || 'The dev container did not start.'); }
		stop(`${up.description || up.message} The container is there, but it isn't ready.`);
	}
	const id = up.containerId, user = up.remoteUser || 'root';
	const inside = (args, more) => run(docker, ['exec', ...(more?.input === undefined ? [] : ['-i']), '-u', more?.user || user, id, ...args], more);

	say('Getting it ready for extensions...');
	const env = (await run(process.execPath, [cli, 'exec', ...which, 'env', '-0'], { quiet: true })).split('\0').map(l => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)])
		.filter(([name]) => /^[A-Za-z_][A-Za-z0-9_]*$/.test(name) && !['PWD', 'OLDPWD', 'SHLVL', '_', 'TERM', 'HOSTNAME'].includes(name));
	const facts = (await inside(['sh', '-c', 'uname -m; [ -f /etc/alpine-release ] && echo musl || echo glibc; id -g'])).split('\n');
	const arch = { x86_64: 'x64', aarch64: 'arm64', arm64: 'arm64' }[facts[0]] || facts[0];
	if (!/^[a-z0-9_]+$/.test(arch)) { stop('The container has a system that BloodCode doesn\'t know.'); }
	const musl = facts[1] === 'musl';
	const own = '/var/tmp/bloodcode';
	// Only this user may read what is in the environment, and nobody may have made the folder before.
	await inside(['sh', '-c', `{ [ ! -L ${own} ] && [ -d ${own} ] && [ "$(stat -c %U:%a ${own})" = ${quote(`${user}:700`)} ]; } || { rm -rf ${own} && mkdir -m 700 ${own}; } && mkdir -p ${quote(hostDir)} ${quote(shellDir)} && chown ${quote(user)} ${own} ${quote(hostDir)} ${quote(shellDir)}`], { user: 'root' });
	await inside(['sh', '-c', `umask 077; cat > ${own}/run && chmod 700 ${own}/run`], { input: `#!/bin/sh\n${env.map(([k, v]) => `export ${k}=${quote(v)}\n`).join('')}exec "$@"\n` });
	const find = `n=$(command -v node) && [ "$(node -p 'process.versions.node.split(".")[0] >= 22')" = true ] && echo "$n"`;
	let node = (await inside([`${own}/run`, 'sh', '-c', find], { any: true, quiet: true })).trim();
	if (!node && musl) {
		say('The container has no Node, which extensions need. Adding Alpine\'s...');
		await inside(['apk', 'add', '--no-cache', 'nodejs'], { user: 'root' }).catch(() => stop('Node could not be added to the container. Extensions need it, so add it to the image.'));
		node = '/usr/bin/node';
	} else if (!node) {
		await copy(await getNode(arch), `${own}/node`);
		node = `${own}/node/bin/node`;
	}
	/** Puts the contents of a folder into one of the container. */
	async function copy(from, to, ...names) {
		await new Promise((done, failed) => {
			const out = spawn('tar', ['-cf', '-', '-C', from, ...(names.length ? names : ['.'])], { stdio: ['ignore', 'pipe', 'inherit'], env: { ...process.env, COPYFILE_DISABLE: '1' } });
			const into = spawn(docker, ['exec', '-i', '-u', user, id, 'sh', '-c', `mkdir -p ${quote(to)} && tar -xof - -C ${quote(to)}`], { stdio: [out.stdout, 'ignore', 'inherit'] });
			out.on('error', failed); into.on('error', failed);
			into.on('close', code => code ? failed(new Error('Copying into the container failed.')) : done());
		});
	}
	await copy(hostDir, hostDir, 'host.mjs', 'extensions', 'container');
	await copy(shellDir, shellDir);
	const shell = (await inside([`${own}/run`, 'sh', '-c', 'command -v zsh || echo "${SHELL:-$(command -v bash || echo /bin/sh)}"'])).trim();

	const merged = up.mergedConfiguration || {}, custom = [merged.customizations?.vscode ?? []].flat();
	fs.writeFileSync(answerFile, JSON.stringify({
		// What ends it when the window goes, unless the project wants it to stay.
		stop: (up.configuration?.shutdownAction ?? merged.shutdownAction) === 'none' ? [] : up.composeProjectName ? ['compose', '-p', up.composeProjectName, 'stop'] : ['stop', '-t', '3', id],
		path: Object.fromEntries(env).PATH || '',
		mounts,
		id, user, node, shell, run: `${own}/run`, home: Object.fromEntries(env).HOME || '',
		name: merged.name || path.basename(folder),
		target: `${musl ? 'alpine' : 'linux'}-${arch}`,
		extensions: [...new Set(custom.flatMap(c => c?.extensions ?? []))].filter(x => typeof x === 'string'),
		settings: Object.assign({}, ...custom.map(c => c?.settings ?? {})),
		ports: (merged.forwardPorts ?? []).filter(p => Number.isInteger(p)),
	}));
	say(`Ready: ${merged.name || id.slice(0, 12)}`);
}

main().catch(e => stop(e.message));
