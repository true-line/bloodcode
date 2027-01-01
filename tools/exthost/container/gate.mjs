// Stands in front of Docker while a dev container starts. An image, and what is built into one, can ask for more than the
// project's files say: folders, rights, devices. Here it is known what Docker is really asked for. If that is more than the
// person agreed to, no container is made, and the person is asked again.
//
//     node gate.mjs DIR DOCKER_ARGUMENT...        (DIR is made by up.mjs, with what was agreed to in it)
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { building, running } from './apple.mjs';

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const isIn = (inner, outer) => inner === outer || inner.startsWith(outer === '/' ? '/' : `${outer}/`);
const real = p => { try { return fs.realpathSync.native(p); } catch { return p; } };
/** Whether a text is the expected one. Only the name of the container is filled in later. */
const fits = (text, expected) => new RegExp(`^${expected.split('${devcontainerId}').map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[0-9a-z]+')}$`).test(text);

/** A mount in one form, however it was written. */
function mountOf(m) {
	const out = {};
	for (const [k, v] of typeof m === 'string' ? m.split(',').map(p => { const i = p.indexOf('='); return i < 0 ? [p, 'true'] : [p.slice(0, i), p.slice(i + 1)]; }) : Object.entries(m)) {
		const name = { src: 'source', dst: 'target', destination: 'target', ro: 'readonly' }[k] ?? k;
		if (name !== 'consistency') { (out[name] ??= []).push(String(v)); }
	}
	out.type ??= ['volume'];
	return JSON.stringify(Object.entries(out).sort(([a], [b]) => a < b ? -1 : 1));
}

/** Whether a folder is one that the container gets anyway. A link in one can lead anywhere. */
const isGiven = (source, mounts) => mounts.some(m => isIn(real(source), real(m)));

/** Where a path in the project leads, if a link takes it out of there. The files that were agreed to don't say that. */
const strays = (p, mounts) => typeof p === 'string' && mounts.some(m => isIn(p, m)) && !isGiven(p, mounts) ? real(p) : '';

/** A folder to build from that leads out of the project. */
export function beyondBuild(from, { mounts }) { const to = strays(from, mounts); return to ? [`build ${from} (${to})`] : []; }

/** What `docker run` is asked for beyond what was agreed to. */
export function beyondRun(args, agreed) {
	const { given, mounts } = agreed, out = [], rest = args.slice(1);
	const own = (given.runArgs ?? []).map(String);
	for (let i = 0; own.length && i + own.length <= rest.length; i++) { if (own.every((w, k) => fits(rest[i + k], w))) { rest.splice(i, own.length); break; } }
	const known = [given.mounts ?? [], given.workspaceMount ?? []].flat().map(mountOf);
	const has = (list, v) => (given[list] ?? []).includes(v);
	while (rest.length && rest[0].startsWith('-')) {
		const word = rest.shift();
		if (['--sig-proxy=false', '--init'].includes(word)) { continue; }
		if (word === '--privileged') { if (given.privileged !== true) { out.push(word); } continue; }
		const value = rest.shift() ?? '';
		// Where it prints, what it is called, who it is in there, and variables. None of this computer's are left to take.
		if (['-a', '-l', '--label', '--entrypoint', '-e', '--env', '-u', '--user'].includes(word)) { continue; }
		if (word === '--cap-add' && has('capAdd', value) || word === '--security-opt' && has('securityOpt', value)) { continue; }
		if (word === '-p' && given.appPort !== undefined || word === '--gpus' && given.hostRequirements?.gpu) { continue; }
		if (word === '--mount') {
			const m = mountOf(value), parts = Object.fromEntries(JSON.parse(m)), source = parts.source?.[0];
			const bind = parts.type[0] === 'bind' && parts.source?.length === 1;
			if (bind && isGiven(source, mounts)) { continue; }
			// One that the files name, unless a link in the project now leads it to somewhere else.
			const to = bind && strays(source, mounts), moved = to ? ` (${to})` : '';
			if (!moved && known.some(k => fits(m, k))) { continue; }
			out.push(`${word} ${value}${moved}`);
			continue;
		}
		out.push(`${word} ${value}`);
	}
	return out;
}

