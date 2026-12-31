// Presses the keys of each case in VS Code's own editor, and writes what came of it back into the file.
// To add a case, add a line without its last text, and run this.
//
//     node tools/vscode/editor.mjs VSCODE_DIR textview/vscode_tests.blood
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { bundle, macPage } from './bundle.mjs';

const [root, file] = process.argv.slice(2).map(p => resolve(p));
const source = readFileSync(file, 'utf8');
const read = s => s.replace(/\\(u\{([0-9a-f]+)\}|.)/g, (_, c, hex) => hex ? String.fromCodePoint(parseInt(hex, 16)) : { n: '\n', r: '\r', t: '\t' }[c] ?? c).replaceAll('$$', '$');
const cases = source.split('\n').filter(l => l.startsWith('    ("')).map(l => {
	const [name, language, keys, before] = [...l.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map(m => read(m[1]));
	return { name, language, keys, before };
});
const rules = { typescript: 'typescript-basics', python: 'python', css: 'css', html: 'html' };
for (const k in rules) rules[k] = readFileSync(join(root, 'extensions', rules[k], 'language-configuration.json'), 'utf8');

const { script, style } = await bundle(root, 'editor', `
	import './editor/editor.all.js';
	import * as api from './editor/editor.api.js';
	globalThis.monaco = api;
`);
const { browser, page } = await macPage();
await page.goto('http://localhost/');
await page.addStyleTag({ path: style });
await page.addScriptTag({ path: script });
await page.evaluate(prepare, rules);

const NAMES = {
	left: 'ArrowLeft', right: 'ArrowRight', up: 'ArrowUp', down: 'ArrowDown', cmd: 'Meta', ctrl: 'Control', alt: 'Alt', shift: 'Shift',
	enter: 'Enter', tab: 'Tab', escape: 'Escape', backspace: 'Backspace', delete: 'Delete', home: 'Home', end: 'End', space: 'Space',
	'/': 'Slash', '\\': 'Backslash', '[': 'BracketLeft', ']': 'BracketRight',
	// The browser under this is not on a Mac.
	'cmd+c': 'Control+KeyC', 'cmd+x': 'Control+KeyX', 'cmd+v': 'Shift+Insert',
};
const one = k => NAMES[k] ?? (/^f\d+$/.test(k) ? k.toUpperCase() : /^\d$/.test(k) ? 'Digit' + k : 'Key' + k.toUpperCase());
for (const c of cases) {
	await page.evaluate(([l, t]) => start(l, t), [c.language, c.before]);
	for (const word of c.keys.split(' ')) {
		if (word.startsWith('type:')) { await page.keyboard.type(word.slice(5)); continue; }
		if (word.startsWith('click:')) {
			const [, line, column, times, held] = word.split(':');
			const [x, y] = await page.evaluate(([l, c]) => where(l, c), [+line, +column]);
			if (held) await page.keyboard.down(one(held));
			await page.mouse.click(x, y, { clickCount: +times });
			if (held) await page.keyboard.up(one(held));
			continue;
		}
		const chords = word.split(',');
		for (const chord of chords) await page.keyboard.press(chords.length === 1 && NAMES[chord] || chord.split('+').map(one).join('+'));
		// The clipboard answers later, and so does a search.
		if (/^cmd\+[cxv]$/.test(word) || c.keys.includes('cmd+f')) await page.waitForTimeout(80);
	}
	c.after = await page.evaluate(() => marked());
}
await browser.close();

const quoted = s => `"${s.replace(/[\\"]/g, '\\$&').replace(/\$/g, '$$$$').replace(/\n/g, '\\n').replace(/\r/g, '\\r').replace(/\t/g, '\\t').replace(/[\u200d\u0301]/g, c => `\\u{${c.charCodeAt(0).toString(16)}}`)}"`;
const rows = cases.map(c => `    (${[c.name, c.language, c.keys, c.before, c.after].map(quoted).join(', ')})\n`).join('');
writeFileSync(file, source.replace(/; \d+\] = \[\n[^]*\n\]\n/, () => `; ${cases.length}] = [\n${rows}]\n`));

