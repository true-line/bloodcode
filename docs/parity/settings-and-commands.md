# Settings and command names

People have VS Code's names in their `settings.json` and `keybindings.json`, and extensions call commands by name. So a name
has to do here what it does there. This list compares both with VS Code 1.152 (commit 2b340e8), as of 2027-01-01.

| | In VS Code | In BloodCode |
| --- | --- | --- |
| Commands with a name | 2565 | 504 under the same name |
| In the command palette | 1120 | 263 |
| With a shortcut on a Mac | 905 | 327 |
| Run by 142 of the most downloaded extensions | 327 | 46 run for an extension. 118 more exist, but only people and agents can run them |
| Settings of the editor itself | 1604 | 123 are read |
| Settings of its built-in extensions | 736 | 10 are read, all of Git |
| The base set of settings, below | 213 | 64 work, 5 in part |

VS Code's number holds 356 settings for its own chat and many for Windows, so the whole of it is not the goal. The counts go
by name. Some things work here under a name of our own, and a setting that is not read can still match because VS Code's
default is what we always do. "Work" means that the code acts on the setting. For 14 of the 64 no test names the setting yet.
Commands of VS Code's Git extension, such as `git.clone`, are not in the counts.

## How to run it again

```
node tools/vscode/registry.mjs VSCODE_DIR LISTS
python3 -I tools/vscode/calls.py LISTS CALLS.json
python3 tools/vscode/audit.py LISTS VSCODE_DIR CALLS.json
```

`app/base_tests.blood` keeps the commands that extensions run from getting lost. Whoever adds one of VS Code's
adds its name there. `tools/vscode/base_settings.txt` is the base set of settings. Whoever builds one changes its line from `no`
to `works`, with a test of its effect. `audit.py` fails when one that should work is not read any more.

`app/setting_list.blood` has a row for every setting that BloodCode acts on: what it does, its values, its default, and what it
needs. The help in `settings.json` and the search for agents come from it. `app/setting_list_tests.blood` fails for a setting
that the code reads without a row, and proves each `needs` both ways: nothing changes without the other setting, and something
does with it. Whoever builds a setting that only counts together with another enters that in `needs`.

## Commands, in the order to build them

1. **Extensions may run the commands that we have.** `.Run` in `app/extensions.blood` lets through seven, and `App.does` some
   more. Everything else is answered with "not found", although it is in the palette. VS Code runs every command for an
   extension (`api/browser/mainThreadCommands.ts`). An extension on this computer has the person's rights already, so there a
   list of what is allowed protects little. Keep out only what answers for the person: cards, trust, "Never Ask" and the
   sign-ins. Installing an extension keeps its question.
   An extension in a dev container has only the container's rights. It must not get out of it through a command, so for those a
   list of what is allowed stays, without anything that starts a program, changes settings or reaches files on this computer.
   Most used: `workbench.extensions.installExtension` (29 extensions), `vscode.openFolder` (24), `revealFileInOS` (16),
   `workbench.extensions.search` (13), `workbench.actions.view.problems` (7), `editor.action.formatDocument`,
   `workbench.action.closeActiveEditor`, `workbench.action.chat.open` (6 each).
   Arguments come as a list there and as an object in `App.run_with`, so each needs its own reading.
   `commands.getCommands` has to name ours too.
2. **Commands that extensions run and we lack.**

| Command | Extensions | What it does |
| --- | --- | --- |
| `workbench.action.reloadWindow` | 33 | Starts the window again with the same files. Many offer it after a setting changed |
| `extension.open` | 16 | Shows the page of an extension by its id |
| `vscode.openWith` | 12 | Opens a file in a given editor, such as an extension's own |
| `workbench.action.openWalkthrough` | 10 | Needs walkthroughs. Until then it should open the extension's page |
| `workbench.action.openSettingsJson`, `openGlobalSettings`, `openWorkspaceSettings`, `openSettings2` | 9, 2, 2, 4 | Opens the settings, at a name when one is given |
| `workbench.action.terminal.copySelection`, `clearSelection`, `selectToPreviousCommand`, `scrollToBottom`, `runSelectedText` | 8, 6, 3, 2, 2 | Claude Code reads the terminal with the first two |
| `revealInExplorer` | 7 | Shows a file in the list |
| `editor.action.showReferences`, `goToLocations`, `peekLocations` | 6, 4, 1 | A click on "3 references" above a function runs the first |
| `workbench.action.openGlobalKeybindings` | 6 | With a text to search for |
| `type`, `cursorMove`, `editorScroll`, `revealLine`, `replacePreviousChar`, `compositionStart` and its kin, `cut`, `paste` | 1 to 5 | Vim can't work without them. An extension may also take `type` over |
| `workbench.action.lockEditorGroup`, `focusActiveEditorGroup`, `openEditorAtIndex` | 4, 3, 2 | Claude Code runs all three |
| `workbench.trust.manage`, `workbench.action.files.openFolder`, `workbench.extensions.action.showExtensionsWithIds` | 4 each | |
| `editor.action.insertSnippet`, `editor.action.inlineSuggest.hide`, `workbench.action.closePanel`, `closeSidebar`, `focusAuxiliaryBar` | 3, 3, 3, 3, 2 | |
| `editor.action.insertFinalNewLine` | 1 | EditorConfig runs it, and `editor.action.trimTrailingWhitespace`, which we have but don't let it run |
| `runCommands`, `noop` | 1, 2 | Runs several commands from one shortcut, and none |