/** The same for Docker Compose. `now` is what it makes of all its files, with the ones of the program that starts containers. */
export function beyondCompose(now, agreed) {
	const { compose, given, mounts } = agreed, out = [];
	const differ = (name, a, b) => { if (!same(a, b)) { out.push(`${name}: ${JSON.stringify(a ?? null)}`); } };
	for (const k of Object.keys(now)) { if (!['services', 'volumes'].includes(k)) { differ(k, now[k], compose[k]); } }
	for (const [k, v] of Object.entries(now.volumes ?? {})) { if (compose.volumes?.[k] === undefined ? Object.keys(v ?? {}).some(x => !['name', 'external'].includes(x)) : !same(v, compose.volumes[k])) { out.push(`volumes.${k}: ${JSON.stringify(v)}`); } }
	for (const kind of ['secrets', 'configs']) { for (const [name, s] of Object.entries(now[kind] ?? {})) { const to = strays(s?.file, mounts); if (to) { out.push(`${kind}.${name}.file: ${s.file} (${to})`); } } }
	for (const [name, s] of Object.entries(now.services ?? {})) {
		for (const from of [s.build?.context, ...Object.values(s.build?.additional_contexts ?? {})]) { const to = strays(from, mounts); if (to) { out.push(`services.${name}.build: ${from} (${to})`); } }
		const was = compose.services?.[name] ?? {}, mine = name === given.service;
		for (const k of Object.keys(s)) {
			const at = `services.${name}.${k}`;
			if (mine && ['entrypoint', 'command', 'labels', 'image', 'build', 'environment', 'user', 'init'].includes(k)) { continue; }
			if (k === 'privileged' && mine && given.privileged === true) { continue; }
			if (k !== 'volumes' && !(mine && ['cap_add', 'security_opt'].includes(k))) { differ(at, s[k], was[k]); continue; }
			for (const v of s[k] ?? []) {
				const bind = v.type === 'bind';
				if (bind && isGiven(v.source, mounts)) { continue; }
				const to = bind && strays(v.source, mounts), moved = to ? ` (${to})` : '';
				if (!moved && (was[k] ?? []).some(w => same(w, v))) { continue; }
				if (mine && (k === 'cap_add' && (given.capAdd ?? []).includes(v) || k === 'security_opt' && (given.securityOpt ?? []).includes(v))) { continue; }
				if (!moved && mine && k === 'volumes' && (given.mounts ?? []).map(mountOf).some(w => fits(mountOf({ type: v.type, source: v.source, target: v.target }), w))) { continue; }
				out.push(`${at}: ${JSON.stringify(v)}${moved}`);
			}
		}
	}
	return out;
}

function main(dir, ...args) {
	const agreed = JSON.parse(fs.readFileSync(path.join(dir, 'agreed.json'), 'utf8')), { docker, apple, env, secret } = JSON.parse(fs.readFileSync(path.join(dir, 'docker.json'), 'utf8'));
	// Compose fills variables in, also in what an image says. The rest may need them, to sign in to a registry for example.
	const how = { stdio: 'inherit', env: args[0] === 'compose' ? { ...process.env, ...secret } : env };
	const up = args[0] === 'compose' ? args.findIndex((w, i) => ['build', 'up', 'run', 'create', 'start'].includes(w) && !['-f', '--project-name', '--profile'].includes(args[i - 1])) : -1;
	// No use in asking for what can't be done.
	const cant = !apple ? [] : args[0] === 'run' ? running(args.slice(1)).cant : args[0] === 'build' ? building(args.slice(1)).cant : [];
	if (cant.length) { fs.writeFileSync(path.join(dir, 'cant.json'), JSON.stringify(cant)); return 1; }
	let more = [];
	if (['run', 'create'].includes(args[0])) { more = beyondRun(args, agreed); }
	// The folder that it builds from comes last.
	if (args[0] === 'build' || args[0] === 'buildx' && args[1] === 'build') { more = beyondBuild(args.at(-1), agreed); }
	if (up > 0) {
		const ran = spawnSync(docker, [...args.slice(0, up), '--profile', '*', 'config', '--format', 'json'], { ...how, stdio: ['ignore', 'pipe', 'inherit'], encoding: 'utf8', maxBuffer: 50_000_000 });
		if (ran.status !== 0) { return 1; }
		more = beyondCompose(JSON.parse(ran.stdout), agreed);
	}
	if (more.some(l => !agreed.adds.includes(l))) { fs.writeFileSync(path.join(dir, 'more.json'), JSON.stringify(more)); return 1; }
	return spawnSync(docker, args, how).status ?? 1;
}

if (process.argv[1] && real(process.argv[1]) === fileURLToPath(import.meta.url)) { process.exitCode = main(...process.argv.slice(2)); }
