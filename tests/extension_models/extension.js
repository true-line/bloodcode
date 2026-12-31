// A stand-in for an extension that brings language models. It says back what it hears.
const vscode = require('vscode');

exports.activate = context => {
	const model = { id: 'small', name: 'Echo Small', family: 'echo', version: '1', maxInputTokens: 100, maxOutputTokens: 100, capabilities: { toolCalling: true } };
	const provider = {
		provideLanguageModelChatInformation: () => [model, { ...model, id: 'large', name: 'Echo Large' }],
		provideLanguageModelChatResponse: async (info, messages, options, progress, token) => {
			const text = messages.at(-1).content.map(part => part.value).join('');
			console.log(`model heard ${text}`);
			if (text === 'fail') { throw vscode.LanguageModelError.Blocked('not that'); }
			if (text === 'slow') {
				progress.report(new vscode.LanguageModelTextPart('wait'));
				await new Promise(done => token.onCancellationRequested(done));
				console.log('model stopped');
				return;
			}
			progress.report(new vscode.LanguageModelTextPart(`${info.id} says `));
			progress.report(new vscode.LanguageModelTextPart(text));
			progress.report(new vscode.LanguageModelToolCallPart('1', 'look', { at: text }));
		},
		provideTokenCount: async (_, text) => text.length,
	};
	context.subscriptions.push(vscode.lm.registerLanguageModelChatProvider('echo', provider));
};
