// Starts the dev container of a folder and makes it ready for BloodCode. Its progress goes to the terminal it runs in.
//
//     node up.mjs DOCKER FOLDER HOST_DIR SHELL_DIR CACHE_DIR ANSWER_FILE SUM NOTE_DIR [rebuild]
//
// SUM is what config.mjs said of the folder when the person agreed. What that was is in CACHE_DIR, and nothing is read from the
// project's own files again. NOTE_DIR is what Git's guard knows about the container. BLOODCODE_BOX_TURNS is the folder where
// builds with Apple's `container` wait for each other (turn.mjs).
// The folder is in the container a second time, at the path that it has outside. So a path means the same on both sides.
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { contentOf, isApple, memory, nameOf } from './apple.mjs';
import { fromVariables, kept, NO_REMOTE, WAKE } from './config.mjs';
import { alone } from './turn.mjs';

const [docker, folder, hostDir, shellDir, cacheDir, answerFile, sum, noteDir, how] = process.argv.slice(2);
const cli = path.join(hostDir, 'devcontainer', 'devcontainer.js');
const NODE = { version: 'v24.24.0', sums: { x64: 'dde10a3a9dc4b3a942ecd0aef322dd9ed3ad869eebe7988cfba8101efd6ea937', arm64: 'b6f6681e3560e4d61ffbcd6686e25640624276f4b6b28015647bbeee0fb9a5a8' } };
const say = text => process.stderr.write(`\x1b[1m${text}\x1b[0m\n`);

let own = '';
process.on('exit', () => { if (own) { fs.rmSync(own, { recursive: true, force: true }); } });
for (const s of ['SIGHUP', 'SIGINT', 'SIGTERM']) { process.on(s, () => process.exit(1)); }

function stop(why, answer = { error: why }) {
	say(why);
	fs.writeFileSync(answerFile, JSON.stringify(answer));
	process.exit(1);
}

