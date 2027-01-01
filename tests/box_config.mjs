// Checks what is said of a dev container before it starts, and which folders it gets.
//
//     node tests/box_config.mjs
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { look, parse, places } from '../tools/exthost/container/config.mjs';

const top = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'bloodcode-config-')));
const at = (...p) => path.join(top, ...p);
const write = (name, text) => { fs.mkdirSync(path.dirname(at(name)), { recursive: true }); fs.writeFileSync(at(name), typeof text === 'string' ? text : JSON.stringify(text)); };
const git = (dir, ...args) => execFileSync('git', ['-C', at(dir), '-c', 'user.name=t', '-c', 'user.email=t@localhost', '-c', 'protocol.file.allow=always', ...args], { stdio: ['ignore', 'pipe', 'pipe'], encoding: 'utf8' });
const home = at('home');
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
	check('everything that the container brings is in the sum', () => {
		assert.match(look(at('repo')).error, /no \.devcontainer/);
		write('repo/.devcontainer/devcontainer.json', '[');
		assert.match(look(at('repo')).error, /mistake/);
		const given = { build: { dockerfile: '../Dockerfile', options: ['--network=host'] }, dockerComposeFile: ['../compose.yml'], runArgs: ['--privileged'], mounts: ['source=${localEnv:HOME},target=/h,type=bind'], features: { './own': {} } };
		write('repo/.devcontainer/devcontainer.json', given);
		write('repo/Dockerfile', 'FROM x');
		write('repo/compose.yml', 'include:\n  - more.yml\nservices:\n  a:\n    env_file: "a.env"\n');
		write('repo/more.yml', 'services: {}\n');
		write('repo/a.env', 'A=1');
		write('repo/.devcontainer/own/install.sh', 'echo');
		const first = look(at('repo'));
		assert.equal(first.always, false);
		assert.deepEqual(first.runs, []);
		assert.deepEqual(first.takes, ['HOME']);
		assert.deepEqual(first.options, ['mounts: ["source=${localEnv:HOME},target=/h,type=bind"]', 'runArgs: ["--privileged"]', 'features: {"./own":{}}', 'build.options: ["--network=host"]']);
		assert.deepEqual(first.files.map(f => f.name), ['.devcontainer/devcontainer.json', 'compose.yml', 'more.yml']);
		assert.equal(look(at('repo')).sum, first.sum);
		const sums = new Set([first.sum]);
		for (const name of ['Dockerfile', 'compose.yml', 'more.yml', 'a.env', '.devcontainer/own/install.sh', '.env', '.devcontainer/new']) {
			fs.appendFileSync(at('repo', name), '\n# more');
			sums.add(look(at('repo')).sum);
		}
		assert.equal(sums.size, 8);
	});
	check('a command for this computer is shown each time, as it is', () => {
		for (const [command, runs] of [['make\u202E x', ['make\uFFFD x']], [['a', 'b c'], ['["a","b c"]']], [{ one: 'x', two: ['y'] }, ['x', '["y"]']]]) {
			write('repo/.devcontainer/devcontainer.json', { image: 'x', initializeCommand: command });
			const said = look(at('repo'));
			assert.deepEqual([said.always, said.runs], [true, runs]);
		}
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
