// Runs an agent in a container of its own. The container has the agent's worktree, a copy of the names in its repository
// and nothing else of this computer. What leaves it goes over the input and output of `docker exec`, so no port is open.
// Apple's `container` does the same with a small virtual machine for each one. It is used when `docker` in SETUP is that program.
//
//     node box.mjs make SETUP       makes the container ready, and says so on the way
//     node box.mjs run SETUP        starts it with an agent, whose input and output are those of this program
//     node box.mjs stop SETUP       ends all that runs in there
//     node box.mjs remove SETUP     deletes it
//
// SETUP is JSON:
//     docker, name, top      the program, the name of the container, and the worktree
//     agent                  which one is put into the image
//     base, shell, state     the image to start from, BloodCode's shell files, and a folder of ours
//     limited, hosts         whether it only reaches these servers, and not the whole internet
//     own                    what the person lets it reach besides, which can be on this computer: NAME, NAME:PORT or *.NAME
//     command, tools         the agent in there, and the tool server out here
//     names                  variables that the agent gets from here, one of which can hold its sign-in
//     root                   the folder in the worktree where it starts
//     wake                   whether `make` may start Apple's service, because the person said so
//     door                   where BloodCode's window listens, for an agent whose commands all go through it
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import dns from 'node:dns';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { PassThrough } from 'node:stream';
import { fileURLToPath } from 'node:url';
import { GONE, READY, Wire } from './wire.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const setup = JSON.parse(process.argv[3]);
const { docker, name, top, limited = false, hosts = [], own = [] } = setup;
// Docker starts helpers of its own, for a sign-in or for building. A window from the Dock has a short PATH.
process.env.PATH = [path.dirname(docker), path.dirname(fs.realpathSync(docker)), process.env.PATH, '/usr/local/bin', '/opt/homebrew/bin'].join(':');
const say = text => process.stderr.write(`\x1b[1m${text}\x1b[0m\n`);
const note = (kind, text) => { fs.mkdirSync(setup.state, { recursive: true }); fs.writeFileSync(path.join(setup.state, `${name}.${kind}`), text); };
const making = process.argv[2] === 'make';
// What BloodCode says while it waits. `asleep` before a reason means that the service can be started from there.
const step = what => { if (making) { note('step', what); } };
const stop = why => { say(why); if (making) { note('said', why); } process.exit(1); };
const id = String(process.getuid());
const apple = path.basename(docker) === 'container';
const engine = apple ? 'Apple\'s container' : 'Docker';

/** Runs a program to its end. What it prints comes back, or goes to the terminal when `loud`. */
function run(program, args, { loud = false, input, may = false } = {}) {
	const r = spawnSync(program, args, { encoding: 'utf8', input, maxBuffer: 1 << 28, stdio: [input === undefined ? 'ignore' : 'pipe', loud ? 'inherit' : 'pipe', loud ? 'inherit' : 'pipe'] });
	if (r.status !== 0 && !may) { throw new Error(`${path.basename(program)} ${args[0]} failed. ${r.error?.message ?? r.stderr ?? ''}`.trim()); }
	return r.status === 0 ? (r.stdout ?? '').trim() : '';
}
const git = (...args) => run('git', ['-C', top, ...args]);
const inside = (args, more) => run(docker, ['exec', ...(more?.input === undefined ? [] : ['-i']), name, ...args], more);

const json = args => { try { return JSON.parse(run(docker, args, { may: true })); } catch { return []; } };
const answers = () => run(docker, apple ? ['system', 'status'] : ['info', '-f', '{{.ID}}'], { may: true }) !== '';
const has = (kind, what) => apple ? json([...(kind === 'image' ? ['image'] : []), 'inspect', what]).length > 0 : run(docker, [kind, 'inspect', '-f', 'ok', what], { may: true }) === 'ok';
const halt = () => run(docker, ['stop', '-t', '0', name]);

/** Our containers, each with the worktree that it belongs to. */
function ours() {
	if (apple) { return json(['list', '--all', '--format', 'json']).map(c => [c.configuration?.id, c.configuration?.labels?.['bloodcode.agent']]); }
	return run(docker, ['ps', '-a', '--filter', 'label=bloodcode.agent', '--format', '{{.Names}}\t{{.Label "bloodcode.agent"}}']).split('\n').map(line => line.split('\t'));
}

/** Whether Apple's builder runs. It is a virtual machine of its own that the first build starts, and that nobody stops. */
const building = () => apple && run(docker, ['builder', 'status', '--quiet'], { may: true }) !== '';

