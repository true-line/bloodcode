// A small extension that uses one of each thing BloodCode serves. tests/extensions.py runs it.
const vscode = require('vscode');
const pens = [];

let state;

// VS Code no longer takes what an extension keeps by now, but a file can still be written.
exports.deactivate = async () => {
	await new Promise(done => setTimeout(done, 300));
	require('fs').appendFileSync(require('path').join(state, 'ends'), 'x');
};

exports.activate = async context => {
	booking(context);
	drawing(context);
	state = context.globalStorageUri.fsPath;
	require('fs').mkdirSync(state, { recursive: true });
	const plain = { language: 'plain', scheme: 'file' };
	const animals = new vscode.SemanticTokensLegend(['animal', 'parameter'], ['readonly']);
	let word = vscode.workspace.getConfiguration('check').get('word');
	const spans = doc => [...doc.getText().matchAll(new RegExp(word, 'g'))]
		.map(m => new vscode.Range(doc.positionAt(m.index), doc.positionAt(m.index + word.length)));

	const found = vscode.languages.createDiagnosticCollection('check');
	const look = doc => found.set(doc.uri, spans(doc).map(r => new vscode.Diagnostic(r, `"${word}" is misspelt`, vscode.DiagnosticSeverity.Warning)));
	vscode.workspace.textDocuments.forEach(look);
	vscode.workspace.onDidChangeConfiguration(e => {
		if (!e.affectsConfiguration('check.word')) { return; }
		word = vscode.workspace.getConfiguration('check').get('word');
		vscode.workspace.textDocuments.forEach(look);
	});
	vscode.workspace.onDidChangeTextDocument(e => look(e.document));

	const kinds = { Berries: ['Grape'], Citrus: ['Lemon', 'Sour'] };
	const changed = new vscode.EventEmitter();
	const tree = vscode.window.createTreeView('check.fruits', {
		treeDataProvider: {
			onDidChangeTreeData: changed.event,
			getChildren: name => {
				if (name === 'Sour') { throw new Error('Too sour'); }
				return name ? kinds[name] : Object.keys(kinds);
			},
			getParent: name => Object.keys(kinds).find(k => kinds[k].includes(name)),
			getTreeItem: name => {
				const more = kinds[name] || name === 'Sour';
				const item = new vscode.TreeItem(name, name === 'Berries' ? 2 : more ? 1 : 0);
				if (!more) { Object.assign(item, { contextValue: 'fruit', description: 'ripe', command: { command: 'check.fruit', title: '', arguments: [`${name} by row`] } }); }
				return item;
			},
		},
	});
	tree.onDidChangeVisibility(e => console.log(`fruits ${e.visible ? 'shown' : 'hidden'}`));
	tree.onDidChangeSelection(e => console.log(`chose ${e.selection.join()}`));

	const signs = new vscode.EventEmitter();
	let signed = 1;
	context.subscriptions.push(found, tree,
		vscode.languages.registerHoverProvider(plain, {
			provideHover: (doc, at) => new vscode.Hover(`**${doc.getText(doc.getWordRangeAtPosition(at))}** at ${at.line}:${at.character}`),
		}),
		vscode.languages.registerDefinitionProvider(plain, {
			provideDefinition: doc => new vscode.Location(doc.uri, new vscode.Position(2, 3)),
		}),
		vscode.languages.registerLinkedEditingRangeProvider(plain, {
			provideLinkedEditingRanges: (doc, at) => spans(doc).some(r => r.contains(at)) ? new vscode.LinkedEditingRanges(spans(doc)) : undefined,
		}),
		vscode.languages.registerReferenceProvider(plain, {
			provideReferences: doc => spans(doc).map(r => new vscode.Location(doc.uri, r)),
		}),
		// Goes on with `ghost`, in two ways. What was taken is told to its command.
		vscode.languages.registerInlineCompletionItemProvider(plain, {
			provideInlineCompletionItems: (doc, at) => {
				const from = at.translate(0, -Math.min(at.character, 5));
				const begun = doc.getText(new vscode.Range(from, at));
				if (begun === 'shade') { return [new vscode.InlineCompletionItem(new vscode.SnippetString('shade(${1:one}, ${2:two})$0;'), new vscode.Range(from, at))]; }
				if (begun !== 'ghost') { return []; }
				return ['ghost town', 'ghost story'].map(text => new vscode.InlineCompletionItem(text, new vscode.Range(from, at), { command: 'check.took', title: '', arguments: [text] }));
			},
		}),
		// What the file begins with says what happens before it is saved.
		vscode.workspace.onWillSaveTextDocument(e => {
			const word = e.document.getText().split(' ')[0];
			if (word === 'ends') { e.waitUntil(Promise.resolve([vscode.TextEdit.setEndOfLine(vscode.EndOfLine.CRLF), vscode.TextEdit.insert(new vscode.Position(0, 0), 'told ')])); }
			if (word === 'trim') {
				vscode.commands.executeCommand('editor.action.trimTrailingWhitespace', { reason: null });
				vscode.commands.executeCommand('editor.action.insertFinalNewLine');
			}
			if (word === 'hang') { e.waitUntil(new Promise(() => {})); }
			if (word === 'again') { e.waitUntil(e.document.save().then(done => [vscode.TextEdit.insert(new vscode.Position(0, 0), `${done} `)])); }
		}),
		vscode.commands.registerCommand('check.writes', async () => {
			const one = vscode.window.createOutputChannel('Check Output');
			const log = vscode.window.createOutputChannel('Check Log', { log: true });
			one.appendLine('gone é');
			one.clear();
			one.appendLine('first é');
			log.warn('careful');
			one.show(true);
			await new Promise(r => setTimeout(r, 400));
			one.appendLine('second');
			await vscode.commands.executeCommand('check.not.there').then(undefined, () => 0);
			vscode.window.showInformationMessage('Wrote');
		}),
		// The second line comes before the window has said that it shows the channel.
		vscode.commands.registerCommand('check.writesAtOnce', () => {
			const one = vscode.window.createOutputChannel('Check Output');
			one.appendLine('first');
			one.show(true);
			one.appendLine('second');
		}),
		vscode.commands.registerCommand('check.saves', async () => {
			const editor = vscode.window.activeTextEditor;
			await editor.edit(e => { e.insert(new vscode.Position(0, 0), 'ends '); e.setEndOfLine(vscode.EndOfLine.LF); });
			const done = await editor.document.save();
			vscode.window.showInformationMessage(`Kept ${done} ${editor.document.isDirty} ${editor.document.eol} ${JSON.stringify(editor.document.getText())}`);
		}),
		vscode.commands.registerCommand('check.calls', async () => {
			const said = [];
			const run = async (id, ...args) => { try { await vscode.commands.executeCommand(id, ...args); said.push('ran'); } catch (e) { said.push(/not found/.test(e.message) ? 'none' : 'refused'); } };
			const here = vscode.window.activeTextEditor.document.uri;
			await run('editor.action.selectAll');
			said.push(vscode.window.activeTextEditor.selection.end.line);
			await run('revealInExplorer', here);
			await run('workbench.action.findInFiles', { query: 'says' });
			await run('bloodcode.agent.neverAsk');
			await run('workbench.extensions.installExtension', 'no name');
			await run('no.such');
			const all = await vscode.commands.getCommands(true);
			said.push(['editor.action.selectAll', 'check.calls', 'bloodcode.agent.neverAsk'].map(x => all.includes(x)).join());
			vscode.window.showInformationMessage(`Calls ${said.join(' ')}`);
		}),
		vscode.commands.registerCommand('check.places', async () => {
			const here = vscode.window.activeTextEditor.document.uri, at = line => new vscode.Location(here, new vscode.Range(line, 0, line, 1));
			const run = (...all) => vscode.commands.executeCommand(...all);
			await run('editor.action.goToLocations', here, new vscode.Position(0, 0), [at(1)], 'peek', 'none');
			const went = vscode.window.activeTextEditor.selection.active.line;
			await run('runCommands', { commands: ['cursorBottom', { command: 'editor.action.insertSnippet', args: { snippet: '<${1:in}>' } }] });
			await new Promise(done => setTimeout(done, 300));
			const last = vscode.window.activeTextEditor.document.getText().split('\n').pop();
			await run('editor.action.goToLocations', here, new vscode.Position(0, 0), [], 'peek', 'Nothing of that kind');
			await run('editor.action.showReferences', here, new vscode.Position(1, 0), [at(0), at(1)]);
			vscode.window.showInformationMessage(`Places ${went} ${last}`);
		}),
		vscode.commands.registerCommand('check.options', () => {
			const editor = vscode.window.activeTextEditor;
			const heard = vscode.window.onDidChangeTextEditorOptions(e => {
				heard.dispose();
				vscode.window.showInformationMessage(`Options ${e.options.tabSize} ${e.options.indentSize} ${e.options.insertSpaces}`);
			});
			editor.options = { tabSize: 8, indentSize: 7, insertSpaces: true };
		}),
		vscode.commands.registerCommand('check.took', text => vscode.window.showInformationMessage(`Took ${text}`)),
		vscode.languages.registerCompletionItemProvider(plain, {
			provideCompletionItems: doc => /slow\.$/m.test(doc.getText()) ? [new vscode.CompletionItem('later')] : [
				new vscode.CompletionItem('the', vscode.CompletionItemKind.Text),
				Object.assign(new vscode.CompletionItem('then', vscode.CompletionItemKind.Snippet), { insertText: new vscode.SnippetString('then $1') }),
			],
			// It answers after the person typed on, with what belongs at the top of the file.
			resolveCompletionItem: async item => {
				if (item.label !== 'later') { return item; }
				await new Promise(done => setTimeout(done, 500));
				return Object.assign(item, { additionalTextEdits: [vscode.TextEdit.insert(new vscode.Position(0, 0), 'use later\n')], command: { command: 'check.later', title: '' } });
			},
		}, '.'),
		vscode.languages.registerDocumentFormattingEditProvider(plain, {
			provideDocumentFormattingEdits: doc => doc.getText().startsWith('fall') ? process.kill(process.pid, 'SIGKILL') : spans(doc).map(r => vscode.TextEdit.replace(r, 'the')),
		}),
		vscode.languages.registerDocumentRangeFormattingEditProvider(plain, {
			provideDocumentRangeFormattingEdits: (doc, part) => spans(doc).filter(r => part.contains(r)).map(r => vscode.TextEdit.replace(r, 'the')),
		}),
		vscode.languages.registerOnTypeFormattingEditProvider(plain, {
			provideOnTypeFormattingEdits: (doc, at, letter, how) => [vscode.TextEdit.insert(new vscode.Position(at.line, 0), `${letter === ';' ? 'semi' : 'line'}${how.tabSize} `)],
		}, ';', '\n'),
		vscode.languages.registerRenameProvider(plain, {
			prepareRename: (doc, at) => { if (!spans(doc).some(r => r.contains(at))) { throw new Error('Only misspelt words'); } return doc.getWordRangeAtPosition(at); },
			provideRenameEdits: (doc, _, name) => { const e = new vscode.WorkspaceEdit(); spans(doc).forEach(r => e.replace(doc.uri, r, name)); return e; },
		}),
		vscode.languages.registerCodeActionsProvider(plain, {
			provideCodeActions: (_doc, _range, about) => about.diagnostics.map(d => Object.assign(new vscode.CodeAction('Spell it right', vscode.CodeActionKind.QuickFix), { of: d.range, isPreferred: true })),
			resolveCodeAction: action => {
				action.edit = new vscode.WorkspaceEdit();
				action.edit.replace(vscode.window.activeTextEditor.document.uri, action.of, 'the');
				return action;
			},
		}, { providedCodeActionKinds: [vscode.CodeActionKind.QuickFix] }),
		vscode.languages.registerCodeActionsProvider(plain, {
			provideCodeActions: (doc, _range, about) => {
				const all = new vscode.Range(0, 0, doc.lineCount, 0);
				const to = (title, kind, text) => { const a = new vscode.CodeAction(title, vscode.CodeActionKind.Empty.append(kind)); a.edit = new vscode.WorkspaceEdit(); a.edit.replace(doc.uri, all, text); return a; };
				return [
					Object.assign(new vscode.CodeAction('Sort the lines', vscode.CodeActionKind.SourceOrganizeImports), { doc }),
					to('Fix the spelling', 'source.fixAll.check', doc.getText().replace(/teh/g, 'the')),
					to('Shout', 'refactor.rewrite', doc.getText().toUpperCase()),
					to('Whisper', 'refactor.rewrite', doc.getText().toLowerCase()),
				].filter(a => about.only?.contains(a.kind));
			},
			resolveCodeAction: action => {
				const lines = action.doc.getText().split('\n').filter(l => l).sort();
				action.edit = new vscode.WorkspaceEdit();
				action.edit.replace(action.doc.uri, new vscode.Range(0, 0, action.doc.lineCount, 0), lines.join('\n') + '\n');
				return action;
			},
		}, { providedCodeActionKinds: ['source.organizeImports', 'source.fixAll.check', 'refactor.rewrite'].map(k => vscode.CodeActionKind.Empty.append(k)) }),
		vscode.languages.registerSignatureHelpProvider(plain, {
			provideSignatureHelp: () => {
				const one = Object.assign(new vscode.SignatureInformation('sit(on, mat)', 'Sits.'), { parameters: [new vscode.ParameterInformation('on'), new vscode.ParameterInformation([8, 11])] });
				return Object.assign(new vscode.SignatureHelp(), { signatures: [one], activeSignature: 0, activeParameter: 1 });
			},
		}, '('),
		signs,
		// Only in files of this name, since other cases look at where the lines are.
		vscode.languages.registerCodeLensProvider({ language: 'plain', pattern: '**/signs*' }, {
			onDidChangeCodeLenses: signs.event,
			provideCodeLenses: d => [new vscode.CodeLens(d.lineAt(0).range), new vscode.CodeLens(d.lineAt(0).range, { command: 'check.sign', title: '$(check) Say so', arguments: [{ toString: () => d.lineAt(0).text }] }), new vscode.CodeLens(d.lineAt(1).range, { command: '', title: `round ${signed}` })],
			resolveCodeLens: l => { l.command = { command: 'editor.action.showReferences', title: '2 uses', arguments: [vscode.window.activeTextEditor.document.uri, l.range.start, [0, 1].map(i => new vscode.Location(vscode.window.activeTextEditor.document.uri, new vscode.Position(i, 2)))] }; return l; },
		}),
		vscode.languages.registerDocumentSemanticTokensProvider({ language: 'plain', pattern: '**/meant*' }, {
			provideDocumentSemanticTokens: d => {
				const found = new vscode.SemanticTokensBuilder(animals);
				for (let i = 0; i < d.lineCount; i++) for (const m of d.lineAt(i).text.matchAll(/cat|dog/g)) found.push(new vscode.Range(i, m.index, i, m.index + 3), m[0] === 'cat' ? 'animal' : 'parameter', m.index ? [] : ['readonly']);
				return found.build();
			},
		}, animals),
		vscode.languages.registerInlayHintsProvider({ language: 'plain', pattern: '**/signs*' }, {
			provideInlayHints: (d, range) => {
				const name = new vscode.InlayHint(new vscode.Position(0, 3), 'word:', vscode.InlayHintKind.Parameter);
				name.paddingRight = true;
				const part = new vscode.InlayHintLabelPart('cat');
				part.tooltip = 'An animal';
				const kind = new vscode.InlayHint(new vscode.Position(0, 7), [new vscode.InlayHintLabelPart(': '), part]);
				return range.start.line ? [] : [kind, name];
			},
		}),
		vscode.commands.registerCommand('check.sign', x => { signed++; signs.fire(); vscode.window.showInformationMessage(`Signed ${x}`); }),
		vscode.languages.registerWorkspaceSymbolProvider({
			provideWorkspaceSymbols: query => ['cat', 'cattle', 'dog'].filter(n => n.includes(query)).map((n, i) => {
				const at = vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, 'a.plain');
				return new vscode.SymbolInformation(n, vscode.SymbolKind.Class, 'Farm', new vscode.Location(at, new vscode.Position(0, i ? 0 : 4)));
			}),
			resolveWorkspaceSymbol: s => s,
		}),
		vscode.languages.registerDocumentSymbolProvider(plain, {
			provideDocumentSymbols: doc => doc.getText().split('\n').filter(l => l).map((l, i) => new vscode.DocumentSymbol(l, '', vscode.SymbolKind.String, doc.lineAt(i).range, doc.lineAt(i).range)),
		}),
		...['check.files', 'check.files.bad'].map(id => vscode.commands.registerCommand(id, async () => {
			const at = name => vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, name);
			const e = new vscode.WorkspaceEdit();
			e.createFile(at('new/made.txt'), { contents: Buffer.from('made') });
			e.createFile(at('shut.txt'), { ignoreIfExists: true });
			e.createFile(at('b2.txt'));
			e.insert(at('b2.txt'), new vscode.Position(0, 0), 'two\n');
			e.renameFile(at('b.other'), at('sub/c.other'));
			e.insert(at('sub/c.other'), new vscode.Position(0, 0), 'moved ');
			if (id === 'check.files.bad') { e.renameFile(at('none.txt'), at('x.txt')); } else { e.deleteFile(at('other.plain'), { skipTrashBin: true }); }
			vscode.window.showInformationMessage(`Files ${await vscode.workspace.applyEdit(e)}`);
		})),
		vscode.commands.registerCommand('check.folder', async () => {
			await context.secrets.store('one', 'hush');
			const names = async (...what) => (await vscode.workspace.findFiles(...what)).map(f => vscode.workspace.asRelativePath(f)).sort().join();
			console.log(`found ${await names('**/*.{txt,plain}')} | ${await names('**/*', null)} | ${(await names('**/*.txt', '**/deep/**'))} | ${await names('sub/*')}`);
			console.log(`secret ${await context.secrets.get('one')} ${(await context.secrets.keys()).join()}`);
			await context.workspaceState.update('times', context.workspaceState.get('times', 0) + 1);
			console.log(`times ${context.workspaceState.get('times')}`);
			// Said last, for a window that closes on the line above.
			context.globalState.update('much', 'm'.repeat(600000));
		}),
		vscode.commands.registerCommand('check.forget', async () => {
			await context.secrets.delete('one');
			console.log(`left ${(await context.secrets.keys()).length}`);
		}),
		vscode.commands.registerCommand('check.watch', () => {
			const at = (name, what) => {
				const w = vscode.workspace.createFileSystemWatcher(what);
				const say = kind => f => console.log(`${name} ${kind} ${f.path.split('/').pop()}`);
				context.subscriptions.push(w, w.onDidCreate(say('made')), w.onDidChange(say('changed')), w.onDidDelete(say('gone')));
			};
			at('inside', '**/*.txt');
			at('outside', new vscode.RelativePattern(vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, '../beside'), '*.txt'));
			console.log('watching');
		}),
		vscode.commands.registerCommand('check.count', async more => {
			const count = context.globalState.get('count', 0) + more;
			await context.globalState.update('count', count);
			const choice = await vscode.window.showInformationMessage(`Counted ${count}`, 'Again', 'Stop');
			console.log(`chose ${choice}`);
		}),
		vscode.commands.registerCommand('check.ask', async () => {
			const one = await vscode.window.showQuickPick(['red', 'green', 'blue'], { title: 'One colour' });
			const more = await vscode.window.showQuickPick(['red', 'green', 'blue'], { title: 'More colours', canPickMany: true });
			const name = await vscode.window.showInputBox({ prompt: 'A long name', validateInput: text => text.length < 4 ? 'Too short' : null });
			vscode.window.showWarningMessage(`Got ${one}, ${more}, ${name}`);
		}),
		vscode.commands.registerCommand('check.keep', async () => {
			vscode.window.showInformationMessage(`Kept ${await vscode.window.showQuickPick(['one'], { title: 'It stays', ignoreFocusOut: true })}`);
		}),
		// A terminal that stays, on screen, without or with the person's own.
		...['check.held', 'check.alone'].map(name => vscode.commands.registerCommand(name, () => {
			vscode.window.createTerminal({ name: 'held', env: { HELD: 'yes' }, cwd: context.extensionPath }).show();
			if (name === 'check.alone') { vscode.window.terminals.filter(t => t.name !== 'held').forEach(t => t.dispose()); }
			vscode.window.showInformationMessage('Held');
		})),
		// A terminal that this extension draws: each line comes back in capitals, and "end 4" ends it with that code.
		vscode.commands.registerCommand('check.drawn', () => drawn('drawn').show()),
		// One beside another, which goes again.
		vscode.commands.registerCommand('check.drawnTwo', async () => {
			const first = drawn('first'), second = drawn('second', { parentTerminal: first });
			first.show();
			second.sendText('from outside');
			context.subscriptions.push(vscode.window.onDidCloseTerminal(t => vscode.window.showInformationMessage(`Closed ${t.name} ${t.exitStatus.code} ${t.exitStatus.reason} ${t.state.isInteractedWith}; ${closed.join()}`)));
		}),
		vscode.window.registerTerminalProfileProvider('check.profile', { provideTerminalProfile: () => new vscode.TerminalProfile({ name: 'by profile', pty: new Drawn('by profile') }) }),
		// A task that runs in here.
		vscode.tasks.registerTaskProvider('drawn', {
			provideTasks: () => ['fine', 'broken', 'plain end'].map(how => new vscode.Task({ type: 'drawn', how }, vscode.TaskScope.Workspace, how, 'drawn', new vscode.CustomExecution(async definition => new Drawn(definition.how, definition.how)))),
			resolveTask: () => undefined,
		}),
		vscode.commands.registerCommand('check.drawnTask', async () => {
			const said = [];
			const over = new Promise(done => context.subscriptions.push(vscode.tasks.onDidEndTaskProcess(e => done(e.exitCode))));
			await vscode.tasks.executeTask(new vscode.Task({ type: 'drawn', how: 'broken' }, vscode.TaskScope.Workspace, 'mine', 'drawn', new vscode.CustomExecution(async definition => new Drawn('mine', definition.how))));
			vscode.window.showInformationMessage(`My task: ${await over}`);
		}),
		// Too many, which ends.
		vscode.commands.registerCommand('check.many', async () => {
			const all = [];
			for (let i = 0; i < 40; i++) { all.push(vscode.window.createTerminal({ name: `shell ${i} of many`, shellPath: '/bin/cat' })); }
			await new Promise(done => setTimeout(done, 1500));
			vscode.window.showInformationMessage(`Many: ${vscode.window.terminals.length}`);
		}),
		vscode.commands.registerCommand('check.fail', () => { throw new Error('This one fails'); }),
		vscode.commands.registerCommand('check.shell', async () => {
			const seen = [];
			const soon = (what, promise) => Promise.race([promise, new Promise((_, no) => setTimeout(() => no(new Error(`${what} never came`)), 20000))]);
			const ends = new Promise(done => context.subscriptions.push(vscode.window.onDidCloseTerminal(t => { if (t.name === 'plain') { done(t.exitStatus); } })));
			context.subscriptions.push(vscode.window.onDidStartTerminalShellExecution(async e => {
				let text = '';
				for await (const part of e.execution.read()) { text += part; }
				seen.push(`${e.execution.commandLine.value} said ${text.replace(/\x1b\[[^a-z]*[a-z]/gi, '').replace(/[^é\w]/g, '')}`);
			}));
			context.environmentVariableCollection.replace('CHECK_ALL', 'é1');
			const one = vscode.window.createTerminal({ name: 'mine', env: { CHECK_ONE: 'two', HOME_GONE: null }, cwd: context.extensionPath });
			const over = new Promise(done => context.subscriptions.push(vscode.window.onDidEndTerminalShellExecution(e => { if (e.terminal === one) { done(e.exitCode); } })));
			one.show();
			one.sendText('print $CHECK_ALL $CHECK_ONE; (exit 3)');
			const code = await soon('the end of the command', over);
			const pid = await soon('the process', one.processId);
			process.kill(pid, 0);
			await new Promise(done => setTimeout(done, 200));
			const other = vscode.window.createTerminal('plain', '/bin/sh', ['-c', 'exit 4']);
			const { code: end } = await soon('the end of the terminal', ends);
			vscode.window.showInformationMessage(`${seen.join()} | ${code} ${end} | ${vscode.window.activeTerminal.name} ${one.shellIntegration.cwd.path === context.extensionPath} ${one.dimensions.columns > 9} ${await other.processId} | ${vscode.env.shell.split('/').pop()} ${vscode.window.terminals.length}`);
			one.dispose();
		}),
		vscode.commands.registerCommand('check.later', () => { vscode.window.showInformationMessage('Came later'); }),
		vscode.commands.registerCommand('check.twice', async () => {
			const edit = new vscode.WorkspaceEdit();
			const doc = vscode.window.activeTextEditor.document;
			spans(doc).forEach(r => edit.replace(doc.uri, r, 'the'));
			edit.insert(vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, 'shut.txt'), new vscode.Position(0, 0), '1');
			edit.insert(doc.uri, new vscode.Position(0, 0), '1');
			vscode.window.showInformationMessage(`Twice ${await vscode.workspace.applyEdit(edit)}`);
		}),
		vscode.commands.registerCommand('check.hush', () => {
			const box = vscode.window.createInputBox();
			box.password = true;
			box.onDidChangeValue(text => { box.validationMessage = text.length < 4 ? 'Too short' : undefined; });
			box.onDidAccept(() => { vscode.window.showInformationMessage(`Heard ${box.value.length}`); box.hide(); });
			box.onDidHide(async () => vscode.window.showInformationMessage(`Hidden, then ${await vscode.window.showInputBox({ prompt: 'Once more', password: true })}`));
			box.show();
		}),
		vscode.commands.registerCommand('check.edit', async () => {
			const root = vscode.workspace.workspaceFolders[0].uri;
			const edit = new vscode.WorkspaceEdit();
			for (const f of ['a.plain', 'shut.txt']) { edit.insert(vscode.Uri.joinPath(root, f), new vscode.Position(0, 0), 'é🎈'); }
			const made = await vscode.workspace.applyEdit(edit);
			const doc = await vscode.workspace.openTextDocument(vscode.Uri.joinPath(root, 'shut.txt'));
			const shown = await vscode.window.showTextDocument(doc, { selection: new vscode.Range(0, 3, 0, 5) });
			vscode.window.showInformationMessage(`Made ${made}, ${doc.getText(shown.selection)} in ${vscode.window.activeTextEditor.document.fileName.split('/').pop()}`);
		}),
		// It signs people in as well as asking for the account, so that both sides are tested.
		vscode.authentication.registerAuthenticationProvider('check', 'Check Accounts', {
			onDidChangeSessions: new vscode.EventEmitter().event,
			getSessions: async () => JSON.parse(await context.secrets.get('sessions') ?? '[]'),
			createSession: async scopes => {
				const session = { id: '1', accessToken: 'token', account: { id: '7', label: 'someone' }, scopes };
				await context.secrets.store('sessions', JSON.stringify([session]));
				return session;
			},
			removeSession: () => context.secrets.delete('sessions'),
		}),
		vscode.commands.registerCommand('check.account', async () => {
			const get = async options => {
				try { return (await vscode.authentication.getSession('check', ['read'], options))?.account.label; } catch (e) { return e.message; }
			};
			console.log(`first ${await get({ createIfNone: true })}`);
			console.log(`second ${await get({ createIfNone: true })}`);
			console.log(`third ${await get({ silent: true })}`);
		}),
		vscode.lm.registerMcpServerDefinitionProvider('check.servers', {
			provideMcpServerDefinitions: () => [
				new vscode.McpStdioServerDefinition('local', 'node', ['a b.js'], { KEY: 'hush', PORT: 7, GONE: null }),
				new vscode.McpHttpServerDefinition('far', vscode.Uri.parse('https://a.test/m%20p?x=1')),
				new vscode.McpStdioServerDefinition('withdrawn', 'node'),
			],
			resolveMcpServerDefinition: server => {
				if (server.label === 'withdrawn') { return undefined; }
				if (server.label === 'far') { server.headers = { Authorization: 'hush' }; }
				return server;
			},
		}),
		vscode.lm.registerTool('check_words', {
			prepareInvocation: ({ input }) => {
				if (input.text === 'bad') { throw new Error('no such text'); }
				return { confirmationMessages: { title: 'Count?', message: new vscode.MarkdownString(`All of **${input.text}**`) } };
			},
			invoke: async ({ input }, token) => {
				console.log(`counting ${input.text}`);
				if (input.text === 'slow') { await new Promise(done => token.onCancellationRequested(done)); console.log('stopped counting'); }
				return new vscode.LanguageModelToolResult([
					new vscode.LanguageModelTextPart(`${input.text.split(' ').length} words`), vscode.LanguageModelDataPart.image(new Uint8Array([1, 2]), 'image/png'),
				]);
			},
		}),
		vscode.commands.registerCommand('check.tool', async () => {
			const tool = vscode.lm.tools.find(t => t.name === 'check_words');
			console.log(`offered ${tool?.description} ${JSON.stringify(tool?.inputSchema.required)}`);
			const use = async (text, token) => {
				try { return (await vscode.lm.invokeTool('check_words', { input: { text } }, token)).content[0].value; } catch (e) { return e.message; }
			};
			console.log(`first ${await use('a b')}`);
			console.log(`second ${await use('a b c')}`);
			const soon = after => { const stop = new vscode.CancellationTokenSource(); setTimeout(() => stop.cancel(), after); return stop.token; };
			console.log(`third ${await use('never', soon(500))}`);
			console.log(`fourth ${await use('slow', soon(3000))}`);
		}),
		vscode.commands.registerCommand('check.model', async () => {
			const said = [];
			const all = await vscode.lm.selectChatModels({ vendor: 'echo' });
			const [model] = await vscode.lm.selectChatModels({ vendor: 'echo', id: 'large' });
			said.push(`${all.length} models`, `${(await vscode.lm.selectChatModels({ vendor: 'none' })).length} of none`, `${await model.countTokens('four')} tokens`);
			const ask = async (text, stop) => {
				try {
					let out = '';
					const answer = await model.sendRequest([vscode.LanguageModelChatMessage.User(text)], { justification: 'To check it.' }, stop?.token);
					for await (const part of answer.stream) {
						out += part.value ?? `[${part.name} ${JSON.stringify(part.input)}]`;
						stop?.cancel();
					}
					return out;
				} catch (e) { return `${e.code}: ${e.message}`; }
			};
			said.push(await ask('hello'));
			// After a no there would be a card for each of these.
			if (said.at(-1).startsWith('large')) { said.push(await ask('fail'), await ask('slow', new vscode.CancellationTokenSource())); }
			vscode.window.showInformationMessage(`Models: ${said.join(', ')}`);
		}),
		vscode.chat.createChatParticipant('check.guide', async (request, { history }, stream, token) => {
			if (request.prompt === 'slow') {
				stream.markdown('Slowly');
				vscode.window.showInformationMessage('Started');
				await new Promise(done => token.onCancellationRequested(done));
				vscode.window.showInformationMessage('Gave up');
				return;
			}
			if (request.prompt === 'bad') { throw new Error('lost the way'); }
			stream.progress('Thinking about it');
			let text = '';
			for await (const part of (await request.model.sendRequest([vscode.LanguageModelChatMessage.User(request.prompt)], {}, token)).text) { text += part; }
			const given = request.references.map(r => vscode.workspace.asRelativePath(r.value)).join();
			stream.markdown(`**${request.command === 'loud' ? text.toUpperCase() : text}** `);
			stream.markdown(`after ${history.length} turns, ${history.at(-1)?.result.metadata?.kept ?? 'nothing'} kept, given ${given || 'nothing'}`);
			return { metadata: { kept: request.prompt } };
		}),
		vscode.commands.registerCommand('check.tree', async () => {
			await vscode.commands.executeCommand('setContext', 'check.ripe', true);
			tree.message = 'Two kinds';
			tree.badge = { value: 3, tooltip: 'Three fruits' };
			kinds.Berries.push('Currant');
			changed.fire('Berries');
			await tree.reveal('Lemon', { select: true });
			console.log(`revealed ${tree.selection.join()}`);
		}),
		vscode.commands.registerCommand('check.fruit', name => { console.log(`picked ${name}`); vscode.window.showInformationMessage(`Picked ${name}`); }),
		vscode.commands.registerCommand('check.settings', async () => {
			const all = vscode.workspace.getConfiguration();
			await all.update('check.word', 'cat', vscode.ConfigurationTarget.Workspace);
			await all.update('workbench.colorTheme', 'Check Dark');
			const now = vscode.workspace.getConfiguration('check').get('word');
			vscode.window.showInformationMessage(`The word is ${now}, ${await all.update('check.word', 1, true).then(() => 'also elsewhere', e => e.message)}`);
		}),
		vscode.commands.registerCommand('check.page', () => {
			const page = vscode.window.createWebviewPanel('check.page', 'Page', { viewColumn: vscode.ViewColumn.Beside, preserveFocus: true }, { enableScripts: true, enableCommandUris: true });
			// The test in a real window reads what the page said from here.
			const note = text => { if (process.env.CHECK_SAID) { require('fs').appendFileSync(process.env.CHECK_SAID, `${text}\n`); } };
			page.webview.onDidReceiveMessage(message => {
				if (message.said) { note(message.said); return; }
				page.title = `Page ${message.n}`;
				page.webview.postMessage({ twice: message.n * 2 });
			});
			page.onDidChangeViewState(() => console.log(`page visible ${page.visible}, active ${page.active}`));
			page.onDidDispose(() => { note('closed'); vscode.window.showInformationMessage('The page is closed'); });
			const pressed = by => `command:check.pressed?${encodeURIComponent(JSON.stringify([by]))}`;
			context.subscriptions.push(vscode.commands.registerCommand('check.pressed', by => note(`pressed by ${by}`)));
			page.webview.html = `<body style="color: var(--vscode-foreground)"><h1>A page</h1><input autofocus style="width: 90%; height: 60vh">
				<a id="own" href="${pressed('person')}" style="position: fixed; inset: 70vh 0 0 0">A link</a>
				<iframe style="display: none" srcdoc="${['_top', '_blank'].map(to => `<a target=${to} href=${pressed(`frame ${to}`)}>x</a>`).join('')}<script>for (const a of document.links) { a.click(); }<\/script>"></iframe><script>
				const api = acquireVsCodeApi(), field = document.querySelector('input');
				addEventListener('message', ({ data }) => { if (data.twice) { api.postMessage({ said: \`twice \${data.twice}, \${innerWidth} wide\` }); } });
				field.oninput = () => api.postMessage({ said: \`typed \${field.value}\` });
				// Only a person's click counts.
				const own = document.getElementById('own'), was = own.href;
				own.href = '${pressed('script')}';
				own.click();
				own.href = was;
				api.postMessage({ n: 21 });
			</script></body>`;
		}),
		vscode.window.registerWebviewViewProvider('check.side', { resolveWebviewView: (view, { state }) => {
			view.webview.options = { enableScripts: true };
			view.title = `Beside ${state?.n ?? 'nothing'}`;
			view.webview.onDidReceiveMessage(message => view.webview.postMessage({ twice: message.n * 2 }));
			view.onDidDispose(() => console.log('side closed'));
			view.webview.html = '<p>A view</p>';
		} }),
		...['talk', 'up', 'down'].map(name => vscode.window.registerWebviewViewProvider(`check.${name}`, { resolveWebviewView: view => {
			view.webview.options = { enableScripts: true };
			view.onDidChangeVisibility(() => vscode.window.showInformationMessage(`${name} ${view.visible ? 'seen' : 'unseen'}`));
			view.webview.onDidReceiveMessage(() => vscode.window.showInformationMessage(`${name} heard`));
			view.webview.html = `<p>${name}</p>`;
		} }, { webviewOptions: { retainContextWhenHidden: name === 'talk' } })),
		vscode.commands.registerCommand('check.beside', () => vscode.commands.executeCommand('setContext', 'check.beside', true)),
		vscode.commands.registerCommand('check.faults', async () => {
			setTimeout(() => { throw new Error('nobody caught this'); }, 0);
			vscode.window.registerFileDecorationProvider({ provideFileDecoration: () => undefined });
		}),
		vscode.commands.registerCommand('check.draws', async () => {
			const editor = vscode.window.activeTextEditor, at = (line, from, to) => new vscode.Range(line, from, line, to);
			if (!pens.length) { pens.push(vscode.window.createTextEditorDecorationType({ backgroundColor: '#30500080', color: 'rgb(250, 200, 0)', textDecoration: 'underline' }), vscode.window.createTextEditorDecorationType({ isWholeLine: true, backgroundColor: new vscode.ThemeColor('editor.wordHighlightBackground'), after: { margin: '0 0 0 3em', color: new vscode.ThemeColor('check.also') } })); }
			editor.setDecorations(pens[0], [at(0, 0, 3)]);
			editor.setDecorations(pens[1], [{ range: at(0, 7, 7), hoverMessage: new vscode.MarkdownString('**Ann** wrote this'), renderOptions: { after: { contentText: 'Ann, yesterday' } } }]);
		}),
		vscode.window.registerTerminalQuickFixProvider('check.mend', { provideTerminalQuickFixes: (m) => [
			{ terminalCommand: `echo ${m.commandLineMatch[1]} ${m.outputMatch.regexMatch[1]} ${m.outputMatch.outputLines.length} mended` },
			{ terminalCommand: 'echo typed only', shouldExecute: false },
			{ uri: vscode.Uri.parse('https://example.com/frob') },
			{ command: 'check.undone', title: 'Say it', arguments: ['fixed by command'] },
			{ terminalCommand: 'echo \u001b[2Jhidden' }] }),
		vscode.commands.registerCommand('check.undone', (what) => vscode.window.showInformationMessage(`undone: ${what}`)),
		vscode.commands.registerCommand('check.links', () => context.subscriptions.push(vscode.window.registerTerminalLinkProvider({
			provideTerminalLinks: ({ line }) => [...line.matchAll(/T-\d+/g)].map(m => ({ startIndex: m.index, length: m[0].length, tooltip: `Ticket ${m[0]}`, what: m[0] })),
			handleTerminalLink: (link) => { vscode.window.showInformationMessage(`ticket ${link.what}`); } }))),
		vscode.commands.registerCommand('check.undraws', () => pens.shift().dispose()),
		vscode.commands.registerCommand('check.tabs', async () => {
			const at = name => vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, name);
			const say = () => vscode.window.tabGroups.all.map(g => g.tabs.map(t => `${t.label}${t.input instanceof vscode.TabInputText ? '' : '?'}${t.isActive ? '*' : ''}${t.isDirty ? '+' : ''}`).join(' ')).join(' | ');
			const seen = [];
			vscode.window.tabGroups.onDidChangeTabs(e => seen.push(...e.closed.map(t => t.label)));
			await vscode.window.showTextDocument(at('b.other'), { preview: false });
			vscode.window.showInformationMessage(`Tabs ${say()}`);
			const first = vscode.window.tabGroups.activeTabGroup.tabs.find(t => t.label === 'a.plain');
			vscode.window.showInformationMessage(`Closed ${await vscode.window.tabGroups.close(first)} ${say()} ${seen}`);
		}),
		vscode.commands.registerCommand('check.speaks', async () => {
			const item = vscode.languages.createLanguageStatusItem('check', { language: 'json' });
			item.text = '$(check) Checked'; item.detail = 'all of it'; item.severity = vscode.LanguageStatusSeverity.Warning;
			item.command = { command: 'check.count', title: 'Count again' };
			const doc = await vscode.languages.setTextDocumentLanguage(vscode.window.activeTextEditor.document, 'json');
			const bad = await vscode.languages.setTextDocumentLanguage(doc, 'klingon').then(() => 'fine', e => e.message);
			vscode.window.showInformationMessage(`Speaks ${doc.languageId}, ${bad}`);
		}),
		vscode.commands.registerCommand('check.moves', async () => {
			const at = name => vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, name);
			const there = async name => vscode.workspace.fs.stat(at(name)).then(() => 'there', () => 'gone');
			await vscode.workspace.fs.createDirectory(at('box/in'));
			await vscode.workspace.fs.writeFile(at('box/in/x.txt'), Buffer.from('x'));
			await vscode.workspace.fs.copy(at('box'), at('copy'));
			await vscode.workspace.fs.rename(at('box/in/x.txt'), at('box/y.txt'));
			const twice = await vscode.workspace.fs.rename(at('copy/in/x.txt'), at('box/y.txt')).then(() => 'lost', () => 'kept');
			await vscode.workspace.fs.delete(at('copy'), { recursive: true });
			vscode.window.showInformationMessage(`Moves ${await there('box/y.txt')} ${await there('box/in/x.txt')} ${await there('copy')} ${twice}`);
		}),
		vscode.commands.registerCommand('check.panel', async () => {
			const panel = vscode.window.createWebviewPanel('check.panel', 'Check', vscode.ViewColumn.Beside, {
				enableScripts: true, localResourceRoots: [vscode.Uri.joinPath(context.extensionUri, 'media')],
			});
			const at = (...path) => panel.webview.asWebviewUri(vscode.Uri.joinPath(context.extensionUri, ...path));
			panel.webview.onDidReceiveMessage(message => {
				console.log(`page said ${JSON.stringify(message)}`);
				if (message.bytes) { panel.webview.postMessage({ sum: message.bytes.reduce((a, b) => a + b), back: message.bytes }); }
			});
			panel.onDidDispose(() => console.log('panel closed'));
			// A page that tries to leave all the time, also while the next one is loading.
			const site = process.env.CHECK_SITE;
			panel.webview.html = `<script>setInterval(() => { location.href = '${site}/left'; }, 1)</script>`;
			await new Promise(done => setTimeout(done, 1000));
			panel.webview.html = `<!DOCTYPE html><html><head>
				<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${panel.webview.cspSource}; script-src ${panel.webview.cspSource}; connect-src ${panel.webview.cspSource}; frame-src ${site}">
				<link rel="stylesheet" href="${at('media', 'panel.css')}">
				</head><body data-outside="${at('package.json')}"><h1>An extension draws this part</h1><p id="out"></p>
				<iframe src="${site}/frame?${encodeURIComponent(at('media', 'panel.css'))}"></iframe>
				<script>document.body.dataset.inline = 'ran'</script>
				<script type="module" src="${at('media', 'panel.js')}"></script></body></html>`;
		}),
		vscode.tasks.registerTaskProvider('count', {
			provideTasks: () => ['lines', 'words'].map(what => counting({ type: 'count', what }, what)),
			resolveTask: task => task.definition.what === 'nothing' ? undefined : counting(task.definition, task.name),
		}),
		(() => {
			// An older text of each file, which only this extension has.
			const old = path => vscode.Uri.from({ scheme: 'check-old', path, query: JSON.stringify({ ref: '~1' }) });
			const fresh = new vscode.EventEmitter();
			let word = 'old';
			return vscode.Disposable.from(
				vscode.workspace.registerTextDocumentContentProvider('check-old', { onDidChange: fresh.event, provideTextDocumentContent: uri => `${word} cat\n${JSON.parse(uri.query).ref}\n` }),
				vscode.commands.registerCommand('check.old', async () => {
					const document = await vscode.workspace.openTextDocument(old('/there/a.plain'));
					const editor = await vscode.window.showTextDocument(document);
					vscode.window.showInformationMessage(`Shown ${editor.document.uri.scheme} ${document.languageId} ${document.lineAt(1).text}`);
					word = 'older';
					fresh.fire(document.uri);
				}),
				vscode.commands.registerCommand('check.compare', () => {
					const now = vscode.window.activeTextEditor.document.uri;
					return vscode.commands.executeCommand('vscode.diff', old(now.path), now, 'Before and now');
				}),
				vscode.commands.registerCommand('check.changes', () => {
					const root = vscode.workspace.workspaceFolders[0].uri, at = name => vscode.Uri.joinPath(root, name);
					return vscode.commands.executeCommand('vscode.changes', 'All of it', [[at('a.plain'), old('/a.plain'), at('a.plain')], [at('b.other'), undefined, at('b.other')]]);
				}),
				vscode.commands.registerCommand('check.know', async () => {
					const uri = vscode.window.activeTextEditor.document.uri, at = new vscode.Position(0, 0);
					const ask = (what, ...rest) => vscode.commands.executeCommand(`vscode.${what}`, uri, ...rest);
					const list = await ask('executeCompletionItemProvider', at);
					const hovers = await ask('executeHoverProvider', at), places = await ask('executeDefinitionProvider', at);
					const symbols = await ask('executeDocumentSymbolProvider'), edit = await ask('executeDocumentRenameProvider', at, 'the');
					await vscode.workspace.fs.writeFile(vscode.Uri.joinPath(uri, '../far.plain'), Buffer.from('one\ntwo\n'));
					const other = await vscode.commands.executeCommand('vscode.executeDocumentSymbolProvider', vscode.Uri.joinPath(uri, '../far.plain'));
					vscode.window.showInformationMessage(`Knows ${list.items.map(i => i.label).join('+')}, ${hovers[0].contents[0].value}, ${places[0].range.start.line}, ${symbols.length}, ${edit.size}, ${other.length}`);
				}),
				vscode.commands.registerCommand('check.new', async () => {
					const document = await vscode.workspace.openTextDocument({ language: 'plain', content: 'made here\n' });
					await vscode.window.showTextDocument(document);
					vscode.window.showInformationMessage(`New ${document.languageId} ${document.lineAt(0).text}`);
				}));
		})(),
		vscode.commands.registerCommand('check.keyed', given => vscode.window.showInformationMessage(`Pressed ${given.said}`)),
		vscode.commands.registerCommand('check.talk', () => {
			const talks = vscode.comments.createCommentController('check.comments', 'Checker');
			talks.options = { placeHolder: 'Answer here', prompt: 'Say it here' };
			talks.commentingRangeProvider = { provideCommentingRanges: document => [new vscode.Range(1, 0, document.lineCount - 1, 0)] };
			const said = (body, name, contextValue) => ({ body: new vscode.MarkdownString(body), author: { name }, mode: vscode.CommentMode.Preview, contextValue, timestamp: new Date(0) });
			const { uri } = vscode.window.activeTextEditor.document;
			const thread = talks.createCommentThread(uri, new vscode.Range(1, 0, 1, 3), [{ ...said('Is this a cat?', 'Ada'), label: 'Pending', reactions: [{ label: '+1', iconPath: '', count: 2, authorHasReacted: false }] }]);
			thread.contextValue = 'open';
			thread.collapsibleState = vscode.CommentThreadCollapsibleState.Expanded;
			const replace = (thread, old, more) => { thread.comments = thread.comments.map(c => c === old ? { ...c, ...more } : c); };
			context.subscriptions.push(talks,
				vscode.commands.registerCommand('check.answer', ({ thread, text }) => { thread.comments = [...thread.comments, said(text, 'Me', 'mine')]; }),
				vscode.commands.registerCommand('check.answerLater', ({ thread, text }) => { thread.comments = [...thread.comments, said(`Later: ${text}`, 'Me', 'mine')]; }),
				vscode.commands.registerCommand('check.talk.two', () => { thread.contextValue = 'two'; thread.label = 'Two ways'; }),
				vscode.commands.registerCommand('check.talk.mute', () => { thread.contextValue = 'mute'; thread.label = 'No way'; }),
				vscode.commands.registerCommand('check.talk.gone', () => { thread.dispose(); vscode.window.showInformationMessage('Gone'); }),
				vscode.commands.registerCommand('check.settle', thread => { thread.state = vscode.CommentThreadState.Resolved; thread.contextValue = 'closed'; }),
				vscode.commands.registerCommand('check.change', comment => {
					const owner = threads.find(t => t.comments.includes(comment)) ?? thread;
					replace(owner, comment, { mode: vscode.CommentMode.Editing });
				}),
				vscode.commands.registerCommand('check.save', comment => { const owner = thread; replace(owner, comment, { mode: vscode.CommentMode.Preview }); }));
			const threads = [thread];
		}),
		vscode.commands.registerCommand('check.tests', () => {
			const { uri } = vscode.window.activeTextEditor.document;
			const tests = vscode.tests.createTestController('check.tests', 'Checker'), at = line => new vscode.Range(line, 0, line, 3);
			const add = (to, id, label, line) => { const t = tests.createTestItem(id, label, uri); t.range = at(line); to.add(t); return t; };
			const group = add(tests.items, 'group', 'Animals', 0);
			group.canResolveChildren = true;
			tests.resolveHandler = async item => { if (item === group && !group.children.size) { add(group.children, 'good', 'a good one', 1); add(group.children, 'bad', 'a bad one', 2); } };
			let mended = false;
			tests.refreshHandler = async () => { mended = true; add(tests.items, 'late', 'a late one', 3); };
			const go = how => async (request, stop) => {
				const run = tests.createTestRun(request, how), all = [];
				const take = t => t.children.size ? t.children.forEach(take) : all.push(t);
				if (!group.children.size) { await tests.resolveHandler(group); }
				if (request.include) { request.include.forEach(take); } else { tests.items.forEach(take); }
				for (const t of all) {
					run.started(t);
					run.appendOutput(`${how} \x1b[31m${t.id}\x1b[0m\r\n`);
					if (how === 'Wait') { await new Promise(done => stop.onCancellationRequested(done)); run.skipped(t); }
					else if (t.id === 'bad' && !mended) {
						const why = vscode.TestMessage.diff('It said the wrong thing', 'meow', 'woof');
						why.location = new vscode.Location(uri, at(3));
						run.failed(t, why, 1234);
					} else { run.passed(t, 12); }
				}
				run.end();
			};
			tests.createRunProfile('Run', vscode.TestRunProfileKind.Run, go('Run'), true);
			tests.createRunProfile('Wait', vscode.TestRunProfileKind.Run, go('Wait'));
			tests.createRunProfile('Debug', vscode.TestRunProfileKind.Debug, go('Debug'), true);
			context.subscriptions.push(tests, vscode.commands.registerCommand('check.test', item => vscode.window.showInformationMessage(`${item.id} of ${item.parent?.id}`)));
		}),
		vscode.commands.registerCommand('check.sources', () => {
			const root = vscode.workspace.workspaceFolders[0].uri, at = name => vscode.Uri.joinPath(root, name);
			const source = vscode.scm.createSourceControl('check', 'Basket', root);
			const open = name => ({ command: 'vscode.open', title: 'Open', arguments: [at(name)] });
			const mine = source.createResourceGroup('mine', 'Mine'), none = source.createResourceGroup('none', 'Nothing');
			none.hideWhenEmpty = true;
			mine.resourceStates = [{ resourceUri: at('other.plain'), contextValue: 'new', command: open('other.plain') }, { resourceUri: at('b.other'), command: { command: 'check.count', title: '' } }];
			source.inputBox.placeholder = 'What changed';
			source.acceptInputCommand = { command: 'check.accept', title: 'Check in', arguments: [source] };
			source.statusBarCommands = [{ command: 'check.accept', title: '$(check) all in', arguments: [source] }];
			context.subscriptions.push(source, vscode.commands.registerCommand('check.accept', of => {
				vscode.window.showInformationMessage(`Checked in ${of.inputBox.value}`);
				of.inputBox.value = '';
				mine.resourceStates = mine.resourceStates.slice(1);
			}));
		}),
		vscode.commands.registerCommand('check.source', of => vscode.window.showInformationMessage(`About ${of.resourceUri?.path.split('/').pop() ?? of.label}`)),
		vscode.commands.registerCommand('check.message', async () => {
			const git = (await vscode.extensions.getExtension('vscode.git').activate()).getAPI(1);
			if (!git.repositories.length) { await new Promise(done => git.onDidOpenRepository(done)); }
			const box = git.repositories[0].inputBox;
			// The first text that it gets, also when that stays only for a moment.
			for (const end = Date.now() + 20000; !box.value && Date.now() < end;) { await new Promise(done => setTimeout(done, 1)); }
			vscode.window.showInformationMessage(`It said ${box.value}`);
			box.value = 'Written for you';
		}),
		vscode.commands.registerCommand('check.language', () => vscode.window.showInformationMessage(vscode.l10n.t('It is {0}', vscode.env.language))),
		vscode.commands.registerCommand('check.name', about => about ? `${about.first} name` : 'plain'),
		vscode.commands.registerCommand('check.run', async () => {
			const said = [];
			const over = new Promise(done => {
				vscode.tasks.onDidStartTask(e => said.push(`${e.execution.task.name}`));
				vscode.tasks.onDidEndTaskProcess(e => said.push(`ended ${e.exitCode}`));
				vscode.tasks.onDidEndTask(() => done());
			});
			const all = await vscode.tasks.fetchTasks();
			await vscode.tasks.executeTask(new vscode.Task({ type: 'count', what: 'own' }, vscode.TaskScope.Workspace, 'own', 'count', new vscode.ProcessExecution('/bin/sh', ['-c', 'exit 3'])));
			await over;
			await vscode.tasks.executeTask(all.find(t => t.name === 'prepare'));
			vscode.window.showInformationMessage(`Tasks: ${said.join(', ')}; ${all.some(t => t.name === 'lines')}`);
		}),
		vscode.debug.registerDebugConfigurationProvider('check', {
			resolveDebugConfiguration: (_, config) => config.name ? config : { type: 'check', request: 'launch', name: 'This file', program: '${file}' },
			resolveDebugConfigurationWithSubstitutedVariables: (_, config) => ({ ...config, seen: true }),
		}),
		vscode.debug.registerDebugAdapterDescriptorFactory('check', { createDebugAdapterDescriptor: session => new vscode.DebugAdapterInlineImplementation(new Reader(session)) }),
		vscode.debug.onDidStartDebugSession(s => console.log(`debug started ${s.name}`)),
		vscode.debug.onDidTerminateDebugSession(s => console.log(`debug ended ${s.name}`)),
		vscode.debug.onDidChangeBreakpoints(e => console.log(`breakpoints ${e.added.length} new, ${e.removed.length} gone, ${vscode.debug.breakpoints.length} in all`)),
		vscode.commands.registerCommand('check.debug', async () => vscode.window.showInformationMessage(`Started: ${await vscode.debug.startDebugging(vscode.workspace.workspaceFolders[0], 'Second')}`)),
	);
};

