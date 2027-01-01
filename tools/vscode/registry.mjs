// Writes down VS Code's shortcuts on a Mac, its settings and its commands, as it registers them: `commands` are those of the
// palette, and `ids` all that an extension or a shortcut can call.
//
//     node tools/vscode/registry.mjs VSCODE_DIR OUT_DIR
//
// Commands that VS Code adds only once a window is running, such as `workbench.view.explorer`, are not in it.
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { bundle, macPage } from './bundle.mjs';

const [root, out] = process.argv.slice(2).map(p => resolve(p));
const { script } = await bundle(root, 'registry', `
	import './workbench/workbench.desktop.main.js';
	import { KeybindingsRegistry } from './platform/keybinding/common/keybindingsRegistry.js';
	import { KeyCodeUtils } from './base/common/keyCodes.js';
	import { Registry } from './platform/registry/common/platform.js';
	import { Extensions } from './platform/configuration/common/configurationRegistry.js';
	import { MenuRegistry, MenuId, isIMenuItem } from './platform/actions/common/actions.js';
	import { CommandsRegistry } from './platform/commands/common/commands.js';
	const text = x => typeof x === 'object' ? x.original ?? x.value : x;
	const held = c => [c.ctrlKey && 'ctrl', c.shiftKey && 'shift', c.altKey && 'alt', c.metaKey && 'cmd'].filter(Boolean);
	const key = c => c.keyCode !== undefined ? KeyCodeUtils.toUserSettingsUS(c.keyCode) : '[' + c.scanCode + ']';
	globalThis.registered = () => JSON.stringify({
		shortcuts: KeybindingsRegistry.getDefaultKeybindings().filter(k => k.keybinding).map(k => ({
			keys: k.keybinding.chords.map(c => [...held(c), key(c)].join('+')).join(' '), command: k.command, when: k.when?.serialize(), args: k.commandArgs,
		})),
		settings: Object.entries(Registry.as(Extensions.Configuration).getConfigurationProperties()).filter(([name]) => !name.startsWith('['))
			.map(([name, p]) => ({ name, type: p.type, default: p.default, enum: p.enum })).sort((a, b) => a.name < b.name ? -1 : 1),
		commands: MenuRegistry.getMenuItems(MenuId.CommandPalette).filter(isIMenuItem).map(i => ({
			id: i.command.id, title: text(i.command.title), category: text(i.command.category), when: i.when?.serialize(),
		})).sort((a, b) => a.id < b.id ? -1 : 1),
		ids: [...CommandsRegistry.getCommands().keys()].sort(),
	});
`);
const product = JSON.parse(readFileSync(join(root, 'product.json'), 'utf8'));
product.version = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8')).version;
const { browser, page } = await macPage();
// What the desktop program gives its windows.
await page.addInitScript(product => {
	const nothing = () => {}, later = async () => ({});
	globalThis.vscode = {
		ipcRenderer: { on: nothing, once: nothing, send: nothing, removeListener: nothing, invoke: later },
		ipcMessagePort: { acquire: nothing }, webFrame: { setZoomLevel: nothing }, webUtils: { getPathForFile: () => '' },
		context: { configuration: () => ({ product }), resolveConfiguration: later },
		process: { platform: 'darwin', arch: 'arm64', env: {}, versions: { electron: '1' }, type: 'renderer', execPath: '/x', cwd: () => '/', shellEnv: later, getProcessMemoryInfo: later, on: nothing },
	};
	globalThis._VSCODE_FILE_ROOT = 'http://localhost/';
	globalThis._VSCODE_PRODUCT_JSON = product;
	globalThis._VSCODE_PACKAGE_JSON = { version: product.version };
}, product);
await page.goto('http://localhost/');
await page.addScriptTag({ path: script });
const got = JSON.parse(await page.evaluate(() => globalThis.registered()));
await browser.close();
for (const [name, rows] of Object.entries(got)) writeFileSync(join(out, `${name}.json`), `[\n${rows.map(r => JSON.stringify(r)).join(',\n')}\n]\n`);
