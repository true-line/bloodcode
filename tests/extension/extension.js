// A small extension that uses one of each thing BloodCode serves. tests/extensions.py runs it.
const vscode = require('vscode');

exports.activate = async context => {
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
		vscode.commands.registerCommand('check.count', async more => {
			const count = context.globalState.get('count', 0) + more;
			await context.globalState.update('count', count);
			const choice = await vscode.window.showInformationMessage(`Counted ${count}`, 'Again', 'Stop');
			console.log(`chose ${choice}`);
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
