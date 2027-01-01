// A language pack with a program, which takes its own texts from `l10n`.
const vscode = require('vscode');
exports.activate = context => {
	const old = JSON.parse(process.env.VSCODE_NLS_CONFIG ?? '{}').locale;
	context.subscriptions.push(vscode.commands.registerCommand('words.say', () => vscode.window.showInformationMessage(`${vscode.l10n.t('Good morning, {0}', 'Ada')} (${vscode.env.language}, ${old})`)));
};
