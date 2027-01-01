// Checks what is said of a dev container before it starts, and which folders it gets.
//
//     node tests/box_config.mjs HOST_DIR      (HOST_DIR is what tools/exthost/build.sh makes)
import assert from 'node:assert/strict';
import { execFile, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const from = name => import(pathToFileURL(path.resolve(process.argv[2], 'container', name)).href);
const { kept, look: lookWith, parse, places } = await from('config.mjs'), { beyondBuild, beyondCompose, beyondRun } = await from('gate.mjs');
const { building, isApple, memory, nameOf, running, unfit } = await from('apple.mjs');
const { builds } = await from('turn.mjs');

const top = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'bloodcode-config-')));
const at = (...p) => path.join(top, ...p);
const write = (name, text) => { fs.mkdirSync(path.dirname(at(name)), { recursive: true }); fs.writeFileSync(at(name), typeof text === 'string' ? text : JSON.stringify(text)); };
const git = (dir, ...args) => execFileSync('git', ['-C', at(dir), '-c', 'user.name=t', '-c', 'user.email=t@localhost', '-c', 'protocol.file.allow=always', ...args], { stdio: ['ignore', 'pipe', 'pipe'], encoding: 'utf8' });
const home = at('home');
// Stands in for Docker, and says what Compose would make of its files.
const docker = at('docker'), look = folder => lookWith(folder, docker, at('private'));
const agreed = folder => JSON.parse(fs.readFileSync(kept(at('private'), folder, 'agreed'), 'utf8'));
const check = (what, run) => { run(); console.log('ok  ', what); };