3. **Commands that people put on keys.** Full screen (`workbench.action.toggleFullScreen`), closing groups and other files
   (`closeOtherEditors`, `closeGroup`, `closeAllGroups`), pinning (`pinEditor`), `openEditorAtIndex1` to `9`, moving tabs and
   groups (`moveEditorLeftInGroup`, `moveActiveEditorGroupLeft` and the other directions), `splitEditorOrthogonal`,
   `toggleMaximizeEditorGroup`, `showAllEditors`, `showAllSymbols`, `switchWindow`, all in `workbench.action.`. In the terminal
   `split`, `findNext`, `runRecentCommand`, `scrollToPreviousCommand`, `scrollUp`, `focusNextPane` and `sendSequence`.
   `workbench.files.action.compareWithSaved`, `debug.openView`, `editor.showCallHierarchy`, `editor.showTypeHierarchy`.
4. **Keys inside lists and small windows.** `list.focusDown`, `list.select`, `list.expand` and 26 more, `selectNextSuggestion`,
   `acceptSelectedSuggestion`, `closeFindWidget`, `closeParameterHints`, `jumpToNextSnippetPlaceholder`, `quickInput.accept`. They
   work here with fixed keys, so a person can't give them others.

## Settings, in the order to build them

The names are in `tools/vscode/base_settings.txt`. What each does is in `editor/common/config/editorOptions.ts` for `editor.`, in
`workbench/browser/workbench.contribution.ts` for `workbench.` and `window.`, in `workbench/contrib/files/browser/files.contribution.ts`
for `files.` and `explorer.`, and in `workbench/contrib/terminal/common/terminalConfiguration.ts` for the terminal.

1. **What changes the text or a file, where a wrong result is kept.** `files.eol`, `files.encoding`, `files.autoGuessEncoding`,
   `editor.autoClosingBrackets`, `autoClosingQuotes`, `autoSurround`, `editor.formatOnPaste`, `formatOnType`,
   `formatOnSaveMode`, `editor.trimAutoWhitespace`, `editor.emptySelectionClipboard`, `files.enableTrash`,
   `explorer.confirmDelete`, `files.readonlyInclude`.
2. **What bothers people who turned it off or changed it.** `editor.acceptSuggestionOnEnter`, `suggestOnTriggerCharacters`,
   `quickSuggestionsDelay`, `tabCompletion`, `snippetSuggestions`, `wordBasedSuggestions`, `suggest.insertMode`,
   `hover.enabled`, `hover.delay`, `inlayHints.enabled`, `codeLens`, `lightbulb.enabled`, `editor.links`, `dragAndDrop`,
   `multiCursorModifier`, `wordSeparators`, `find.seedSearchStringFromSelection`, `gotoLocation.multipleDefinitions`.
   `editor.lineNumbers` takes `relative` as `on`, and Vim's users set that.
3. **The terminal.** `defaultProfile.osx`, `profiles.osx`, `env.osx`, `cwd`, `scrollback`, `macOptionIsMeta`, `cursorStyle`,
   `cursorBlinking`, `lineHeight`, `copyOnSelection`, `rightClickBehavior`, `confirmOnExit`, `confirmOnKill`, `enableBell`,
   `minimumContrastRatio`, `shellIntegration.enabled`, `defaultLocation`.