/** Stops the builder when nobody else builds at the moment. Its cache stays. */
function rest() {
	const all = run('/bin/ps', ['-axww', '-o', 'command='], { may: true });
	// `container build`, and the plugin of that program which does the work.
	const builds = line => { const words = line.split(/\s+/); return words.some((w, i) => /^container[\w-]*$/.test(path.basename(w)) && words.slice(i + 1).find(x => !x.startsWith('-')) === 'build'); };
	if (!all || all.split('\n').some(builds)) { return; }
	run(docker, ['builder', 'stop'], { may: true });
}

/** Whether a program is there. One of someone else counts too. */
const lives = pid => { try { process.kill(pid, 0); return true; } catch (e) { return e.code !== 'ESRCH'; } };
const pause = ms => new Promise(good => setTimeout(good, ms));

/**
 * Does `work` while no other window or agent does such work. Apple's builder loses files when several images are built at once.
 * The one whose turn it is touches the file every few seconds, so a file that stays the same was left behind.
 */
async function alone(work) {
	const turn = path.join(setup.state, 'turn'), mine = `${turn}-${process.pid}`, left = `${mine}-left`;
	const read = () => { try { return `${fs.readFileSync(turn, 'utf8')} ${fs.statSync(turn).mtimeMs}`; } catch { return ''; } };
	fs.mkdirSync(setup.state, { recursive: true });
	fs.writeFileSync(mine, `${process.pid}`);
	const give = () => { fs.rmSync(mine, { force: true }); if (read().split(' ')[0] === `${process.pid}`) { fs.rmSync(turn, { force: true }); } };
	process.on('exit', give);
	for (let seen = '', same = 0; ;) {
		// A link is made whole or not at all.
		try { fs.linkSync(mine, turn); break; } catch (e) { if (e.code !== 'EEXIST') { throw e; } }
		const now = read();
		if (!now) { continue; }
		const gone = !lives(Number(now.split(' ')[0]));
		if (!seen && !gone) { step('queue'); say('Another image is being built. This one waits for it...'); }
		same = now === seen ? same + 1 : 0;
		if (!gone) { seen = now; }
		if (gone || same > 30) {
			// Only one takes it away. When another had its turn in between, it gets it back.
			try { fs.renameSync(turn, left); } catch { continue; }
			if (`${fs.readFileSync(left, 'utf8')} ${fs.statSync(left).mtimeMs}` !== now) { try { fs.linkSync(left, turn); } catch { /* Someone has it. */ } }
			fs.rmSync(left, { force: true });
			continue;
		}
		await pause(1000);
	}
	for (const old of fs.readdirSync(setup.state)) { const pid = Number(/^turn-(\d+)/.exec(old)?.[1]); if (pid && !lives(pid)) { fs.rmSync(path.join(setup.state, old), { force: true }); } }
	const touch = setInterval(() => { const now = new Date(); try { fs.utimesSync(turn, now, now); } catch { /* It was taken away. */ } }, 5000);
	try { return await work(); } finally { clearInterval(touch); give(); }
}

/** Builds in the terminal. When it takes long, BloodCode says what can be done. */
function build(args) {
	return new Promise((good, bad) => {
		const long = setTimeout(() => step('slow'), setup.long ?? 600_000);
		const over = why => { clearTimeout(long); if (why) { bad(new Error(why)); } else { good(); } };
		const kid = spawn(docker, ['build', ...args], { stdio: ['ignore', 'inherit', 'inherit'] });
		kid.on('error', e => over(e.message));
		kid.on('close', code => over(code === 0 ? '' : `${engine} could not build the image. Its terminal says why.`));
	});
}

/** The image with this content, which is built when it isn't there. */
async function image() {
	const files = ['Dockerfile', 'inside.mjs', 'wire.mjs'].map(f => [f, path.join(here, f)]);
	for (const f of fs.readdirSync(setup.shell)) { files.push([`shell/${f}`, path.join(setup.shell, f)]); }
	const sum = createHash('sha256').update(JSON.stringify([setup.base, setup.agent, id]));
	for (const [to, from] of files) { sum.update(to).update('\0').update(fs.readFileSync(from)).update('\0'); }
	const tag = `bloodcode-agent:${sum.digest('hex').slice(0, 16)}`;
	if (has('image', tag)) { return tag; }
	return await alone(() => has('image', tag) ? tag : made(files, tag));
}

