// Apple's builder loses files when several images are built at once. So agents and dev containers, in all windows, take turns.
// tools/agentbox/box.mjs finds it here in the repository and where Homebrew installs both folders.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

// A service that hangs must not hold this program, or it loses its turn.
const ask = (program, args, seconds = 8) => { const r = spawnSync(program, args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 1 << 28, timeout: seconds * 1000, killSignal: 'SIGKILL' }); return r.status === 0 ? (r.stdout ?? '').trim() : ''; };

/** Whether a program is there. One of someone else counts too. */
const lives = pid => { try { process.kill(pid, 0); return true; } catch (e) { return e.code !== 'ESRCH'; } };
const pause = ms => new Promise(good => setTimeout(good, ms));

/**
 * Does `work` while nobody else who shares the folder `state` does such work. `waits` is called once when it has to wait.
 * The one whose turn it is touches the file every few seconds, and after 30 seconds without that another takes over. So
 * `work` must leave this program free: `spawn` for what takes long, and never `spawnSync`.
 */
export async function alone(state, work, waits) {
	const turn = path.join(state, 'turn'), mine = `${turn}-${process.pid}`, left = `${mine}-left`;
	const read = () => { try { return `${fs.readFileSync(turn, 'utf8')} ${fs.statSync(turn).mtimeMs}`; } catch { return ''; } };
	fs.mkdirSync(state, { recursive: true });
	fs.writeFileSync(mine, `${process.pid}`);
	const give = () => { fs.rmSync(mine, { force: true }); if (read().split(' ')[0] === `${process.pid}`) { fs.rmSync(turn, { force: true }); } };
	process.on('exit', give);
	for (let seen = '', same = 0; ;) {
		// A link is made whole or not at all.
		try { fs.linkSync(mine, turn); break; } catch (e) { if (e.code !== 'EEXIST') { throw e; } }
		const now = read();
		if (!now) { continue; }
		const gone = !lives(Number(now.split(' ')[0]));
		if (!seen && !gone) { waits(); }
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
	for (const old of fs.readdirSync(state)) { const pid = Number(/^turn-(\d+)/.exec(old)?.[1]); if (pid && !lives(pid)) { fs.rmSync(path.join(state, old), { force: true }); } }
	const touch = setInterval(() => { const now = new Date(); try { fs.utimesSync(turn, now, now); } catch { /* It was taken away. */ } }, 5000);
	try { return await work(); } finally { clearInterval(touch); give(); }
}

/**
 * Whether a line of `ps` is a build with Apple's `container`. That program becomes its plugin for it, which runs as
 * `.../plugins/build/bin/build -t ...`, wherever it was installed. Ours for dev containers has the words of the first.
 */
export function builds(line) {
	if (/\/plugins\/build\/bin\/build(\s|$)/.test(line)) { return true; }
	const words = line.trim().split(/\s+/);
	return words.some((w, i) => /^container[\w-]*$/.test(path.basename(w)) && path.basename(words[i - 1] ?? '') !== 'apple.mjs' && words.slice(i + 1).find(x => !x.startsWith('-')) === 'build');
}

/**
 * Apple's builder is a virtual machine of its own that the first build starts, and that nobody stops. Call this before a
 * build, and what it gives afterwards: that stops the builder if it did not run before and nobody else builds. Its cache stays.
 */
export function builder(container) {
	const runs = () => ask(container, ['builder', 'status', '--quiet']) !== '', before = runs();
	return () => {
		if (before || !runs()) { return; }
		const all = ask('/bin/ps', ['-axww', '-o', 'command=']);
		if (!all || all.split('\n').some(builds)) { return; }
		ask(container, ['builder', 'stop'], 15);
	};
}