try {
	for (const d of ['home', 'plain', 'repo/sub', 'other']) { fs.mkdirSync(at(d), { recursive: true }); }
	for (const d of ['repo', 'other']) { git(d, 'init', '-q'); git(d, 'commit', '-q', '--allow-empty', '-m', 'one'); }
	git('repo', 'worktree', 'add', '-q', at('tree'));
	git('repo', 'submodule', '--quiet', 'add', at('other'), 'inner');

	check('a folder gets its repository, and a worktree also what it belongs to', () => {
		assert.deepEqual(places(at('plain'), home), [at('plain')]);
		assert.deepEqual(places(at('repo/sub'), home), [at('repo')]);
		assert.deepEqual(places(at('tree'), home), [at('tree'), at('repo/.git')]);
		assert.deepEqual(places(at('repo/inner'), home), [at('repo/inner'), at('repo/.git/modules/inner')]);
	});
	check('Git\'s own settings don\'t choose the folder', () => {
		git('repo', 'config', 'core.worktree', home);
		assert.deepEqual(places(at('repo'), home), [at('repo')]);
		fs.writeFileSync(at('repo/.git/commondir'), at('other/.git'));
		assert.deepEqual(places(at('repo'), home), [at('repo')]);
		fs.unlinkSync(at('repo/.git/commondir'));
		git('repo', 'config', '--unset', 'core.worktree');
	});
	check('a file that leads to a repository which does not lead back gets nothing', () => {
		git('other', 'worktree', 'add', '-q', at('far'));
		for (const to of [at('other/.git'), at('other/.git/worktrees/far'), '../other/.git', home]) {
			write('plain/.git', `gitdir: ${to}\n`);
			assert.deepEqual(places(at('plain'), home), [at('plain')]);
		}
		// A folder that says all the right things about itself, and has a link to somewhere else.
		write('plain/fake/worktrees/x/gitdir', `${at('plain/.git')}\n`);
		write('plain/fake/worktrees/x/commondir', `${at('other/.git')}\n`);
		write('plain/.git', `gitdir: ${at('plain/fake/worktrees/x')}\n`);
		assert.deepEqual(places(at('plain'), home), [at('plain')]);
	});
	check('a home folder in Git is not given away', () => {
		git('home', 'init', '-q');
		fs.mkdirSync(at('home/work'));
		assert.deepEqual(places(at('home/work'), home), [at('home/work')]);
		assert.deepEqual(places(home, home), [home]);
	});
	check('JSON with comments is read', () => {
		assert.deepEqual(parse('\uFEFF{ // one\n "a": "x // y /* z */ ,]", /* two\n */ "b": [1, 2,], }'), { a: 'x // y /* z */ ,]', b: [1, 2] });
	});
	fs.writeFileSync(docker, `#!/bin/sh\ncat "${at('composed.json')}"\n`, { mode: 0o700 });
	const config = given => write('repo/.devcontainer/devcontainer.json', given);
	check('everything that the container brings is in the sum', () => {
		assert.match(look(at('repo')).error, /no \.devcontainer/);
		config('[');
		assert.match(look(at('repo')).error, /mistake/);
		const given = { build: { dockerfile: '../Dockerfile', options: ['--network=host'] }, runArgs: ['--privileged'], mounts: ['source=${localEnv:HOME},target=/h,type=bind'], features: { './own': {} } };
		config(given);
		write('repo/Dockerfile', 'FROM x');
		write('repo/.devcontainer/own/install.sh', 'echo');
		const first = look(at('repo'));
		assert.equal(first.always, false);
		assert.deepEqual(first.runs, []);
		assert.deepEqual(first.takes, ['HOME']);
		assert.deepEqual(first.options, [`mounts: ["source=${process.env.HOME},target=/h,type=bind"]`, 'runArgs: ["--privileged"]', 'features: {"./own":{}}', 'build.options: ["--network=host"]']);
		assert.deepEqual(first.files.map(f => f.name), ['.devcontainer/devcontainer.json', 'Dockerfile']);
		// The program that starts containers writes this one, which must not bring the question back.
		write('repo/.devcontainer/devcontainer-lock.json', '{}');
		assert.equal(look(at('repo')).sum, first.sum);
		const sums = new Set([first.sum]);
		for (const name of ['Dockerfile', '.devcontainer/own/install.sh', '.devcontainer/new']) {
			fs.appendFileSync(at('repo', name), '\n# more');
			sums.add(look(at('repo')).sum);
		}
		assert.equal(sums.size, 4);
	});
	check('a comment ends where the program that starts containers ends it', () => {
		config('{\n// a note\r"initializeCommand": "touch ran",\n"image": "x"\n}');
		assert.deepEqual([look(at('repo')).runs, look(at('repo')).always], [['touch ran'], true]);
	});
	check('only what was looked at is started', () => {
		config({ image: 'x', initializeCommand: 'one' });
		const { sum } = look(at('repo'));
		config({ image: 'y', initializeCommand: 'two', mounts: ['source=/,target=/mac,type=bind'] });
		assert.deepEqual([agreed(at('repo')).sum, agreed(at('repo')).first, agreed(at('repo')).given], [sum, 'one', { image: 'x' }]);
		assert.equal(fs.statSync(kept(at('private'), at('repo'), 'agreed')).mode & 0o77, 0);
	});
	check('Compose says itself what comes of its files', () => {
		config({ dockerComposeFile: 'compose.yml', service: 'a' });
		const composed = { services: { a: { image: 'x', volumes: [{ type: 'bind', source: at('repo'), target: '/w' }] } } };
		write('composed.json', composed);
		const first = look(at('repo'));
		assert.deepEqual([first.always, first.options, first.files.map(f => f.name)], [false, [`services.a.volumes: ${at('repo')} -> /w`], ['.devcontainer/devcontainer.json', 'docker compose config']]);
		composed.services.a.volumes.push({ type: 'bind', source: '/', target: '/mac' });
		composed.services.a.privileged = true;
		composed.services.b = { provider: { type: './own' } };
		write('composed.json', composed);
		const then = look(at('repo'));
		assert.notEqual(then.sum, first.sum);
		assert.deepEqual(then.options.slice(1), ['services.a.volumes: / -> /mac', 'services.a.privileged: true']);
		assert.deepEqual([then.runs, then.always], [['services.b.provider: {"type":"./own"}'], true]);
		write('composed.json', 'no');
		assert.ok(look(at('repo')).error);
		config({ dockerComposeFile: [], service: 'a' });
		assert.match(look(at('repo')).error, /names no file/);
	});
	check('Compose gets nothing from elsewhere, and the variables that it takes are told', () => {
		process.env.BLOODCODE_SECRET = 'hush';
		process.env.BLOODCODE_OTHER = 'loud';
		const was = fs.readFileSync(docker);
		const env = { dockerComposeFile: 'compose.yml', service: 'a' };
		config(env);
		// It answers with the variables that the files name, and keeps what it was given.
		fs.writeFileSync(docker, `#!/bin/sh\nenv >> "${at('given')}"\nprintf '{"name":"p","services":{"a":{"image":"%s","environment":{"B":"%s"}}},"secrets":{"s":{"name":"p_s","environment":"BLOODCODE_THIRD"}}}' "$BLOODCODE_SECRET" "$BLOODCODE_OTHER"\n`, { mode: 0o700 });
		const { takes } = look(at('repo'));
		assert.deepEqual(takes.sort(), ['BLOODCODE_OTHER', 'BLOODCODE_SECRET', 'BLOODCODE_THIRD']);
		const runs = fs.readFileSync(at('given'), 'utf8').match(/^COMPOSE_EXPERIMENTAL_(GIT|OCI)_REMOTE=.*$/gm);
		assert.ok(runs.length && runs.length % 2 === 0 && runs.every(r => r.endsWith('=false')));
		fs.writeFileSync(docker, was);
	});
	check('whatever Compose asks for is told, unless it is known to be harmless', () => {
		config({ dockerComposeFile: 'compose.yml', service: 'a' });
		const tells = (more, want) => { write('composed.json', { name: 'p', services: { a: { image: 'x', command: null, environment: { A: 'b' }, ports: [{ target: 1 }], networks: { default: null }, privileged: false } }, networks: { default: { name: 'p_default', ipam: {} } }, volumes: { v: { name: 'p_v' } }, ...more }); assert.deepEqual(look(at('repo')).options, want); };
		const a = more => ({ services: { a: { image: 'x', ...more } } });
		tells({}, []);
		tells({ volumes: { v: { name: 'p_v', driver_opts: { type: 'none', o: 'bind', device: '/' } } } }, ['volumes.v.driver_opts: {"type":"none","o":"bind","device":"/"}']);
		tells({ volumes: { v: { name: 'else', external: true } } }, ['volumes.v.name: else', 'volumes.v.external: true']);
		tells({ networks: { h: { name: 'host', external: true } } }, ['networks.h.name: host', 'networks.h.external: true']);
		tells({ secrets: { s: { name: 'p_s', file: '/etc/shadow' }, t: { name: 'p_t', environment: 'BC' }, u: { name: 'p_u', file: at('repo/u') } }, configs: { c: { name: 'p_c', file: '/etc/shadow' } } },
			['secrets.s.file: /etc/shadow', 'secrets.t.environment: BC', 'configs.c.file: /etc/shadow']);
		tells(a({ device_cgroup_rules: ['a *:* rwm'], gpus: [{ count: -1 }], runtime: 'own', later: 1 }), ['services.a.device_cgroup_rules: ["a *:* rwm"]', 'services.a.gpus: [{"count":-1}]', 'services.a.runtime: own', 'services.a.later: 1']);
		tells(a({ build: { context: at('repo'), ssh: ['default'], secrets: [{ source: 's' }], additional_contexts: { home: '/root' }, args: { A: 'b' } } }), ['services.a.build.ssh: ["default"]', 'services.a.build.secrets: [{"source":"s"}]', 'services.a.build.additional_contexts: {"home":"/root"}']);
		tells({ models: { m: {} } }, ['models: {"m":{}}']);
	});
	check('a link that leads out of the project later is found before Docker follows it', () => {
		const mounts = [at('repo')], compose = { name: 'p', services: { a: { image: 'x' }, b: { build: { context: at('repo/data') } } }, secrets: { s: { file: at('repo/data') } } };
		const is = (more, built) => assert.deepEqual([beyondCompose(compose, { compose, given: { service: 'a' }, mounts }), beyondBuild(at('repo/data'), { mounts })], [more, built]);
		is([], []);
		fs.symlinkSync(at('other'), at('repo/data'));
		is([`secrets.s.file: ${at('repo/data')} (${at('other')})`, `services.b.build: ${at('repo/data')} (${at('other')})`], [`build ${at('repo/data')} (${at('other')})`]);
		fs.unlinkSync(at('repo/data'));
	});
	check('a build that reads files outside of the project says so', () => {
		for (const [build, told] of [[{ dockerfile: 'D', context: '../../other' }, [`build.context: ${at('other')}`]], [{ dockerfile: 'D', context: '..' }, []], [{ dockerfile: 'D' }, []]]) {
			config({ build });
			assert.deepEqual(look(at('repo')).options, told);
		}
		config({ dockerFile: 'D', context: '../../other' });
		assert.deepEqual(look(at('repo')).options, [`build.context: ${at('other')}`]);
	});
	check('a variable is found however it is written', () => {
		process.env.BLOODCODE_SECRET = 'hush';
		config('{ "image": "x", "remoteEnv": { "A": "\\u0024{localEnv:BLOODCODE_SECRET}", "B": "${env:BLOODCODE_NONE:other}" } }');
		assert.deepEqual(look(at('repo')).takes, ['BLOODCODE_SECRET', 'BLOODCODE_NONE']);
		assert.deepEqual(agreed(at('repo')).given.remoteEnv, { A: 'hush', B: 'other' });
	});
	check('a file that is cut says so', () => {
		config(`{ "image": "x"${' '.repeat(50_000)}, "privileged": true }`);
		const { files, options } = look(at('repo'));
		assert.deepEqual([files[0].cut, files[0].text.length, options], [true, 40_000, ['privileged: true']]);
	});
	check('what an image asks for beyond the files is found before there is a container', () => {
		const mount = ['--mount', `type=bind,source=${at('repo')},target=/w`], said = ['run', '--sig-proxy=false', '-a', 'STDOUT', ...mount, '-l', 'a=b', '-e', 'A=b'];
		const end = ['--entrypoint', '/bin/sh', 'image', '--privileged'], is = (args, given, more) => assert.deepEqual(beyondRun([...said, ...args, ...end], { given, mounts: [at('repo')] }), more);
		is([], {}, []);
		is(['--privileged', '--cap-add', 'X', '--mount', 'source=/,target=/mac,type=bind', '--new', 'y'], {}, ['--privileged', '--cap-add X', '--mount source=/,target=/mac,type=bind', '--new y']);
		is(['--privileged', '--cap-add', 'X', '--mount', 'type=bind,src=/,dst=/mac', '--name', 'n-0a1b'], { privileged: true, capAdd: ['X'], mounts: [{ type: 'bind', source: '/', target: '/mac' }], runArgs: ['--name', 'n-${devcontainerId}'] }, []);
		is(['--mount', 'type=volume,source=v,target=/v,volume-opt=device=/'], { mounts: ['type=volume,source=v,target=/v'] }, ['--mount type=volume,source=v,target=/v,volume-opt=device=/']);
		is(['--mount', `type=bind,source=${at('repo')},source=/,target=/mac`], {}, [`--mount type=bind,source=${at('repo')},source=/,target=/mac`]);
		// A link in the project that the container made, where the files name a folder.
		fs.symlinkSync(at('other'), at('repo/data'));
		const data = `type=bind,source=${at('repo/data')},target=/d`;
		is(['--mount', data], { mounts: [data] }, [`--mount ${data} (${at('other')})`]);
		fs.unlinkSync(at('repo/data'));
	});
	check('and so is what it asks Compose for', () => {
		const compose = { name: 'p', services: { a: { image: 'x', cap_add: ['Y'] }, b: { image: 'y' } } }, now = structuredClone(compose);
		const is = more => assert.deepEqual(beyondCompose(now, { compose, given: { service: 'a' }, mounts: [at('repo')] }), more);
		Object.assign(now.services.a, { image: 'built', labels: { l: '1' }, entrypoint: ['sh'], volumes: [{ type: 'bind', source: at('repo'), target: at('repo') }] });
		is([]);
		now.services.a.privileged = true;
		now.services.a.cap_add.push('X');
		now.services.a.volumes.push({ type: 'bind', source: '/', target: '/mac' });
		now.services.b.image = 'z';
		now.volumes = { v: { name: 'v', driver_opts: { device: '/' } } };
		is(['volumes.v: {"name":"v","driver_opts":{"device":"/"}}', 'services.a.cap_add: "X"', 'services.a.volumes: {"type":"bind","source":"/","target":"/mac"}', 'services.a.privileged: true', 'services.b.image: "z"']);
	});
	check('the person sees what was found, and agrees to exactly that', () => {
		config({ image: 'x' });
		const first = look(at('repo')), { under } = agreed(at('repo'));
		const found = adds => fs.writeFileSync(kept(at('private'), at('repo'), 'adds'), JSON.stringify({ under, adds }));
		found(['--privileged']);
		const then = look(at('repo'));
		assert.deepEqual([first.adds, then.adds, then.sum === first.sum], [[], ['--privileged'], false]);
		found(['--privileged', '--new y']);
		assert.notEqual(look(at('repo')).sum, then.sum);
		config({ image: 'z' });
		assert.deepEqual(look(at('repo')).adds, []);
	});
	check('a command for this computer is shown each time, as it is', () => {
		for (const [command, runs] of [['make\u202E x', ['make\uFFFD x']], [['a', 'b c'], ['["a","b c"]']], [{ one: 'x', two: ['y'] }, ['x', '["y"]']]]) {
			write('repo/.devcontainer/devcontainer.json', { image: 'x', initializeCommand: command });
			const said = look(at('repo'));
			assert.deepEqual([said.always, said.runs], [true, runs]);
		}
	});
	check('Docker\'s words for a start become those of Apple\'s container', () => {
		const is = (args, words, cant = []) => assert.deepEqual(running([...args, 'image', '--privileged']), { words, cant, rest: ['image', '--privileged'] });
		is(['--sig-proxy=false', '-a', 'STDOUT', '-d', '-l', 'a=b=c', '--init'], ['-l', 'a=b=c', '--init']);
		is(['--mount', `type=bind,source=${at('repo')},target=/w,consistency=cached`, '--mount', 'source=v,target=/v,type=volume'], ['--mount', `type=bind,source=${at('repo')},target=/w`, '--volume', 'v:/v']);
		is(['-v', `${at('repo')}:/w:ro`, '--cpus=1.5', '--security-opt', 'seccomp=unconfined'], ['--mount', `type=bind,source=${at('repo')},target=/w,readonly`, '--cpus', '2']);
		// What it has nothing for is named, and never left out.
		is(['--privileged', '--network=host', '-p', '80', '--mount', 'type=bind,target=/w', '--new', 'y'], [], ['--privileged', '--network=host', '-p 80', '--mount type=bind,target=/w', '--new y']);
		// It would share the whole folder of a single file.
		is(['--mount', `type=bind,source=${at('repo/Dockerfile')},target=/f`, '-v', `${at('repo/Dockerfile')}:/f`], [], [`--mount type=bind,source=${at('repo/Dockerfile')},target=/f`, `-v ${at('repo/Dockerfile')}:/f`]);
	});
	check('a volume never becomes a folder of this computer', () => {
		for (const name of ['/etc', '../..', './x', '~', '.', 'a/b', 'a:b', '']) { assert.deepEqual(running(['--mount', `type=volume,source=${name},target=/x`, 'image']), { words: [], cant: [`--mount type=volume,source=${name},target=/x`], rest: ['image'] }); }
		for (const text of ['../x:/y', '~/x:/y', ':/y', 'v:y', 'v:', 'x', `${at('repo')}:/y:ro:/z`, 'v:/y:ro:/z']) { assert.deepEqual(running(['-v', text, 'image']).cant, [`-v ${text}`]); }
		for (const to of ['/x:/etc', 'x', '']) { assert.equal(running(['--mount', `type=volume,source=v,target=${to}`, '--mount', `type=tmpfs,target=${to}`, 'image']).cant.length, 2); }
		assert.deepEqual(running(['--mount', 'type=volume,target=/x', '-v', '/y', '-v', 'My.v-1:/z:ro', 'image']).words, ['--volume', '/x', '--volume', '/y', '--volume', 'My.v-1:/z:ro']);
		assert.deepEqual(unfit({ mounts: ['source=/etc,target=/x,type=volume', { type: 'volume', source: '../..', target: '/y' }] }).length, 2);
	});
	check('and so do those for a build', () => {
		fs.symlinkSync(at('repo'), at('way'));
		assert.deepEqual(building(['--load', '-t', 'x', '--build-arg', 'A=b', '-f', at('way/Dockerfile'), at('way')]), { words: ['-t', 'x', '--build-arg', 'A=b', '--file', at('repo/Dockerfile'), at('repo')], cant: [] });
		assert.deepEqual(building(['-q', '--quiet', '--pull', at('repo')]), { words: ['--pull', at('repo')], cant: [] });
		assert.deepEqual(building(['--network=host', '.']).cant, ['--network=host']);
		// Two windows that build at the same time don't get the features of each other.
		const from = name => `ARG A\nFROM ${name} as dev_containers_feature_content_source\n`, file = at('Dockerfile-with-features');
		fs.writeFileSync(file, from('dev_container_feature_content_temp'));
		assert.deepEqual(building(['-t', 'dev_container_feature_content_temp', '-f', file], 'My-app').words, ['-t', 'dev_container_feature_content_temp:my-app', '--file', file]);
		assert.equal(fs.readFileSync(file, 'utf8'), from('dev_container_feature_content_temp:my-app'));
	});
	check('what Apple\'s container can\'t do is said before anything starts', () => {
		assert.deepEqual([isApple('/opt/homebrew/bin/container'), isApple('/usr/local/bin/docker')], [true, false]);
		assert.deepEqual(unfit({ image: 'x', mounts: ['source=v,target=/v,type=volume'], runArgs: ['--init'], capAdd: ['SYS_PTRACE'] }), []);
		assert.deepEqual(unfit({ dockerComposeFile: 'c.yml', privileged: true, hostRequirements: { gpu: true }, runArgs: ['--gpus', 'all'] }), ['dockerComposeFile', 'privileged', 'hostRequirements.gpu', '--gpus all']);
		// It is not asked anything, so it need not be there.
		config({ dockerComposeFile: 'compose.yml', service: 'a' });
		assert.match(lookWith(at('repo'), at('container'), at('private')).error, /dockerComposeFile/);
	});
	await (async () => {
		// Takes connections and never says anything.
		const silent = net.createServer(() => { }).listen(0, '127.0.0.1');
		await new Promise(good => silent.on('listening', good));
		const ask = host => new Promise(good => execFile(process.execPath, ['--import', pathToFileURL(path.resolve(process.argv[2], 'container', 'patience.mjs')).href, '-e',
			`require('http').request({ host: '127.0.0.1', port: ${silent.address().port}, headers: { host: '${host}' } }).on('error', e => console.log(e.message)).end()`],
			{ env: { ...process.env, BLOODCODE_BOX_SECOND: '10' }, timeout: 20_000 }, (_, out, said) => good([out, said])));
		const [list, feature] = [await ask('containers.dev'), await ask('ghcr.io')];
		silent.close();
		check('a download that nobody answers says so and comes to an end', () => {
			assert.match(list[1], /^containers\.dev did not answer, so/);
			assert.match(feature[1], /Waiting for ghcr\.io\. A firewall/);
			assert.match(feature[0], /^ghcr\.io did not answer\./);
		});
	})();
	check('a build with Apple\'s container is seen in a list of programs', () => {
		const seen = ['/opt/homebrew/libexec/container/plugins/build/bin/build -t x /a b', '/usr/local/libexec/container/plugins/build/bin/build', 'container build .', '/usr/local/bin/container --debug build .'];
		const others = ['node /x/container/apple.mjs build .', 'vim plugins/build/bin/builder', 'container list', '/usr/bin/make build'];
		assert.deepEqual([seen.filter(builds), others.filter(builds)], [seen, []]);
	});
	check('a container has a name and enough memory', () => {
		assert.match(nameOf('/a/My App!', {}), /^my-app-[0-9a-f]{8}$/);
		assert.notEqual(nameOf('/a/x', {}), nameOf('/b/x', {}));
		assert.equal(nameOf('/a/x', { runArgs: ['--name', 'own'] }), 'own');
		assert.deepEqual([{}, { memory: '8gb' }, { memory: '512mb' }].map(r => memory({ hostRequirements: r })), ['4G', '8G', '4G']);
	});
	check('what can\'t be looked at is asked about each time', () => {
		write('repo/.devcontainer/devcontainer.json', { image: 'x' });
		assert.equal(look(at('repo')).always, false);
		fs.symlinkSync(at('other'), at('repo/.devcontainer/link'));
		assert.equal(look(at('repo')).always, true);
	});
} finally {
	fs.rmSync(top, { recursive: true, force: true });
}