async function made(files, tag) {
	step('image');
	say('Building the image for agents. This happens once and takes a few minutes...');
	// Only the one whose turn it is has such a folder, so others were left behind.
	for (const old of fs.readdirSync(setup.state)) { if (old.startsWith('image-')) { fs.rmSync(path.join(setup.state, old), { recursive: true, force: true }); } }
	const dir = fs.mkdtempSync(path.join(setup.state, 'image-'));
	const before = building();
	try {
		for (const [to, from] of files) { fs.mkdirSync(path.dirname(path.join(dir, to)), { recursive: true }); fs.copyFileSync(from, path.join(dir, to)); }
		await build(['-t', tag, '--build-arg', `BASE=${setup.base}`, '--build-arg', `AGENT=${setup.agent}`, '--build-arg', `ID=${id}`, dir]);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
		if (!before && building()) { rest(); }
	}
	return tag;
}

function done(text) {
	say(text);
	note('agent', setup.agent);
	note('engine', docker);
	if (limited) { note('limited', ''); }
	note('said', '');
}

/** Starts Apple's service. What it says goes to the terminal, and the last of it comes back when it fails. */
function wake() {
	step('wake');
	say('Starting Apple\'s container. The first time, it also downloads a Linux kernel...');
	return new Promise((good, bad) => {
		// Without the switch it asks in the terminal whether it may have a kernel, and nothing runs without one.
		const kid = spawn(docker, ['system', 'start', '--enable-kernel-install'], { stdio: ['ignore', 'inherit', 'pipe'] });
		let last = '';
		kid.stderr.on('data', d => { process.stderr.write(d); last = (last + d).slice(-4000); });
		kid.on('error', bad);
		kid.on('close', code => {
			if (code === 0) { return good(); }
			const lines = last.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, '').split(/[\r\n]+/).map(l => l.trim()).filter(Boolean);
			bad(new Error(`Apple's container did not start. ${lines.at(-1) ?? ''}`.trim()));
		});
	});
}

