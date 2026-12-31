// A small extension that uses one of each thing BloodCode serves. tests/extensions.py runs it.
const vscode = require('vscode');

let state;

// VS Code no longer takes what an extension keeps by now, but a file can still be written.
exports.deactivate = async () => {
	await new Promise(done => setTimeout(done, 300));
	require('fs').appendFileSync(require('path').join(state, 'ends'), 'x');
};

exports.activate = async context => {
	state = context.globalStorageUri.fsPath;
	require('fs').mkdirSync(state, { recursive: true });
	const plain = { language: 'plain', scheme: 'file' };
	const word = vscode.workspace.getConfiguration('check').get('word');
	const spans = doc => [...doc.getText().matchAll(new RegExp(word, 'g'))]
		.map(m => new vscode.Range(doc.positionAt(m.index), doc.positionAt(m.index + word.length)));

	const found = vscode.languages.createDiagnosticCollection('check');
	const look = doc => found.set(doc.uri, spans(doc).map(r => new vscode.Diagnostic(r, `"${word}" is misspelt`, vscode.DiagnosticSeverity.Warning)));
	vscode.workspace.textDocuments.forEach(look);
	vscode.workspace.onDidChangeTextDocument(e => look(e.document));

	context.subscriptions.push(found,
		vscode.languages.registerHoverProvider(plain, {
			provideHover: (doc, at) => new vscode.Hover(`**${doc.getText(doc.getWordRangeAtPosition(at))}** at ${at.line}:${at.character}`),
		}),
		vscode.languages.registerDefinitionProvider(plain, {
			provideDefinition: doc => new vscode.Location(doc.uri, new vscode.Position(2, 3)),
		}),
		vscode.languages.registerReferenceProvider(plain, {
			provideReferences: doc => spans(doc).map(r => new vscode.Location(doc.uri, r)),
		}),
		vscode.languages.registerCompletionItemProvider(plain, {
			provideCompletionItems: () => [
				new vscode.CompletionItem('the', vscode.CompletionItemKind.Text),
				Object.assign(new vscode.CompletionItem('then', vscode.CompletionItemKind.Snippet), { insertText: new vscode.SnippetString('then $1') }),
			],
		}, '.'),
		vscode.languages.registerDocumentFormattingEditProvider(plain, {
			provideDocumentFormattingEdits: doc => spans(doc).map(r => vscode.TextEdit.replace(r, 'the')),
		}),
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
		vscode.languages.registerSignatureHelpProvider(plain, {
			provideSignatureHelp: () => {
				const one = Object.assign(new vscode.SignatureInformation('sit(on, mat)', 'Sits.'), { parameters: [new vscode.ParameterInformation('on'), new vscode.ParameterInformation([8, 11])] });
				return Object.assign(new vscode.SignatureHelp(), { signatures: [one], activeSignature: 0, activeParameter: 1 });
			},
		}, '('),
		vscode.languages.registerDocumentSymbolProvider(plain, {
			provideDocumentSymbols: doc => doc.getText().split('\n').filter(l => l).map((l, i) => new vscode.DocumentSymbol(l, '', vscode.SymbolKind.String, doc.lineAt(i).range, doc.lineAt(i).range)),
		}),
		vscode.commands.registerCommand('check.folder', async () => {
			await context.secrets.store('one', 'hush');
			const names = async (...what) => (await vscode.workspace.findFiles(...what)).map(f => vscode.workspace.asRelativePath(f)).sort().join();
			console.log(`found ${await names('**/*.{txt,plain}')} | ${await names('**/*', null)} | ${(await names('**/*.txt', '**/deep/**'))} | ${await names('sub/*')}`);
			console.log(`secret ${await context.secrets.get('one')} ${(await context.secrets.keys()).join()}`);
			await context.workspaceState.update('times', context.workspaceState.get('times', 0) + 1);
			console.log(`times ${context.workspaceState.get('times')}`);
		}),
		vscode.commands.registerCommand('check.late', () => {
			console.log('late');
			context.globalState.update('much', 'm'.repeat(600000));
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
	);
};
