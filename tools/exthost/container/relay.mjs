// Runs in a dev container: starts the extension host there and joins its socket to what comes in and goes out here.
//
//     node relay.mjs HOST_SCRIPT
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import path from 'node:path';

// Others in the container can't look into a folder that is made like this.
const dir = mkdtempSync(path.join(tmpdir(), 'bloodcode-'));
let kid;
// What extensions started belongs to the group of the host, and would stay in the container.
const end = code => {
	try { process.kill(-kid.pid, 'SIGKILL'); } catch { }
	rmSync(dir, { recursive: true, force: true });
	process.exit(code);
};
const server = createServer(line => {
	server.close();
	process.stdin.pipe(line);
	line.pipe(process.stdout);
	line.on('error', () => end(1));
	line.on('close', () => setTimeout(end, 500, 0));
});
process.stdin.on('end', () => setTimeout(end, 2000, 0));
for (const s of [process.stdin, process.stdout]) { s.on('error', () => end(1)); }
for (const s of ['SIGTERM', 'SIGHUP', 'SIGINT']) { process.on(s, () => end(1)); }
server.listen(path.join(dir, 'host.sock'), () => {
	kid = spawn(process.execPath, [process.argv[2], '--skipWorkspaceStorageLock'], { env: { ...process.env, VSCODE_EXTHOST_IPC_HOOK: path.join(dir, 'host.sock') }, stdio: ['ignore', 2, 2], detached: true });
	kid.on('exit', code => end(code ?? 1));
});