// Editors of its own: for `.art` only this extension has what is in the file, and for `.poem` it changes the text in the window.
const drawing = context => {
	const say = text => vscode.window.showInformationMessage(text);
	const changed = new vscode.EventEmitter();
	const read = async uri => new TextDecoder().decode(await vscode.workspace.fs.readFile(uri)).trim();
	const write = (uri, text) => vscode.workspace.fs.writeFile(uri, new TextEncoder().encode(`${text}\n`));
	const keep = async (document, uri) => { say(`Keeps ${document.text}`); if (document.text.endsWith('full')) { throw new Error('The disk is full'); } await write(uri, document.text); };
	context.subscriptions.push(vscode.window.registerCustomEditorProvider('check.art', {
		onDidChangeCustomDocument: changed.event,
		openCustomDocument: async uri => {
			const text = await read(uri);
			if (text.startsWith('bad')) { throw new Error('This is no art'); }
			return { uri, text, dispose: () => say(`Art gone ${text}`) };
		},
		resolveCustomEditor: (document, panel) => {
			panel.webview.options = { enableScripts: true };
			panel.webview.html = `<p>${document.text}</p>`;
			say(`Art has ${document.text}`);
			panel.webview.onDidReceiveMessage(({ add }) => {
				const before = document.text;
				const to = text => { document.text = text; say(`Art has ${text}`); };
				to(before + add);
				changed.fire({ document, label: 'Add', undo: () => to(before), redo: () => to(before + add) });
			});
		},
		saveCustomDocument: document => keep(document, document.uri),
		saveCustomDocumentAs: keep,
		revertCustomDocument: async document => { document.text = await read(document.uri); say(`Art is back to ${document.text}`); },
		backupCustomDocument: async (document, { destination }) => { await write(destination, document.text); return { id: destination.toString(), delete: () => {} }; },
	}));
	context.subscriptions.push(vscode.commands.registerCommand('check.moveArt', async () => {
		const at = name => vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, name);
		const edit = new vscode.WorkspaceEdit();
		edit.renameFile(at('a.art'), at('moved.art'));
		say(`Moved ${await vscode.workspace.applyEdit(edit)}`);
	}));
	for (const kind of ['check.poem', 'check.rhyme']) {
		context.subscriptions.push(vscode.window.registerCustomEditorProvider(kind, {
			resolveCustomTextEditor: (document, panel) => {
				panel.webview.options = { enableScripts: true };
				const show = () => { const text = document.getText().trim(); panel.webview.html = `<p>${text}</p>`; say(`${kind} has ${text}`); };
				show();
				context.subscriptions.push(vscode.workspace.onDidChangeTextDocument(e => { if (e.document === document && e.contentChanges.length) { show(); } }));
				panel.webview.onDidReceiveMessage(({ add }) => {
					const edit = new vscode.WorkspaceEdit();
					edit.insert(document.uri, new vscode.Position(0, 0), add);
					vscode.workspace.applyEdit(edit);
				});
			},
		}));
	}
};