/** Runs a program to its end and gives what it printed. */
function run(program, args, more = {}) {
	return new Promise((done, failed) => {
		const kid = spawn(program, args, { stdio: [more.input === undefined ? 'inherit' : 'pipe', 'pipe', more.quiet ? 'ignore' : 'inherit'], cwd: more.cwd, env: more.env ?? { ...process.env, PATH: `${path.dirname(docker)}:${process.env.PATH}` } });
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
	const bytes = await run('curl', ['--silent', '--show-error', '--fail', '--connect-timeout', '60', '--speed-limit', '1', '--speed-time', '60', '--location', '--proto', '=https', '--proto-redir', '=https', `https://nodejs.org/dist/${NODE.version}/${name}.tar.gz`], { raw: true });
	if (createHash('sha256').update(bytes).digest('hex') !== NODE.sums[arch]) { stop('What came for Node is not what was expected.'); }
	fs.mkdirSync(cacheDir, { recursive: true });
	const half = fs.mkdtempSync(path.join(cacheDir, 'half-'));
	await run('tar', ['-xzf', '-', '-C', half, `${name}/bin/node`, `${name}/LICENSE`], { input: bytes });
	fs.renameSync(path.join(half, name), dir);
	fs.rmdirSync(half);
	return dir;
}

async function main() {
	const apple = isApple(docker), awake = () => spawnSync(docker, apple ? ['system', 'status'] : ['info'], { stdio: 'ignore' }).status === 0;
	if (!apple && !awake()) {
		// Another program can have its name.
		const said = spawnSync(docker, ['--version'], { encoding: 'utf8' }).stdout ?? '';
		stop(/^container\b/.test(said) ? 'This is Apple\'s container under the name of Docker. Use it under its own name.' : 'Docker does not answer. Start it and try again.');
	}
	const now = JSON.parse(fs.readFileSync(kept(cacheDir, folder, 'agreed'), 'utf8')), mounts = now.mounts;
	if (now.sum !== sum) { stop('The files of the dev container changed after you agreed to them. Start it again to see them.'); }
	if (mounts.some(p => (apple ? /[,:"\n]/ : /[,"\n]/).test(p))) { stop(apple ? 'Apple\'s container can\'t show a folder with a comma, a colon, a quote or a line break in its name.' : 'Docker can\'t show a folder with a comma, a quote or a line break in its name.'); }
	if (apple && !awake()) {
		if (!now.wake) { stop('Apple\'s container is not running. Start it again, and BloodCode asks before it starts that.'); }
		await alone(process.env.BLOODCODE_BOX_TURNS, async () => {
			if (awake()) { return; }
			say('Starting Apple\'s container. The first time, it also downloads a Linux kernel...');
			await run(docker, WAKE.slice(1)).catch(() => stop('Apple\'s container did not start. Its words are above.'));
		}, () => say('Waiting for another container...'));
	}
	// So that it is known whether it runs, without reading what Apple's says of it. See app/guard.blood.
	if (apple) { fs.writeFileSync(path.join(noteDir, 'name'), `${nameOf(folder, now.given)}\n`); }
	// Containers of other editors do not have the folder at its own path, so BloodCode marks and finds its own.
	const label = `bloodcode.folder=${folder}`;
	own = fs.mkdtempSync(path.join(cacheDir, 'start-'));
	const mine = (name, text, mode = 0o600) => { fs.writeFileSync(path.join(own, name), text, { mode }); return path.join(own, name); };
	if (now.compose) { now.given.dockerComposeFile = mine('compose.json', JSON.stringify(now.compose)); }
	mine('agreed.json', JSON.stringify(now));
	// What secrets are made of. The person saw the names.
	const secret = Object.fromEntries(fromVariables(now.compose ?? {}).filter(k => process.env[k] !== undefined).map(k => [k, process.env[k]]));
	const beside = path.dirname(fileURLToPath(import.meta.url));
	const engine = apple ? mine('engine', `#!/bin/sh\nexec ${[process.execPath, path.join(beside, 'apple.mjs'), docker].map(quote).join(' ')} "$@"\n`, 0o700) : docker;
	mine('docker.json', JSON.stringify({ docker: engine, apple, secret: { ...secret, ...NO_REMOTE }, env: { ...process.env, PATH: `${path.dirname(docker)}:${process.env.PATH}`, ...(apple ? { BLOODCODE_BOX_NAME: nameOf(folder, now.given), BLOODCODE_BOX_MEMORY: memory(now.given), BLOODCODE_BOX_STARTED: path.join(own, 'started') } : {}) } }));
	const gate = mine('docker', `#!/bin/sh\nexec ${[process.execPath, path.join(beside, 'gate.mjs'), own].map(quote).join(' ')} "$@"\n`, 0o700);
	// An image can ask for variables of this computer as well. So the program only has those that it needs itself.
	const bare = Object.fromEntries(Object.entries({ ...process.env, PATH: `${path.dirname(docker)}:${process.env.PATH}`, ...(now.project ? { COMPOSE_PROJECT_NAME: now.project } : {}) })
		.filter(([k]) => /^(PATH|HOME|USER|LOGNAME|SHELL|TERM|TMPDIR|LANG|LC_\w+|(HTTPS?|NO|ALL)_PROXY|SSL_CERT_\w+|NODE_EXTRA_CA_CERTS|DOCKER_(HOST|CONFIG|CONTEXT|TLS_VERIFY|CERT_PATH|BUILDKIT)|COMPOSE_PROJECT_NAME|XDG_\w+)$/i.test(k)));
	const which = ['--workspace-folder', folder, '--config', now.config, '--override-config', mine('devcontainer.json', JSON.stringify(now.given)), '--id-label', label, '--docker-path', gate, '--docker-compose-path', '/usr/bin/false'];
	// It ran in the other program before, but that one shall not have all variables.
	const first = now.first === undefined ? [] : now.first && typeof now.first === 'object' && !Array.isArray(now.first) ? Object.values(now.first) : [now.first];
	await Promise.all(first.filter(c => c?.length).map(c => { say(`Running ${Array.isArray(c) ? c.join(' ') : c}`); return Array.isArray(c) ? run(c[0], c.slice(1).map(String), { cwd: folder }) : run('/bin/sh', ['-c', String(c)], { cwd: folder }); }));
	say(how === 'rebuild' ? 'Building the dev container again...' : 'Starting the dev container...');
	// Its downloads have an end, and say what they wait for.
	const patient = ['--import', pathToFileURL(path.join(beside, 'patience.mjs')).href, cli];
	const printed = await run(process.execPath, [...patient, 'up', ...which, ...mounts.flatMap(p => ['--mount', `type=bind,source=${p},target=${p}`]),
		'--include-configuration', '--include-merged-configuration', ...(how === 'rebuild' ? ['--remove-existing-container'] : [])], { any: true, env: bare });
	// Only the build needed it. The image of the container itself stays, so that the next start is quick.
	if (apple) { spawnSync(docker, ['image', 'delete', contentOf(nameOf(folder, now.given))], { stdio: 'ignore' }); }
	if (fs.existsSync(path.join(own, 'cant.json'))) { stop(`The image asks for what Apple's container can't do, so this needs Docker: ${JSON.parse(fs.readFileSync(path.join(own, 'cant.json'), 'utf8')).join(', ')}`); }
	if (fs.existsSync(path.join(own, 'more.json'))) {
		fs.writeFileSync(kept(cacheDir, folder, 'adds'), JSON.stringify({ under: now.under, adds: JSON.parse(fs.readFileSync(path.join(own, 'more.json'), 'utf8')) }), { mode: 0o600 });
		stop('The image asks for more than the files of the project say. BloodCode shows it to you first.', { again: true });
	}
	let up;
	try { up = JSON.parse(printed.trim().split('\n').pop()); } catch { stop('The dev container did not start.'); }
	if (up.outcome !== 'success') {
		// The container of a failed command is there, and in VS Code one can go on with it as well.
		// The first is often the same for everything. The second can be a whole command.
		const short = up.message && up.message !== up.description && up.message.length < 200 && !up.message.includes('\n') ? up.message : '';
		const why = [up.description, short].filter(Boolean).join(' ') || up.message || 'The dev container did not start.';
		stop(up.containerId ? `${why} The container is there, but it isn't ready.` : why);
	}
	const id = up.containerId, user = up.remoteUser || 'root';
	const inside = (args, more) => run(docker, ['exec', ...(more?.input === undefined ? [] : ['-i']), '-u', more?.user || user, id, ...args], more);

	say('Getting it ready for extensions...');
	const env = (await run(process.execPath, [...patient, 'exec', ...which, 'env', '-0'], { quiet: true, env: bare })).split('\0').map(l => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)])
		.filter(([name]) => /^[A-Za-z_][A-Za-z0-9_]*$/.test(name) && !['PWD', 'OLDPWD', 'SHLVL', '_', 'TERM', 'HOSTNAME'].includes(name));
	// A folder from the Mac belongs to root in there, and Git does not read such a repository for anyone else.
	if (apple && !env.some(([k]) => k === 'GIT_CONFIG_COUNT')) { env.push(['GIT_CONFIG_COUNT', '1'], ['GIT_CONFIG_KEY_0', 'safe.directory'], ['GIT_CONFIG_VALUE_0', '*']); }
	const facts = (await inside(['sh', '-c', 'uname -m; [ -f /etc/alpine-release ] && echo musl || echo glibc; id -g'])).split('\n');
	const arch = { x86_64: 'x64', aarch64: 'arm64', arm64: 'arm64' }[facts[0]] || facts[0];
	if (!/^[a-z0-9_]+$/.test(arch)) { stop('The container has a system that BloodCode doesn\'t know.'); }
	const musl = facts[1] === 'musl';
	const there = '/var/tmp/bloodcode';
	// Only this user may read what is in the environment, and nobody may have made the folder before.
	await inside(['sh', '-c', `{ [ ! -L ${there} ] && [ -d ${there} ] && [ "$(stat -c %U:%a ${there})" = ${quote(`${user}:700`)} ]; } || { rm -rf ${there} && mkdir -m 700 ${there}; } && mkdir -p ${quote(hostDir)} ${quote(shellDir)} && chown ${quote(user)} ${there} ${quote(hostDir)} ${quote(shellDir)}`], { user: 'root' });
	await inside(['sh', '-c', `umask 077; cat > ${there}/run && chmod 700 ${there}/run`], { input: `#!/bin/sh\n${env.map(([k, v]) => `export ${k}=${quote(v)}\n`).join('')}exec "$@"\n` });
	const find = `n=$(command -v node) && [ "$(node -p 'process.versions.node.split(".")[0] >= 22')" = true ] && echo "$n"`;
	let node = (await inside([`${there}/run`, 'sh', '-c', find], { any: true, quiet: true })).trim();
	if (!node && musl) {
		say('The container has no Node, which extensions need. Adding Alpine\'s...');
		await inside(['apk', 'add', '--no-cache', 'nodejs'], { user: 'root' }).catch(() => stop('Node could not be added to the container. Extensions need it, so add it to the image.'));
		node = '/usr/bin/node';
	} else if (!node) {
		await copy(await getNode(arch), `${there}/node`);
		node = `${there}/node/bin/node`;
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
	const shell = (await inside([`${there}/run`, 'sh', '-c', 'command -v zsh || echo "${SHELL:-$(command -v bash || echo /bin/sh)}"'])).trim();

	const merged = up.mergedConfiguration || {}, custom = [merged.customizations?.vscode ?? []].flat();
	fs.writeFileSync(answerFile, JSON.stringify({
		// What ends it when the window goes, unless the project wants it to stay.
		stop: (up.configuration?.shutdownAction ?? merged.shutdownAction) === 'none' ? [] : up.composeProjectName ? ['compose', '-p', up.composeProjectName, 'stop'] : ['stop', '-t', '3', id],
		path: Object.fromEntries(env).PATH || '',
		mounts,
		id, user, node, shell, run: `${there}/run`, home: Object.fromEntries(env).HOME || '',
		name: merged.name || path.basename(folder),
		target: `${musl ? 'alpine' : 'linux'}-${arch}`,
		extensions: [...new Set(custom.flatMap(c => c?.extensions ?? []))].filter(x => typeof x === 'string'),
		settings: Object.assign({}, ...custom.map(c => c?.settings ?? {})),
		ports: (merged.forwardPorts ?? []).filter(p => Number.isInteger(p)),
	}));
	say(`Ready: ${merged.name || id.slice(0, 12)}`);
}

main().catch(e => stop(e.message));