4. **Git.** `git.enabled`, `git.path`, `git.autofetch`, `git.confirmSync`, `git.postCommitCommand`, `git.branchPrefix`,
   `git.pruneOnFetch`, `git.rebaseWhenSync`, `git.untrackedChanges`, `git.openRepositoryInParentFolders`.
5. **The list of files and the search.** `explorer.autoReveal`, `sortOrder`, `fileNesting.enabled` and `.patterns`,
   `excludeGitIgnore`, `confirmDragAndDrop`, `files.watcherExclude`, `search.useIgnoreFiles`, `smartCase`, `searchOnType`,
   `followSymlinks`.
6. **Tabs, window and looks.** `workbench.iconTheme`, `colorCustomizations`, `editor.tokenColorCustomizations`,
   `semanticHighlighting.enabled`, `workbench.editorAssociations`, `startupEditor`, `sideBar.location`,
   `workbench.editor.limit.*`, `wrapTabs`, `tabSizing`, `labelFormat`, `highlightModifiedTabs`, `openSideBySideDirection`,
   `revealIfOpen`, `window.zoomLevel`, `restoreWindows`, `title`, `diffEditor.renderSideBySide`, `ignoreTrimWhitespace`,
   `hideUnchangedRegions.enabled`, `editor.padding.top`, `minimap.side`, `folding`, `glyphMargin`.
7. **Network and privacy.** `http.proxy` and `http.proxyStrictSSL` do nothing. `telemetry.telemetryLevel` is not
   needed: extensions always hear `off`, and BloodCode itself sends nothing.

## A name that we don't know must not be silent

- A setting of VS Code's that has no effect here gets a hint in `settings.json`, as VS Code has for an unknown one
  (`workbench/contrib/preferences/browser/preferencesRenderers.ts`, "Unknown Configuration Setting"). One that an installed
  extension declares has no hint.
- A command that an extension asked for in vain is counted in `Host.unmet`, and nobody reads that. It belongs in the extension's
  page and in the output, once per name.
- A shortcut for an unknown command gets the same hint in `keybindings.json`.

## What the Copilot extension declares

`extensions/copilot/package.json` has 167 settings and 109 commands. Of the settings 28 are its plain ones, 58 are previews and
experiments, and 81 are for its developers.

**Wanted under the same name**, because people see them as a part of the editor:

| Name | Here |
| --- | --- |
| `github.copilot.enable` (by language) | Not read. Text and data files are never sent, and suggestions are off until turned on. A language that was turned off in VS Code is on here |
| `github.copilot.nextEditSuggestions.enabled` | Nothing to switch yet, because there are no next edit suggestions |
| `github.copilot.chat.completions.toggle`, `.enable`, `.disable`, `github.copilot.chat.openModelPicker` (for suggestions) | Not under this name |
| `github.copilot.git.generateCommitMessage`, and `chat.commitMessageGeneration.instructions` | No |
| `github.copilot.git.resolveMergeConflicts` | No |
| `github.copilot.chat.explain`, `.fix`, `github.copilot.tests.fixTestFailure` | Problems can be added to the message, no command for the rest |
| `github.copilot.terminal.explainTerminalLastCommand` | No |
| `github.copilot.chat.review` (selection), `.review.changes`, `.stagedChanges`, `.unstagedChanges` | No |
| `github.copilot.chat.attachFile`, `.attachSelection`, `.compact` | The first two as `workbench.action.chat.attachContext` and `attachSelection`. The agent compacts by itself |
| `github.copilot.chat.codeGeneration.useInstructionFiles` | Each agent reads its own files |

Any agent should be able to answer them, not only Copilot. They send a request that the person can read.

**Only for Copilot's own agent**, so not ours: the choice of prompts and tools by model, its index, its subagents, its memory,
caches, limits for tokens, request logs, OpenTelemetry, cloud sessions, its command line program, sign-in and feedback. The same
goes for most of the 356 `chat.` settings in the editor itself.

**Cut before:** several background terminals, a list of commands that never ask, keeping changes after a delay, a conversation for
each inline prompt, and voice. [The list](ai.md#left-out) has the reasons.

From the editor's own `chat.` settings these are wanted: `chat.disableAIFeatures`, `chat.fontSize`, `chat.fontFamily`,
`chat.editor.fontSize`, `chat.editor.wordWrap`, `chat.notifyWindowOnConfirmation`, `chat.notifyWindowOnResponseReceived`,
`chat.editing.confirmEditRequestRemoval`, `chat.requestQueuing.defaultAction`.