// Runs in the page.
function prepare(rules) {
	const plain = s => {
		let o = '', i = 0;
		while (i < s.length) {
			if (s[i] === '"') { const j = i++; while (s[i] !== '"') i += s[i] === '\\' ? 2 : 1; o += s.slice(j, ++i); }
			else if (s.startsWith('//', i)) { while (i < s.length && s[i] !== '\n') i++; }
			else if (s.startsWith('/*', i)) i = s.indexOf('*/', i) + 2;
			else o += s[i++];
		}
		return JSON.parse(o.replace(/,(\s*[}\]])/g, '$1'));
	};
	const re = x => x === undefined ? undefined : typeof x === 'string' ? new RegExp(x) : new RegExp(x.pattern, x.flags);
	const pair = x => Array.isArray(x) ? { open: x[0], close: x[1] } : x;
	const actions = { none: 0, indent: 1, indentOutdent: 2, outdent: 3 };
	for (const [id, text] of Object.entries(rules)) {
		const j = plain(text);
		const line = j.comments?.lineComment?.comment ?? j.comments?.lineComment, block = j.comments?.blockComment;
		monaco.languages.register({ id });
		monaco.languages.setLanguageConfiguration(id, {
			comments: { lineComment: line, blockComment: block }, brackets: j.brackets, autoCloseBefore: j.autoCloseBefore, wordPattern: re(j.wordPattern),
			autoClosingPairs: (j.autoClosingPairs ?? []).map(pair), surroundingPairs: (j.surroundingPairs ?? []).map(pair),
			indentationRules: j.indentationRules && Object.fromEntries(Object.entries(j.indentationRules).map(([k, v]) => [k, re(v)])),
			onEnterRules: (j.onEnterRules ?? []).map(r => ({
				beforeText: re(r.beforeText), afterText: re(r.afterText), previousLineText: re(r.previousLineText),
				action: { indentAction: actions[r.action.indent], appendText: r.action.appendText, removeText: r.action.removeText },
			})),
		});
		// Only what the rules ask about: whether a place is in a string or a comment.
		const state = k => ({ k, clone: () => state(k), equals: o => o.k === k });
		monaco.languages.setTokensProvider(id, {
			getInitialState: () => state(''),
			tokenize(t, s) {
				let k = s.k, i = 0;
				const tokens = [{ startIndex: 0, scopes: k === '/' ? 'comment' : k ? 'string' : 'x' }];
				const go = scopes => tokens.push({ startIndex: i, scopes });
				while (i < t.length) {
					if (k === '/') { if (t.startsWith(block[1], i)) { i += block[1].length; k = ''; go('x'); } else i++; }
					else if (k) { if (t[i] === '\\') i += 2; else if (t[i++] === k) { k = ''; go('x'); } }
					else if (line && t.startsWith(line, i)) { go('comment'); break; }
					else if (block && t.startsWith(block[0], i)) { go('comment'); i += block[0].length; k = '/'; }
					else if ('"\'`'.includes(t[i]) && id !== 'html') { go('string'); k = t[i++]; }
					else i++;
				}
				return { tokens, endState: state(k === '`' || k === '/' ? k : '') };
			},
		});
	}
	const box = document.body.appendChild(document.createElement('div'));
	box.style.cssText = 'width:1200px;height:700px';
	let ed;
	globalThis.start = async (language, before) => {
		let text = '', from = null, caret = null;
		const found = [];
		for (const ch of before) {
			if (ch === '«') from = text.length;
			else if (ch === '»') { found.push([text.length, caret]); caret = null; }
			else if (ch !== '‸') text += ch;
			else if (from !== null) { found.push([from, text.length]); from = null; }
			else { if (caret !== null) found.push([caret, caret]); caret = text.length; }
		}
		if (caret !== null) found.push([caret, caret]);
		ed?.getModel()?.dispose();
		ed?.dispose();
		ed = monaco.editor.create(box, {
			value: text, language: language.startsWith('text') ? 'plaintext' : language, minimap: { enabled: false },
			detectIndentation: language.endsWith('!detect'), tabSize: 4, insertSpaces: true, autoIndent: 'full',
		});
		ed.setSelections(found.map(at => at.map(o => ed.getModel().getPositionAt(o))).map(([a, c]) => ({
			selectionStartLineNumber: a.lineNumber, selectionStartColumn: a.column, positionLineNumber: c.lineNumber, positionColumn: c.column,
		})));
		// A new editor takes over the last one's way to search.
		ed.getContribution('editor.contrib.findController').getState().change({ searchString: '', replaceString: '', isRegex: false, matchCase: false, wholeWord: false, preserveCase: false, searchScope: null }, false);
		ed.focus();
		await new Promise(r => setTimeout(r, 30));
	};
	globalThis.where = (line, column) => {
		const last = Math.min(line, ed.getModel().getLineCount());
		const at = ed.getScrolledVisiblePosition({ lineNumber: last, column }), r = box.getBoundingClientRect();
		return [r.x + at.left + 1, r.y + at.top + 9 + (line - last) * at.height];
	};
	globalThis.marked = () => {
		const m = ed.getModel(), text = m.getValue(), marks = [];
		for (const s of ed.getSelections()) {
			const a = m.getOffsetAt({ lineNumber: s.selectionStartLineNumber, column: s.selectionStartColumn });
			const c = m.getOffsetAt({ lineNumber: s.positionLineNumber, column: s.positionColumn });
			marks.push([c, '‸', a === c ? 1 : a < c ? 0 : 2]);
			if (a !== c) marks.push([a, a < c ? '«' : '»', a < c ? 2 : 0]);
		}
		marks.sort((x, y) => x[0] - y[0] || x[2] - y[2]);
		let o = '', i = 0;
		for (const [at, mark] of marks) { o += text.slice(i, at) + mark; i = at; }
		return o + text.slice(i);
	};
}
