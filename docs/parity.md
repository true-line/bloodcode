# Path to feature parity

Every VS Code feature area has a row here, with the step of [the plan](plan.md) that covers it, or a
reason for leaving it out. The list was made from the feature folders in VS Code 1.152's source
(`src/vs/workbench/contrib`, `src/vs/editor/contrib` and `extensions`). A pull request that adds or
finishes a feature updates its row.

**Step** is 2, 3 or 4, `Later` for after the first release, or `Out`.

**Status** is one of:

- **Works**: usable in BloodCode's window.
- **Partly**: some of it is usable in the window.
- **Proven**: a test program showed that it can work. It is not in the window.
- **No**: not started.

## What comes next

The tables below say which areas are covered. These lists say what VS Code does in each one, with its
files, defaults and Mac shortcuts:

- [Window, files, search, terminal and Git](parity/window.md)
- [AI](parity/ai.md)
- [Extensions](parity/extensions.md)
- The text editor: `textview/vscode_tests.blood` has 253 cases recorded in VS Code's own editor. All of them match.
- Quick open: `app/quickopen_tests.blood` has 58 queries with the files that VS Code finds for them, in order. All of
  them match.
- File patterns: `exthost/glob_tests.blood` has 94 cases of a pattern that an extension can give, and whether VS Code
  takes a path for it. All of them match.
- Find and replace in a file: `textview/find_tests.blood` has 46 cases. All of them match.

In order of how much they matter in daily use:

1. Extension panels, sign-in and themes in the window, for most of the must-work extensions.
2. A list of all problems, and renaming with language extensions.
3. Shortcuts with `when`, and commands for several tabs and files.
4. Blame, and a merge editor.
5. Links in the terminal, and terminals that are kept after a restart.
6. Debugging, tasks, tests and notebooks.

`node tools/vscode/registry.mjs VSCODE_DIR OUT_DIR` writes VS Code's settings, shortcuts and commands with
their defaults.

## Editing

| Feature | Step | Status |
| --- | --- | --- |
| Type, select, copy, cut, paste, save | 2 | Works |
| Large files | 2 | Works at 100 MB. Files over 1 GB are refused |
| Syntax colours | 2 | Partly: files are coloured with VS Code's own kind of grammars, for 126 languages. Every colour of the window comes from one table, under VS Code's names, so a theme can change it. A way to choose a theme, bold and italic, colours in the side by side view, and grammars from extensions are missing |
| Undo and redo | 2 | Works |
| Several cursors and column selection | 2 | Works, with up to 10,000 cursors. Dragging past the top does not scroll |
| Find and replace in a file | 2 | Works, with capitals, whole words, patterns and find in selection. Keeping the case of what is replaced, earlier searches and line breaks in the fields are missing. Patterns differ from JavaScript's in rare cases |
| Folding, sticky scroll, bracket matching, indent guides | 2 | Partly: folding by indentation and `#region`, indent guides, and going to the matching bracket. No folding from a language server, no guides or marks for brackets, no sticky scroll. Folds are forgotten when a file is closed |
| Marks for the same word and the same selection | 2 | Works, by comparing the text |
| Word, line and indent commands, comment toggling | 2 | Works, with VS Code's shortcuts, also those with Option and those of two keys in a row |
| Brackets and quotes in pairs, and indenting on Enter | 2 | Works |
| Word wrap, encodings, line endings, language detection | 2 | Partly: Windows line endings are kept, and can't be changed yet |
| Diff editor, and several files in one diff | 2 | Partly: one file side by side, staged against on disk or committed against staged. Enter opens the file at that line, and the change it is at can be staged, unstaged or taken back. No editing inside it, no single-column view, and no several files in one |
| Merge editor and conflict markers | 2 | No |
| Drag and drop of text | 2 | No |
| Drop files from Finder | 2 | Works on the text, the terminal and the agent panel. Dropping on the file explorer opens a file, and does not copy or move it yet |
| Snippets and Emmet | 3 | Partly: snippets from extensions, and VS Code's Emmet extension comes with the Homebrew install. No snippets of one's own |
| Input methods, for languages such as Japanese | 4 | Partly: what is being composed shows in the text. Not tried with a real input method on a Mac |
| Minimap | Later | No |

## Window and files

