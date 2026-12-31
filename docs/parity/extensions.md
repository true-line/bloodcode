# Extensions

VS Code's own extension host runs unmodified, and BloodCode answers it. What the host asks for is in the
`MainThread...Shape` interfaces of `src/vs/workbench/api/common/extHost.protocol.ts`, and VS Code's answers are in
`src/vs/workbench/api/browser/mainThread*.ts`. This is about VS Code 1.152 (commit 2b340e8).

The order is a judgement from the must-work list. Those extensions' own packages have not been read yet.

| | Area | Interfaces | For |
| --- | --- | --- | --- |
| 1 | Languages, errors, documents, edits | LanguageFeatures, Languages, Diagnostics, Documents, TextEditors, BulkEdits | TypeScript, ESLint, Prettier, Python |
| 2 | Output, logs, progress, status bar, quick pick, dialogs | OutputService, Logger, Progress, StatusBar, QuickOpen, Diaglogs | nearly all |
| 3 | Commands, menus, `when`, saved state, secrets | Commands, Storage, SecretState | nearly all |
| 4 | Webviews and custom editors | Webviews, WebviewPanels, WebviewViews, CustomEditors | Claude Code's panel, GitLens, GitHub Pull Requests, AWS |
| 5 | Sign-in, and links back to the app | Authentication, Urls | GitHub, Copilot, AWS |
| 6 | Tree views | TreeViews | Docker, GitLens, AWS |
| 7 | Source control | SCM, QuickDiff, Decorations, Timeline | Git, GitLens |
| 8 | Terminals | TerminalService, TerminalShellIntegration | Python, Docker |
| 9 | Tasks | Task | TypeScript, Docker |
| 10 | Debugging | DebugService | both debuggers |
| 11 | Review comments | Comments | GitHub Pull Requests |
| 12 | Tests | Testing | Python |
| 13 | Notebooks | Notebook, NotebookDocuments, NotebookEditors, NotebookKernels, NotebookRenderers | Jupyter |

## What must hold

- A call that BloodCode does not know is answered or refused, never left waiting. An extension that waits for ever hangs.
- No answer from an extension can close the window.
- A pattern is matched against the whole path, as in `src/vs/base/common/glob.ts`. One with a `base` stays inside it.
- A `.vsix` is a zip file from outside. Paths that leave its folder, links and very large files are refused.
- Installing runs nothing. Extensions start on their activation events, and
  `capabilities.untrustedWorkspaces` says what one may do in a folder that is not trusted.

## Refused so far

A change to several files is refused whole when it has a snippet, the contents of a new file, a notebook cell, or a file
that is not on this computer.

## Differences to know

VS Code refuses a change to a setting that nothing declared (`ERROR_UNKNOWN_KEY` in
`src/vs/workbench/services/configuration/common/configurationEditing.ts`). BloodCode writes it.

## Unfinished APIs

VS Code gives some extensions APIs that are not final. They name them in `enabledApiProposals`.

- TypeScript has 6, Git 34, GitHub sign-in 5, Markdown 11, and npm, JSON and HTML 1 each. CSS and Emmet have none.
- Copilot Chat has 67. It is left out.

## Useful tests

- `src/vs/workbench/api/test/browser/`: extHostTreeViews, extHostWebview, extHostAuthentication, extHostStatusBar,
  extHostDecorations, extHostTask, extHostTesting and extHostNotebook.
- `src/vs/platform/contextkey/test/common/` for `when`. VS Code's own shortcuts, from `tools/vscode/registry.mjs`,
  hold over a thousand rows to try a parser on.