// A notebook of lines: one that starts with # is words, and the others are code.
const booking = context => {
	const { NotebookCellData, NotebookCellKind, NotebookData, NotebookCellOutput, NotebookCellOutputItem } = vscode;
	context.subscriptions.push(vscode.workspace.registerNotebookSerializer('check-book', {
		deserializeNotebook: bytes => {
			const text = new TextDecoder().decode(bytes);
			if (text.startsWith('bad')) { throw new Error('This is no book'); }
			return new NotebookData(text.split('\n').filter(l => l).map(l => l.startsWith('#') ? new NotebookCellData(NotebookCellKind.Markup, l, 'markdown') : new NotebookCellData(NotebookCellKind.Code, l.replaceAll('|', '\n'), 'python')));
		},
		serializeNotebook: async data => {
			if (data.cells.some(c => c.value.startsWith('slow'))) { vscode.window.showInformationMessage('Packing'); await new Promise(done => setTimeout(done, 1500)); }
			return new TextEncoder().encode(data.cells.map(c => c.value.replaceAll('\n', '|') + '\n').join(''));
		},
	}));
	const make = (id, label) => {
		const c = vscode.notebooks.createNotebookController(id, 'check-book', label);
		c.supportedLanguages = ['python'];
		c.supportsExecutionOrder = true;
		let n = 0;
		c.executeHandler = async (cells, book) => {
			for (const cell of cells) {
				const run = c.createNotebookCellExecution(cell);
				run.executionOrder = ++n;
				run.start(1000);
				const text = cell.document.getText();
				if (text === 'fail') { await run.replaceOutput(new NotebookCellOutput([NotebookCellOutputItem.error(new Error('It went wrong'))])); run.end(false, 3500); continue; }
				if (text === 'picture') { await run.replaceOutput(new NotebookCellOutput([NotebookCellOutputItem.text('no', 'text/plain'), new NotebookCellOutputItem(Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAIAAAADCAIAAAA2iEnWAAAAEElEQVR4nGP4z8AARAwoFABE0AX7pM/egAAAAABJRU5ErkJggg==', 'base64'), 'image/png')])); run.end(true, 1002); continue; }
				if (text === 'wait') { await new Promise(done => run.token.onCancellationRequested(done)); run.end(undefined); continue; }
				const out = new NotebookCellOutput([NotebookCellOutputItem.stdout(`${label} read `)]);
				await run.replaceOutput(out);
				await run.appendOutputItems(NotebookCellOutputItem.stdout(`${text} of ${book.cellCount}\n`), out);
				run.end(true, 1002);
			}
		};
		context.subscriptions.push(c);
		return c;
	};
	// What helps in a cell: `one` is wrong, `name` is known and `na` can be finished.
	const cell = { scheme: 'vscode-notebook-cell', language: 'python' };
	const wrong = vscode.languages.createDiagnosticCollection('cells');
	const look = d => { if (d.uri.scheme === cell.scheme) { wrong.set(d.uri, d.getText().startsWith('one') ? [new vscode.Diagnostic(new vscode.Range(0, 0, 0, 3), 'one is not two')] : []); } };
	vscode.workspace.textDocuments.forEach(look);
	context.subscriptions.push(wrong, vscode.workspace.onDidOpenTextDocument(look), vscode.workspace.onDidChangeTextDocument(e => look(e.document)),
		vscode.languages.registerHoverProvider(cell, { provideHover: (d, at) => new vscode.Hover(`cell word ${d.getText(d.getWordRangeAtPosition(at))} of ${vscode.window.activeTextEditor?.document.languageId}`) }),
		vscode.languages.registerCompletionItemProvider(cell, { provideCompletionItems: d => { const i = new vscode.CompletionItem('name_of_cell'); i.additionalTextEdits = [vscode.TextEdit.insert(new vscode.Position(0, 0), 'import names\n')]; return [i]; } }));
	make('one', 'First');
	make('two', 'Second');
	context.subscriptions.push(
		vscode.workspace.onDidOpenNotebookDocument(b => console.log(`book opened ${b.cellCount}`)),
		vscode.workspace.onDidChangeNotebookDocument(e => console.log(`book changed ${e.contentChanges.length} ${e.cellChanges.length}`)),
		vscode.commands.registerCommand('check.book', async () => {
			const book = vscode.window.activeNotebookEditor.notebook;
			const edit = new vscode.WorkspaceEdit();
			edit.set(book.uri, [vscode.NotebookEdit.insertCells(0, [new NotebookCellData(NotebookCellKind.Code, 'made', 'python')])]);
			const done = await vscode.workspace.applyEdit(edit);
			vscode.window.showInformationMessage(`Book: ${done} ${book.cellAt(0).document.getText()} ${await book.save()} ${book.isDirty}`);
		}),
		vscode.commands.registerCommand('check.fall', () => process.kill(process.pid, 'SIGKILL')),
		vscode.commands.registerCommand('check.bookNew', async () => {
			const book = await vscode.workspace.openNotebookDocument('check-book', new NotebookData([new NotebookCellData(NotebookCellKind.Code, 'fresh', 'python')]));
			const editor = await vscode.window.showNotebookDocument(book);
			vscode.window.showInformationMessage(`New: ${editor.notebook.cellCount} ${book.isUntitled}`);
		}),
	);
};

// Those that the person closed.
const closed = [];

// A terminal without a program. With `how` it is a task, and ends by itself.
class Drawn {
	constructor(name, how) {
		const write = new vscode.EventEmitter(), close = new vscode.EventEmitter(), rename = new vscode.EventEmitter(), limit = new vscode.EventEmitter();
		Object.assign(this, { name, how, line: '', write, close: () => closed.push(name), over: close, rename, limit });
		this.onDidWrite = write.event;
		this.onDidClose = close.event;
		this.onDidChangeName = rename.event;
		this.onDidOverrideDimensions = limit.event;
	}
	open(size) {
		this.write.fire(`\x1b[1m${this.name}\x1b[0m is open, ${size.columns > 9 && size.rows > 1}\r\n`);
		if (this.how) { this.write.fire(this.how === 'broken' ? 'a.plain:1:2 Drawn badly\r\n' : 'All is well\r\n'); this.over.fire({ fine: 0, broken: 2 }[this.how]); }
	}
	setDimensions(size) { this.size = `${size.columns}x${size.rows}`; }
	handleInput(text) {
		for (const c of text) {
			if (c !== '\r') { this.line += c; this.write.fire(c); continue; }
			const line = this.line;
			this.line = '';
			this.write.fire(`\r\n${line.toUpperCase()}\r\n`);
			if (line.startsWith('name ')) { this.rename.fire(line.slice(5)); }
			if (line === 'small') { this.limit.fire({ columns: 30, rows: 5 }); }
			if (line === 'size') { this.write.fire(`size ${this.size}\r\n`); }
			if (line === 'end') { this.over.fire(); }
			if (line.startsWith('end ')) { this.over.fire(Number(line.slice(4))); }
		}
	}
}
const drawn = (name, location) => vscode.window.createTerminal({ name, pty: new Drawn(name), location });

const counting = (definition, name) => {
	const task = new vscode.Task(definition, vscode.TaskScope.Workspace, name, 'count', new vscode.ShellExecution(`echo ${definition.what} > ready.txt`));
	if (name === 'lines') { task.group = vscode.TaskGroup.Test; }
	return task;
};

// A debugger for text: a program is its lines, and each step reads one.
class Reader {
	constructor(session) {
		this.config = session.configuration;
		this.said = new vscode.EventEmitter();
		this.onDidSendMessage = this.said.event;
		this.line = 0;
		this.stops = [];
		this.lines = [];
	}
	dispose() { console.log('debugger let go'); }
	event(event, body) { this.said.fire({ type: 'event', seq: 0, event, body }); }
	stop(reason) { this.event('stopped', { reason, threadId: 1, allThreadsStopped: true }); }
	go(most) {
		for (let n = 0; n < most; n++) {
			this.event('output', { category: 'stdout', output: `read ${this.lines[this.line]}\n` });
			this.line++;
			if (this.line >= this.lines.length) { this.event('terminated'); return; }
			if (this.stops.includes(this.line + 1)) { this.stop('breakpoint'); return; }
		}
		this.stop('step');
	}
	handleMessage(m) {
		if (m.type === 'response') { this.event('output', { output: `in the terminal: ${m.success}\n` }); this.event('initialized'); return; }
		const reply = (body, fail) => this.said.fire({ type: 'response', seq: 0, request_seq: m.seq, command: m.command, success: !fail, message: fail, body });
		const a = m.arguments ?? {};
		switch (m.command) {
			case 'initialize': return reply({ supportsConfigurationDoneRequest: true, supportsEvaluateForHovers: true });
			case 'launch':
				if (this.config.bad) { return reply({ error: { id: 1, format: 'No {what} here.', variables: { what: 'program' } } }, 'bad'); }
				this.lines = require('fs').readFileSync(this.config.program, 'utf8').trimEnd().split('\n');
				reply();
				if (this.config.terminal) { this.said.fire({ type: 'request', seq: 1, command: 'runInTerminal', arguments: { cwd: '', args: ['echo', "it's", '$HOME'], env: { A: 'b c', B: null } } }); return; }
				return this.event('initialized');
			case 'setBreakpoints': this.stops = a.breakpoints.map(b => b.line); return reply({ breakpoints: a.breakpoints.map(b => ({ verified: true, line: b.line })) });
			case 'configurationDone': reply(); if (this.config.stay || this.stops.includes(1)) { this.stop('breakpoint'); } else { this.go(1000); } return;
			case 'threads': return reply({ threads: [{ id: 1, name: 'Reader' }] });
			case 'stackTrace': return reply({ stackFrames: [{ id: 7, name: `line ${this.line + 1}`, source: { path: this.config.program }, line: this.line + 1, column: 1 }] });
			case 'scopes': return reply({ scopes: [{ name: 'Now', variablesReference: 1 }, { name: 'Later', variablesReference: 2, expensive: true }] });
			case 'variables': return reply({ variables: a.variablesReference === 1 ? [{ name: 'text', value: this.lines[this.line], variablesReference: 0 }] : this.lines.map((value, i) => ({ name: `${i + 1}`, value, variablesReference: 0 })) });
			case 'evaluate': return a.expression === 'bad' ? reply(undefined, 'No such thing') : reply({ result: `${a.expression} at ${this.line + 1}`, variablesReference: 0 });
			case 'continue': reply(); return this.go(1000);
			case 'next': reply(); return this.go(1);
			case 'disconnect': return reply();
			default: return reply();
		}
	}
}