async function make() {
	if (apple && setup.wake && !answers()) { await alone(async () => { if (!answers()) { await wake(); } }); }
	if (!answers()) {
		if (!apple) { stop('Docker is not running. Start it, and then try again.'); }
		say('Apple\'s container is not running.');
		note('said', 'asleep\nApple\'s container is not running.');
		process.exit(1);
	}
	if (has('container', name)) { return done('The container is there.'); }
	const common = git('rev-parse', '--path-format=absolute', '--git-common-dir');
	if ([top, common, setup.state].some(p => /[,"\n]/.test(p) || apple && p.includes(':'))) { stop(`${engine} can't show a folder with a comma, ${apple ? 'a colon, ' : ''}a quote or a line break in its name.`); }
	// Containers of worktrees that are gone go too.
	for (const [other, at] of ours()) {
		if (at && !fs.existsSync(at) && fs.existsSync(path.dirname(at))) { run(docker, ['rm', '-f', other], { may: true }); }
	}
	const tag = await image();
	step('container');
	say('Making the container...');
	fs.mkdirSync(setup.state, { recursive: true });
	// In there the worktree belongs to a repository of its own. Git here never reads that one, because it could name
	// programs to run. The real `.git` file is covered, so that nothing in there can point Git here to another place.
	const cover = 'gitdir: /bloodcode/git\n';
	// It is alone in its folder, because Apple's container brings the whole folder of a file into the virtual machine.
	const link = path.join(setup.state, `${name}.link`, 'git');
	fs.mkdirSync(path.dirname(link), { recursive: true });
	fs.writeFileSync(link, cover);
	const mount = (from, to, more = '') => ['--mount', `type=bind,source=${from},target=${to}${more}`];
	// Apple's has no such switch against new rights, so the image has no program that gives them (Dockerfile). Its memory is the most
	// that the virtual machine can take, and it takes it only when it needs it.
	const limits = apple ? ['--ulimit', 'nproc=4096', '--no-dns', '--memory', '4G'] : ['--hostname', 'agent', '--security-opt', 'no-new-privileges', '--pids-limit', '4096'];
	run(docker, ['create', '--init', '--name', name, '--label', `bloodcode.agent=${top}`, '--cap-drop', 'ALL', ...limits, '--network', 'none', ...mount(top, top),
		...(apple ? ['--volume', `${link}:${top}/.git:ro`] : mount(link, `${top}/.git`, ',readonly')), ...mount(`${common}/objects`, '/opt/bloodcode/objects', ',readonly'), tag]);
	try { fill(common, cover); } catch (e) { run(docker, ['rm', '-f', name], { may: true }); throw e; }
	halt();
	note('git', '');
	done('Ready.');
}

/** Gives a new container its repository, after a look at whether it is as closed as it should be. */
function fill(common, cover) {
	run(docker, ['start', name]);
	const seen = JSON.parse(inside(['node', '/opt/bloodcode/inside.mjs', 'look', top]));
	if (seen.cover !== cover || seen.writes.length || seen.near.length) { throw new Error(`${engine} did not close the container off, so it is not used. ${JSON.stringify(seen)}`); }
	const refs = git('for-each-ref', '--format=create %(refname) %(objectname)', 'refs/heads', 'refs/remotes', 'refs/tags');
	const branch = git('symbolic-ref', 'HEAD');
	inside(['sh', '-ec', `rm -rf /bloodcode/git; git init -q --bare /bloodcode/git; cd /bloodcode/git; echo /opt/bloodcode/objects > objects/info/alternates
git update-ref --stdin; git symbolic-ref HEAD "$1"; git config core.bare false; git config core.worktree "$2"
git config user.name Agent; git config user.email agent@localhost; cd "$2"; git read-tree HEAD; git update-index -q --refresh || :`, 'sh', branch, top], { input: `${refs}\n` });
}

/** A name and a port, or nothing. */
function split(to) {
	const at = /^(?:\[([0-9a-f:.]+)\]|([^:[\]/@\s]+)):(\d{1,5})$/i.exec(to);
	return at && { host: (at[1] ?? at[2]).toLowerCase().replace(/\.$/, ''), port: Number(at[3]) };
}

const fits = (entry, { host, port }, usual) => {
	const [, what, at] = /^(.*?)(?::(\d+))?$/.exec(entry);
	return (at ? Number(at) === port : !usual || port === usual) && (what.startsWith('*.') ? host.endsWith(what.slice(1)) : host === what);
};

/** `no`, `public` for a server on the internet, or `any` for one that the person named, wherever it is. */
function allowed(to) {
	if (own.some(e => !e.startsWith('*.') && fits(e, to, limited ? 443 : 0))) { return 'any'; }
	if (!limited || own.some(e => fits(e, to, 443))) { return 'public'; }
	return hosts.some(e => fits(e, to, 443)) && !net.isIP(to.host) ? 'public' : 'no';
}

const inside4 = new net.BlockList(), public6 = new net.BlockList(), odd6 = new net.BlockList();
for (const [at, bits] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.0.0.0', 24], ['192.168.0.0', 16], ['198.18.0.0', 15], ['224.0.0.0', 3]]) { inside4.addSubnet(at, bits); }
public6.addSubnet('2000::', 3, 'ipv6');
// These carry an address of the older kind in them.
odd6.addSubnet('2001::', 32, 'ipv6'); odd6.addSubnet('2002::', 16, 'ipv6');

/** Whether an address is on the internet, and not this computer or a device near it. */
function isPublic(address) {
	const kind = net.isIP(address);
	if (kind === 4 ? inside4.check(address) : kind !== 6 || !public6.check(address, 'ipv6') || odd6.check(address, 'ipv6')) { return false; }
	// Devices at home can have public addresses too.
	const near = new net.BlockList();
	for (const one of Object.values(os.networkInterfaces()).flat()) { if (one?.cidr) { near.addSubnet(one.address, Number(one.cidr.split('/')[1]), one.family === 'IPv6' ? 'ipv6' : 'ipv4'); } }
	return !near.check(address, kind === 6 ? 'ipv6' : 'ipv4');
}

/** Connects to what was allowed. The address that was looked at is the one that is used, so a name can't lead elsewhere later. */
function reach({ host, port }, how) {
	if (how === 'any' && (host === 'host.docker.internal' || host === 'localhost')) { host = '127.0.0.1'; }
	if (how !== 'any' && (net.isIP(host) ? !isPublic(host) : /(^|\.)(localhost|docker\.internal|local)$/.test(host))) { return; }
	const lookup = (asked, o, then) => dns.lookup(asked, { ...o, all: true }, (e, all) => {
		const fine = e ? [] : all.filter(a => how === 'any' || isPublic(a.address));
		if (!fine.length) { return then(e ?? new Error('It is not on the internet.')); }
		if (o.all) { then(null, fine); } else { then(null, fine[0].address, fine[0].family); }
	});
	return net.connect({ host, port, lookup, allowHalfOpen: true });
}

/** Passes a command of FreeHand's to the window, which shows a card for it (app/freehand.blood). Anything in the container can
 * ask this, so only the kind of question and the command come from there, never what runs here. */
function command(line, wire) {
	const asked = new PassThrough({ autoDestroy: false }), answer = new PassThrough({ autoDestroy: false });
	const parts = [];
	let kid, size = 0;
	wire.join(line, answer, asked, () => kid?.kill());
	asked.on('data', d => {
		size += d.length;
		if (kid || size > 1 << 20) { return wire.drop(line); }
		parts.push(d);
		if (d.at(-1) === 10) { ask(); }
	});
	// FreeHand stopped waiting. The window then stops the command.
	asked.on('end', () => wire.drop(line));
	function ask() {
		let kind, text;
		try { ({ kind, text } = JSON.parse(Buffer.concat(parts).toString())); } catch { }
		if (typeof text !== 'string' || text.includes('\0') || !['more', 'last', 'run'].includes(kind) || !setup.door) { return wire.drop(line); }
		const running = kind === 'run';
		kid = spawn(setup.tools[0], running ? ['-lc', text] : ['--agent-asks', kind], { argv0: running ? 'bash' : undefined, cwd: '/', env: { ...process.env, BLOODCODE_DOOR: setup.door }, stdio: ['pipe', 'pipe', 'pipe'] });
		const said = [[], []];
		[kid.stdout, kid.stderr].forEach((from, i) => from.on('data', d => said[i].push(d)));
		kid.stdin.on('error', () => { });
		kid.stdin.end(running ? '' : text);
		kid.on('error', () => wire.drop(line));
		kid.on('close', code => answer.end(JSON.stringify({ code: code ?? 126, said: said.map(s => Buffer.concat(s).toString('base64')) })));
	}
}

function start() {
	// What an earlier window left running in there ends.
	if (apple) { halt(); run(docker, ['start', name]); } else { run(docker, ['restart', '-t', '0', name]); }
	// Such a server of this computer has its usual port in there too, for programs that know no proxy.
	const ports = own.map(e => /^(?:localhost|host\.docker\.internal):(\d+)$/.exec(e)?.[1]).filter(Boolean);
	const hub = spawn(docker, ['exec', '-i', name, 'node', '/opt/bloodcode/inside.mjs', 'hub', ...ports], { stdio: ['pipe', 'pipe', 'inherit'] });
	const told = new Set();
	hub.stdin.on('error', () => { });
	const wire = new Wire(hub.stdout, hub.stdin, (line, to, kind) => {
		if (kind === READY) { return agent(); }
		if (to === 'tools') {
			const kid = spawn(setup.tools[0], setup.tools.slice(1), { stdio: ['pipe', 'pipe', 'ignore'] });
			kid.on('error', () => wire.drop(line));
			return wire.join(line, kid.stdout, kid.stdin, () => kid.kill());
		}
		if (to === 'command') { return command(line, wire); }
		const place = split(to.slice(4)), how = place ? allowed(place) : 'no';
		const refuse = () => {
			const what = to.slice(4, 300).replace(/[^\x21-\x7e]/g, '?');
			if (told.size < 100 && !told.has(what)) { told.add(what); process.stderr.write(`The container may not reach ${what}\n`); }
		};
		const far = how === 'no' ? undefined : reach(place, how);
		if (!far) { refuse(); return wire.send(GONE, line); }
		far.on('connect', () => wire.send(READY, line));
		far.on('error', e => { if (e.message === 'It is not on the internet.') { refuse(); } });
		wire.join(line, far, far);
	}, () => { say('The container sent something that is too large.'); over(1); });
	const over = code => { hub.stdin.end(); hub.on('close', () => process.exit(code)); setTimeout(() => process.exit(code), 3000); };
	hub.on('error', e => stop(e.message));
	hub.on('close', () => process.exit(1));
	for (const s of ['SIGTERM', 'SIGHUP', 'SIGINT']) { process.on(s, () => over(1)); }
	function agent() {
		// Without a value Docker takes it from its own environment, so it is in no command line and not in the container's settings.
		const given = (setup.names ?? []).filter(v => process.env[v]).flatMap(v => ['-e', v]);
		const kid = spawn(docker, ['exec', '-i', '-w', setup.root ?? top, ...given, name, ...setup.command], { stdio: 'inherit' });
		kid.on('error', e => stop(e.message));
		kid.on('close', code => over(code ?? 1));
	}
}

try {
	switch (process.argv[2]) {
		case 'make': await make(); break;
		case 'run': start(); break;
		case 'stop': if (!answers()) { stop(`${engine} does not answer.`); } if (has('container', name)) { halt(); } break;
		case 'remove': run(docker, ['rm', '-f', name], { may: true }); for (const kind of ['link', 'git', 'agent', 'limited', 'said', 'engine', 'step', 'picked', 'model', 'models']) { fs.rmSync(path.join(setup.state, `${name}.${kind}`), { recursive: true, force: true }); } break;
		default: stop('usage: box.mjs make|run|stop|remove SETUP');
	}
} catch (e) { stop(e.message); }