| Feature | Step | Status |
| --- | --- | --- |
| Default theme from blood-lang.org | 2 | Works |
| Tabs, split editors and several windows | 2 | Partly: tabs, which open and close in VS Code's order, and split editors made by dragging a tab to a side or with Command-Backslash. A single click opens a preview tab, which the next one replaces. Tabs, split editors, carets and open folders come back after a restart, and Command-Shift-T opens a closed tab again. A file shows in one group at a time, tabs can't be pinned, and a tab can't be pulled out into its own window |
| Move and resize the side bar, terminal and agent panel | 2 | Works. Each can go on any side of any other, and the layout is kept |
| Drag single views and files between parts, floating windows | 2 | No |
| File explorer, file watching, open and save dialogs | 2 | Partly: the explorer opens files, in VS Code's order and without the folders that it hides. It makes, renames, moves, copies and duplicates files, and deletes to the Trash after a question, from a menu, from keys and from the palette. Changed files have the colours and letters of Git. Command-O shows the Mac's Open dialog, Command-N makes a new file, and Save As shows the Save dialog. The list and the open files are read again after each command and agent answer. Choosing several files, dragging in the list, undoing a file operation and noticing other changes by itself are missing |
| Command palette, quick open, menus | 2 | Partly: quick open, which finds files in VS Code's order with recent ones first and goes to a line with `name:12:3`, and a palette with the commands so far. `@` lists the symbols of the open file. No menus, and the last commands are forgotten when the window closes |
| Settings for the user and for a folder | 2 | Partly: files in VS Code's format, read again when saved. Used so far: `editor.fontSize`, `editor.tabSize`, `editor.insertSpaces`, `editor.detectIndentation`, `editor.quickSuggestions`, `editor.acceptSuggestionOnCommitCharacter`, `editor.formatOnSave`, `editor.defaultFormatter`, `editor.guides.indentation`, `editor.occurrencesHighlight`, `editor.selectionHighlight`, `editor.inlineSuggest.enabled`, `files.autoSave` and its delay, `files.exclude` (for the search only), `files.hotExit`, `files.trimTrailingWhitespace`, `files.insertFinalNewline`, `files.trimFinalNewlines`, `search.exclude`, `git.enableSmartCommit`, `scm.diffDecorations`, `workbench.editor.enablePreview` and `terminal.integrated.fontSize`. A mistake in the file is marked where it is. No settings page, and none for one language |
| Keybindings, with VS Code's defaults | 2 | Partly: every command in the palette can have its own shortcut, from `keybindings.json` in VS Code's format. Shortcuts of two keys in a row work, also there. No `when`, and the editor's own keys, such as undo, can't be moved |
| Status bar, notifications, breadcrumbs, zen mode | 2 | Partly: a status bar with the branch, problems, line and column, indentation, line ending, language and extensions' own items, and messages from extensions. Each part of the path above the text lists its folder. It has no symbols. No zen mode |
| Workspaces with several folders | 2 | No |
| Workspace trust, before a folder's code or tasks can run | 2 | Partly: no extension runs before the person trusts the folder, and the answer is remembered. The file list and the Git list start no program that the folder's own Git settings name before that. Git's hooks in the folder still run for a commit |
| Crash recovery, unsaved files, local history, timeline | 2 | Partly: unsaved text comes back after a crash, and after quitting without a question. Closing a tab asks first. The agent panel can put files back as they were before a message. No history of a file yet |
| A `bloodcode` command that opens files, folders and diffs | 2 | Partly: opens one file or folder |
| Image, audio, video and PDF preview | 3 | No |
| Markdown preview | 3 | No |
| Built-in browser | 3 | No |
| Welcome pages and walkthroughs | 4 | No |
| Profiles | Later | No |
| Settings Sync and cloud changes | Later | No. Microsoft's service is not open to other editors as far as we know, so it needs its own store |
| Translations | Later | No |

## Search

| Feature | Step | Status |
| --- | --- | --- |
| Search across files | 2 | Works, with capitals, whole words, patterns, and files to include and exclude. F4 goes to the next result |
| Replace across files | 2 | Partly: every match at once, with no undo |
| Search editor | 3 | No |

## Terminal

| Feature | Step | Status |
| --- | --- | --- |
| A live terminal with bzsh as the default shell | 2 | Works |
| Command marks, exit status and output for each command | 2 | Works for agents, not drawn |
| Several terminals, with the agent keeping to one | 2 | Works |
| The Mac's keys in the terminal: moving, deleting, clearing, scrolling | 2 | Works |
| Terminal splits, names, profiles, find, links | 2 | Partly: find |
| Keep terminals after a restart | 2 | No |
| Terminal suggestions | 3 | No |
| Terminal API for extensions, with shell integration | 3 | No |

## AI

