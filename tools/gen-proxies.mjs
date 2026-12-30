// Prints the names in exthost/proxies.blood for a VS Code checkout.
//
//     node tools/gen-proxies.mjs VSCODE_DIR
//
// Needs esbuild where Node can find it. Compare the output with proxies.blood when the pinned
// VS Code commit changes, and update the constants at the end of that file to match.
import { build } from 'esbuild';
import { join, resolve } from 'node:path';

const root = resolve(process.argv[2]);
const entry = join(root, 'src/vs/workbench/api/common/extHost.protocol.ts');
const out = await build({
	stdin: {
		contents: `import {MainContext, ExtHostContext} from ${JSON.stringify(entry)};
export const names = [...Object.values(MainContext), ...Object.values(ExtHostContext)].map(p => [p.nid, p.sid]);`,
		resolveDir: root,
	},
	bundle: true, platform: 'node', format: 'esm', packages: 'external', write: false, logLevel: 'error',
	tsconfigRaw: { compilerOptions: { experimentalDecorators: true, useDefineForClassFields: false } },
});
const { names } = await import('data:text/javascript;base64,' + Buffer.from(out.outputFiles[0].contents).toString('base64'));
for (const [id, name] of names.sort((a, b) => a[0] - b[0])) console.log(`        ${id} => "${name}"`);