| Feature | Step | Status |
| --- | --- | --- |
| Agent panel for any Agent Client Protocol agent | 2 | Works, also with a real Claude account. It says why an agent did not start, and shows the agent's permission mode. Answers show their Markdown, with a Copy button on code. Links open the file at its line, or a web page after a question. A whole answer can be copied, but a part of it can't be selected yet. The agent, its mode, its model and earlier conversations can be chosen in the window. A command can be allowed for the session, in the folder it was asked about in. The prompt has several lines, @ or Command-/ adds a file, and / lists the agent's commands. The last terminal command with its output, the problems of a file, and with Command-I the selected lines can go with a prompt. So can pictures, from a file or the clipboard. A prompt sent during an answer waits for its end |
| Swap Claude for Copilot | 2 | Works, from "Agent: Choose an Agent" or with the start command. Copilot has not been tried signed in |
| Agents run commands in the visible terminal, after approval | 2 | Works |
| Agents send input, read output and stop a terminal | 2 | Works for the agent's own last command. Typing has a card each time |
| Agent edits shown as a diff to accept or refuse | 2 | Partly: keep or undo one change, a file or all, with VS Code's commands. Text that the person or another program changed since is left alone |
| One agent for each worktree | 2 | Partly: each worktree opens in its own window, and by the code each window has its own agent in its own folder. Not tried on a Mac yet |
| Copilot inline suggestions, through its language server | 3 | Partly: Tab takes one, Command-Right its next word, Escape drops it, and Option-Backslash asks now. Off until the person says yes on a card. Option-] and Option-[ go through several. Suggestions show with a real account on a Mac. Tab beside an open list has not been tried there since it was changed |
| Inline suggestions from extensions | 3 | No |
| Chat participants, tools and models from extensions | 3 | Partly: an agent can use an extension's tool, after a yes on a card each time. Tools with a `when` condition are not offered. An extension can use another's language model, after a yes on a card for those two. Pictures are not passed on. A prompt that starts with `@name` goes to that chat participant, which needs a language model from an extension. Its buttons, file trees and edits are not shown |
| MCP servers from extensions and settings | 3 | Partly: from the folder's `.vscode/mcp.json`, with a card for each server before it starts, and from the person's own `~/.config/bloodcode/mcp.json` and from extensions. Servers with an `input` or a sandbox are left out |
| Inline chat | 3 | No |
| Voice | Later | No |
| Copilot Chat's own panel | Out | Needs a library licensed only for VS Code. The agent panel replaces it |

## Git

| Feature | Step | Status |
| --- | --- | --- |
| Status, stage, commit, push, pull | 2 | Works |
| Switch branch, stash, discard a change | 2 | Works for branches, stash, fetch, undoing the last commit, and discarding a file or all changes after a question. A commit with nothing staged offers to take everything. Selected lines can be staged and taken back |
| Worktrees: list, create, open, remove | 2 | Works. Each opens in its own window |
| Change marks beside the text, blame, history graph | 2 | Partly: marks beside changed lines, and Option-F5 goes to the next. No blame or history graph |
| Source control API for other extensions | 3 | Proven for the Git extension |

## Languages

| Feature | Step | Status |
| --- | --- | --- |
| Errors and warnings from extensions, problems panel | 3 | Partly: marked under the text and at its edge, counted, and Option-F8 goes to the next. No list of all problems |
| Completion, hover, parameter hints | 3 | Partly: completion, with the imports it adds, and hover. Without an extension the list has the words of the open files. `exthost` can ask for parameter hints, and the window does not show them yet |
| Go to definition, references, peek, call and type hierarchy | 3 | Partly: go to definition and to references. The rest is missing |
| Rename, quick fixes, refactoring preview | 3 | Partly: quick fixes. Rename is proven, and not in the window yet. No preview |
| Formatting | 3 | Works for a whole file, also on save |
| Outline, symbols, inlay hints, code lens, semantic colours | 3 | Partly: Shift-Command-O lists the symbols of a file. Marking the same word is proven, and not in the window yet. The rest is missing |
| Built-in HTML, CSS, JSON and Markdown support | 3 | Partly: VS Code's own HTML, CSS, JSON and TypeScript extensions come with the Homebrew install, as far as the window shows what they offer. No Markdown preview |

## Run, test and debug

| Feature | Step | Status |
| --- | --- | --- |
| Tasks, with problem matchers | 3 | No |
| Debugger: breakpoints, stepping, variables, console | 3 | No |
| Test explorer and coverage | 3 | No |
| Output and log panels | 3 | No |
| Notebooks and interactive windows | 3 | No |

## Extensions

| Feature | Step | Status |
| --- | --- | --- |
| Run unmodified extensions in VS Code's own host | 3 | Partly: in the window, in a folder that the person trusts. The Homebrew install has them on, and needs Node for them. Other builds need the start option `--host`. Passwords, file dialogs and changes to settings are not in the window yet, and each says so |
| Browse, install, update and disable, from Open VSX | 3 | Partly: the window lists what is installed and removes one. Searching and installing from the store is proven from the command line, with a stand-in store. open-vsx.org itself has not been tried |
| Install from a `.vsix` file | 3 | Works: opening the file offers to install it. Damaged and hostile files are refused |
| Colour, icon and product icon themes | 3 | No |
| Commands, menus, tree views, status bar items | 3 | Partly: commands in the palette, status bar items, and lists in the side bar with their menus and conditions. No icons, dragging, or menus inside menus |
| Webviews and custom editors | 3 | Proven for panels, in a test window on a Mac, for about 60 MB in one run. Side bar views are answered but not drawn yet. No restoring, find in a page or custom editors |
| Account sign-in and secret storage | 3 | Proven: VS Code's own GitHub extension signed in with a stand-in server, and the Mac's keychain keeps the secrets. Real GitHub is not tested. The window does not use it yet |
| Review comments beside the text | 3 | No |
| Limits on what an extension may reach | 3 | No |
| Start late, stop when idle | 3 | Works: the process starts for a language, a command or at the start, and stops after five idle minutes. After three crashes in a row it stays off. A file in the folder can start one too (`workspaceContains`). Changed files are only noticed on a Mac |
| Microsoft's Marketplace | Out | Its terms do not allow other editors. Open VSX replaces it |

## Remote work

| Feature | Step | Status |
| --- | --- | --- |
| Dev containers | 3 | No. Microsoft's extension can't be used, so BloodCode needs its own support |
| Port forwarding | 3 | No. Comes with dev containers |
| Remote SSH | Later | No. Open Remote - SSH is the candidate |
| Tunnels and the browser version | Later | No |
| WSL | Out | Windows only, and the first release is for Macs |
| Live Share | Out | Microsoft's own service and licence. No substitute chosen |

## Release

| Feature | Step | Status |
| --- | --- | --- |
| Signed and notarised Mac build, Homebrew cask | 4 | No |
| Updates for people who did not use Homebrew | 4 | No |
| Screen readers, high contrast, keyboard-only use, sounds | 4 | No |
| Memory and speed budgets in CI | 4 | Partly: memory is measured, with no limit |
| Process explorer and startup report | 4 | No |
| Issue reporter | 4 | No |
| Organisation policies | Later | No |
| Intel Macs, Linux and Windows | Later | No. The first release is for Apple silicon |
| Microsoft's telemetry, surveys and experiments | Out | Not wanted |

## Must-work extensions

None of these has been tested as published. "In the window" means that a test drove it there on Linux, built from source. Whether each is on Open VSX must be checked before step 3.

| Extension | Step | Status and what it needs |
| --- | --- | --- |
| Any colour theme | 3 | No |
| ESLint | 3 | In the window |
| Prettier | 3 | In the window |
| TypeScript and JavaScript | 3 | In the window |
| React (JSX, TSX and a snippets extension) | 3 | In the window |
| Python | 3 | BasedPyright is in the window, and replaces Pylance. **At risk**: VSCodium lists Microsoft's own as incompatible |
| JavaScript and Python debuggers | 3 | No. The debugger |
| Claude Code | 2, 3 | Works as an agent in step 2, with a stand-in model. Its own panel needs webviews, step 3 |
| Copilot | 2, 3 | Works as an agent in step 2, with a stand-in model. Inline suggestions are step 3 |
| GitLens | 3 | No. **At risk**: webviews |
| GitHub Pull Requests | 3 | No. **At risk**: webviews, sign-in and review comments |
| AWS Toolkit | 3 | No. **At risk**: webviews and sign-in |
| Docker | 3 | No. Tree views, tasks and terminals |
| Dev Containers | 3 | No. **At risk**: needs BloodCode's own support |
| Jupyter | 3 | No. **At risk**: notebooks and webviews |

## What decides whether parity is possible

Three things carry most of the risk, so each gets a small proof at the start of step 3, before the work
that depends on it:

1. **Webviews.** Claude Code's panel, GitLens, GitHub Pull Requests, AWS and Jupyter all need them. A small
   extension's panel works in a test window. None of these has been tried.
2. **Account sign-in.** GitHub and AWS need it. It works with a stand-in server. Neither real service has been tried.
3. **Dev containers without Microsoft's extension.**
