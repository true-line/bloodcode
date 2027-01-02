# Path to feature parity

Every VS Code feature area has a row here, with the step of [the plan](plan.md) that covers it, or a
reason for leaving it out. The list was made from the feature folders in VS Code 1.152's source
(`src/vs/workbench/contrib`, `src/vs/editor/contrib` and `extensions`). A pull request that adds or
finishes a feature updates its row.

**Step** is 2, 3 or 4, 5 for after the first release, or `Out`. [The plan](plan.md#scope) says what is out and why.

**Status** is one of:

- **Works**: usable in BloodCode's window.
- **Partly**: some of it is usable in the window.
- **Proven**: a test program showed that it can work. It is not in the window.
- **No**: not started.

## What comes next

The tables below say which areas are covered. These lists say what VS Code does in each one, with its
files, defaults and Mac shortcuts:

- [Window, files, search, terminal and Git](parity/window.md)
- [Every item of VS Code's menus, and what is left out](parity/menus.md)
- [Settings and command names, and what extensions call](parity/settings-and-commands.md)
- [AI](parity/ai.md)
- [Extensions](parity/extensions.md)
- [After the first release](parity/later.md)
- The text editor: `textview/vscode_tests.blood` has 253 cases recorded in VS Code's own editor. All of them match.
- Quick open: `app/quickopen_tests.blood` has 58 queries with the files that VS Code finds for them, in order. All of
  them match.
- File patterns: `exthost/glob_tests.blood` has 94 cases of a pattern that an extension can give, and whether VS Code
  takes a path for it. All of them match.
- Find and replace in a file: `textview/find_tests.blood` has 46 cases. All of them match.

In order of how much they matter in daily use:

1. Terminals that are kept after a restart.
2. Noticing changes on disk, and undo for what was done to files.
3. A merge editor, and a graph of the history.
4. Inlay hints, code lens and semantic colours from language extensions.
5. A small view of the settings that a question is about, and previews of Markdown and pictures.

What extensions need has its own order, in step 3 of [the plan](plan.md#steps): panels first, then themes, sign-in,
tasks, source control, review comments, tests, debugging, notebooks and dev containers.

`node tools/vscode/registry.mjs VSCODE_DIR OUT_DIR` writes VS Code's settings, shortcuts and commands with
their defaults.

## Editing

| Feature | Step | Status |
| --- | --- | --- |
| Type, select, copy, cut, paste, save | 2 | Works |
| Large files | 2 | Works at 100 MB. Files over 1 GB are refused |
| Syntax colours | 2 | Partly: files are coloured with VS Code's own kind of grammars, for 126 languages. Every colour of the window comes from one table, under VS Code's names, and a theme of an extension changes them. Grammars of extensions work too, except those in the older XML format. Bold, italic, underlined and struck text shows too. Colours in the side by side view are missing |
| Fonts | 2 | Partly: `editor.fontFamily`, `terminal.integrated.fontFamily`, `editor.fontLigatures` and `terminal.integrated.fontLigatures.enabled`. A font whose letters are not equally wide is passed over. `editor.fontWeight`, `terminal.integrated.fontWeight` and `editor.lineHeight` too, with weights in steps, so that 800 and 900 look like bold. `editor.letterSpacing` is missing, because Blood's `ui` can't do it on a Mac |
| Undo and redo | 2 | Works |
| Several cursors and column selection | 2 | Works, with up to 10,000 cursors. A cursor can be added at the next or the previous match, or at all of them. Columns can be selected by page, with the mouse, and as a mode (`editor.columnSelection`). Dragging past the top does not scroll |
| Find and replace in a file | 2 | Works, with capitals, whole words, patterns and find in selection. The case of what is replaced can be kept. Earlier searches and line breaks in the fields are missing. Patterns differ from JavaScript's in rare cases |
| Folding, sticky scroll, bracket matching, indent guides | 2 | Partly: folding by indentation, `#region` or a selection, indent guides, and going to the matching bracket. Pairs of brackets have colours by depth, and lines between them with `editor.guides.bracketPairs`. Angle brackets have no colour, `(]` counts as a pair, and `independentColorPoolPerBracketType` is not read. Sticky scroll shows the lines that the text is in, by indentation or by an extension's symbols. It has no keyboard focus and no fold marks. No folding from a language server. Folds are forgotten when a file is closed |
| Marks for the same word and the same selection | 2 | Works, by comparing the text |
| Word, line and indent commands, comment toggling | 2 | Works, with VS Code's shortcuts, also those with Option and those of two keys in a row. Sorting, reversing and removing double lines, changing the case, a selection anchor, and passing over a match are there too, and so are reindenting, overtype mode (`editor.overtypeCursorStyle` is not read) and changing both halves of a tag at once (`editor.linkedEditing`). Each key that moves, deletes or scrolls is a command |
| Brackets and quotes in pairs, and indenting on Enter | 2 | Works, with the rules of VS Code's language configurations (`editor.autoIndent`) |
| The caret and the line that it is in | 2 | Partly: `editor.cursorStyle`, `cursorWidth`, `cursorHeight`, `cursorBlinking`, `cursorSurroundingLines`, `rulers`, `renderLineHighlight`, `matchBrackets` and `scrollBeyondLastLine`. Without the setting the caret stands still, where VS Code's blinks. `smooth`, `phase` and `expand` blink like `blink`, and at most 6 rulers are drawn |
| Word wrap, encodings, line endings, language detection | 2 | Partly: word wrap, with Option-Z. The comparison and lines over 50,000 bytes do not wrap. Line endings, indentation and the language can be chosen in the status bar, and `files.associations` is read. `editor.action.changeTabDisplaySize` is there. Another encoding than UTF-8 and finding out the language from the text are missing |
| Diff editor, and several files in one diff | 2 | Partly: one file side by side, staged against on disk or committed against staged. Enter opens the file at that line, and the change it is at can be staged, unstaged or taken back. Extensions can open a comparison too, also of texts that only they have. No editing inside it, no single-column view, and no several files in one |
| Merge editor and conflict markers | 2 | Partly: both sides of a conflict in a file have a colour, a name and buttons, with the commands of VS Code's merge-conflict extension. `merge-conflict.diffViewPosition` is not read. No merge editor |
| Drag and drop of text | 2 | No |
| Drop files from Finder | 2 | Works on the text, the terminal and the agent panel. Dropping on the file explorer opens a file, and does not copy or move it yet |
| Snippets and Emmet | 3 | Partly: snippets from extensions, and VS Code's Emmet extension comes with the Homebrew install. No snippets of one's own |
| Input methods, for languages such as Japanese | 4 | Partly: what is being composed shows in the text. Not tried with a real input method on a Mac |
| Minimap | 2 | Partly: on at first as in VS Code, with `enabled`, `maxColumn`, `renderCharacters` and `showSlider`. The left side, the sizes `fill` and `fit`, hiding by itself, scale and headings are missing |

## Window and files

| Feature | Step | Status |
| --- | --- | --- |
| Default theme from blood-lang.org | 2 | Works |
| Tabs, split editors and several windows | 2 | Partly: tabs, which open and close in VS Code's order, and split editors made by dragging a tab to a side or with Command-Backslash. A single click opens a preview tab, which the next one replaces. Tabs, split editors, carets and open folders come back after a restart, and Command-Shift-T opens a closed tab again. A long row of tabs scrolls, the middle button closes a tab, and a dot marks unsaved text. A tab can move to a window of its own and back. A file can show in several groups, with one text and one undo history, and its own caret in each. Groups can stay empty. Save All, Revert File and Auto Save are there. New Window and Close Folder give a window without a folder. Open Recent lists earlier folders and files. A folder opens in place of the window (`window.openFoldersInNewWindow`), or in a new one while an agent's conversation or a command runs there. Tabs can't be pinned, there is no command that copies a tab to a new window, and on Linux tabs can't be dragged between windows |
| Move and resize the side bar, terminal and agent panel | 2 | Works. Each can go on any side of any other. Lines between them light up and can be dragged, and a part that is dragged very small shuts. Command-J hides the terminal and Option-Command-B the agent panel, and the terminal can take the editor's room. The side bar can change sides by command, the terminal has VS Code's places and alignments, and the centered layout has margins that can be dragged. The layout, what is hidden, and the window's size and place are kept |
| Menu bar | 2 | Partly: a Mac menu bar with VS Code's menus and the shortcuts in use. It shows the commands that exist, about 112 of VS Code's 202. [The list of menus](parity/menus.md) says what is missing |
| Activity bar | 2 | Partly: at the side bar, as a row above or below its list, or hidden, with `workbench.activityBar.location` and `iconClickBehavior`. It can also be dragged to any edge of the window or any side of a panel, which VS Code does not have. Groups of views from extensions show their own icons: SVG files, signs of VS Code's icon font, and signs of fonts that extensions bring. A group can be moved beside the agent, which takes the place of the secondary side bar, and not yet into the lower panel. PNG icons, and fonts whose outlines are not TrueType, still show a letter |
| Editor layouts: splits to four sides, columns, rows, a grid, flip | 2 | Works: splits to four sides, one to three columns or rows, the grid, flipping, and moving the keyboard or a tab to another group. Splitting inside a group is missing |
| Drag single views and files between parts, floating windows | 2 | Partly: a whole panel can be dragged out into a window of its own and back. Single views stay in their panel |
| File explorer, file watching, open and save dialogs | 2 | Partly: the explorer opens files, in VS Code's order and without the folders that it hides. Folders that hold only one folder share a row. It makes, renames, moves, copies and duplicates files, and deletes to the Trash after a question, from a menu, from keys and from the palette. Changed files have the colours and letters of Git. Command-O shows the Mac's Open dialog, Command-N makes a new file, and Save As shows the Save dialog. The list and the open files are read again after each command and agent answer. Choosing several files, dragging in the list, undoing a file operation and noticing other changes by itself are missing |
| Command palette, quick open, menus | 2 | Partly: quick open, which finds files in VS Code's order with recent ones first and goes to a line with `name:12:3`, and a palette with the commands so far. `@` lists the symbols of the open file. The palette finds and orders commands as VS Code does, marks the letters that match, and remembers the last ones after a restart. Similar commands, `workbench.commandPalette.preserveInput`, clearing the history, and marked letters in file names are missing |
| Settings for the user and for a folder | 2 | Partly: files in VS Code's format, read again when saved. Used so far: `editor.fontSize`, `editor.tabSize`, `editor.insertSpaces`, `editor.detectIndentation`, `editor.quickSuggestions`, `editor.acceptSuggestionOnCommitCharacter`, `editor.formatOnSave`, `editor.defaultFormatter`, `editor.guides.indentation`, `editor.occurrencesHighlight`, `editor.selectionHighlight`, `editor.inlineSuggest.enabled`, `files.autoSave` and its delay, `files.exclude` (for the search only), `files.hotExit`, `files.trimTrailingWhitespace`, `files.insertFinalNewline`, `files.trimFinalNewlines`, `search.exclude`, `git.enableSmartCommit`, `scm.diffDecorations`, `explorer.compactFolders`, `breadcrumbs.symbolPath`, `editor.renderWhitespace`, `editor.renderControlCharacters`, `editor.wordWrap`, `editor.stickyScroll.*`, `editor.minimap.*` in part, `breadcrumbs.enabled`, `workbench.colorTheme`, `workbench.editor.enablePreview` and `terminal.integrated.fontSize`. More are named in the rows of their features. Settings for one language work (`"[python]": {}`), but not for `files.autoSave`, `editor.fontFamily`, `editor.fontWeight` and `editor.fontLigatures`. A mistake in the file is marked where it is, and so are names that BloodCode does not know, values that it can't use, and settings without an effect, with the reason and a change that helps. Names and values are suggested, also by plain words such as "blink", and the card of a setting says what is so for the file at hand and who says it. Commands that do not exist are marked in `keybindings.json`. Agents find settings with `bloodcode.read.settings`. In place of a settings page there is a small view of the few settings that fit a question, with what has an effect, what does not and why, and controls that write to `settings.json`: "Preferences: Find a Setting" opens it over the text, with common settings and categories to go into, and an agent puts it in the chat with `bloodcode.agent.showSettings`, without the settings that loosen its own limits |
| Keybindings, with VS Code's defaults | 2 | Partly: every command in the palette can have its own shortcut, from `keybindings.json` in VS Code's format. Shortcuts of two keys in a row work, also there, and so do conditions (`when`). Extensions bring shortcuts, in a folder that is trusted, and their commands can have others. The editor's own keys, such as undo, can't be moved |
| Status bar, notifications, breadcrumbs, zen mode | 2 | Partly: a status bar with the branch, a linked worktree, problems, line and column, indentation, line ending, language, what extensions say about it (without pinning one entry), and extensions' own items. Messages come up at the bottom right for as long as in VS Code, and stay in a list, with Do Not Disturb. Progress in a message, and Do Not Disturb for one extension, are missing. The folder's path is beside its name in the title bar. A click on the name lists other folders to open in this window. Each part of the path above the text lists its folder, and the path goes on with the symbols around the caret where an extension gives them. Zen Mode has VS Code's settings and ends with Escape twice, or when its full screen is left |
| Workspaces with several folders | 2 | No |
| Workspace trust, before a folder's code or tasks can run | 2 | Partly: no extension runs before the person trusts the folder, and the answer is remembered. The file list and the Git list start no program that the folder's own Git settings name before that. Neither does anything that changes the repository or talks to another one: where that could start a program that came with the folder (a hook, or a setting of its own that names a program), the person is asked first. An agent waits for the same answer where the folder has settings for agents, such as `.claude` or `.github/hooks`, because Claude Code and Copilot run the hooks in there as soon as they start. Other agents are covered by a list of folder names |
| Crash recovery, unsaved files, local history, timeline | 2 | Partly: unsaved text comes back after a crash, and after quitting without a question. Closing a tab asks first. The agent panel can put files back as they were before a message. No history of a file yet |
| A `bloodcode` command that opens files, folders and diffs | 2 | Partly: opens one file or folder |
| Image, audio, video and PDF preview | 3 | No |
| Markdown preview | 3 | No |
| Built-in browser | 3 | No |
| Welcome pages and walkthroughs | 4 | No |
| Profiles | 5 | Partly: making, switching, renaming and deleting them, each with its own settings, shortcuts and extensions. What extensions remember, which ones are turned off, the person's `mcp.json` and the layout are shared. No export and no profile editor |
| Settings Sync and cloud changes | 5 | No. Microsoft's service is not open to other editors as far as we know, so it needs its own store |
| Translations | 5 | Partly: "Preferences: Configure Display Language" takes VS Code's language packs from Open VSX. Most menus, more than half of the commands, and the texts that VS Code has for Git follow it. Most messages, tips and questions are BloodCode's own and still in English, and so is what Git itself prints. Questions that give a right always are, because translations come from extensions. Hebrew and Arabic show in the right order in files, and not in the terminal, as in VS Code |

## Search

| Feature | Step | Status |
| --- | --- | --- |
| Search across files | 2 | Works, with capitals, whole words, patterns, and files to include and exclude. F4 goes to the next result. A result can be copied or opened at the side, and Shift-Option-F searches in a folder of the file list. The results take the keyboard, fold by file and have a menu. A line with two matches is one result |
| Replace across files | 2 | Partly: every match at once, those of one file, or a single one. Shift-Command-H goes there. A result can also be dismissed. Going to a result shows what replacing would make of the file (`search.useReplacePreview`), and the case can be kept. No undo |
| Search editor | 3 | No |

## Terminal

| Feature | Step | Status |
| --- | --- | --- |
| A live terminal with bzsh as the default shell | 2 | Works |
| Command marks, exit status and output for each command | 2 | Works for agents, not drawn |
| Several terminals, with the agent keeping to one | 2 | Works. The panel closes with the last terminal and opens with a new one, and a shell that failed says its exit code (`terminal.integrated.hideOnLastClosed` and `showExitAlert`) |
| The Mac's keys in the terminal: moving, deleting, clearing, scrolling | 2 | Works |
| Terminal splits, names, profiles, find, links | 2 | Partly: find, and a list of the terminals beside the panel with `terminal.integrated.tabs.enabled`, `location` and `hideCondition`. Splits and profiles work, also profiles of extensions, and links to pages and files. Names of one's own are missing, and so are links to folders and to words found by a search |
| Keep terminals after a restart | 2 | No |
| Terminal suggestions | 3 | No |
| Terminal API for extensions, with shell integration | 3 | Partly: extensions open terminals, type into them, run commands with their output and status, draw terminals of their own, and bring terminal profiles, links and fixes after a command. No suggestions from extensions, and no terminals in tabs of the editor |

## AI

| Feature | Step | Status |
| --- | --- | --- |
| Agent panel for any Agent Client Protocol agent | 2 | Works, also with a real Claude account. It says why an agent did not start, and shows the agent's permission mode. Before the first message it offers the newest conversations of the folder, and what to ask about: the chosen lines or the open file, its problems, and changed files. A click there only writes the prompt. Answers are plain text. Code and long tables are one line there, and open in a tab beside the file (`bloodcode.agent.openCode` turns off that it happens by itself). What an agent thinks is one line that opens with a click, and that says how long it took. `bloodcode.agent.thoughts` (`folded` or `open`) says how it starts. Links open the file at its line, or a web page after a question. Two switches of our own, both off at first: `bloodcode.agent.swearFilter` takes swearing out of a prompt, and `bloodcode.agent.stressTimeout` locks the chat for that many minutes after heated prompts, with a red edge that warns before. Meanwhile the panel says how long the last answers took and what the service reported, with a button for its status page. A whole answer can be copied, and so can a part of one that is selected with the mouse. A selection stays inside one answer. `chat.fontSize` and `chat.fontFamily` set the letters of the conversation. The agent, its mode, its model and earlier conversations can be chosen in the window. FreeHand's provider and model show before a prompt is sent. A command can be allowed for the session, in the folder it was asked about in. The prompt has several lines, @ or Command-/ adds a file, and / lists the agent's commands. The last terminal command with its output, the problems of a file, and the selected lines can go with a prompt. So can pictures, from a file or the clipboard. A prompt sent during an answer waits for its end. "Start fresh with a summary", on the page of an agent that is strained, begins a new conversation and puts the questions, changed files and failing commands of the old one into the prompt, for the person to change and send The system tells when an agent asks or has answered and another app is in front (`chat.notifyWindowOnConfirmation`, `chat.notifyWindowOnResponseReceived`; not tried by hand on a Mac). `chat.disableAIFeatures` ends and hides agents and Copilot's suggestions, and a folder can only turn them off |
| Swap Claude for Copilot | 2 | Works, from "Agent: Choose an Agent" or with the start command. Copilot also answers with a real account on a Mac. Its edits have not been tried that way |
| More agents from the ACP registry | 2 | Works on Linux: "More agents..." in the list of agents shows those for this computer, and adds one after a card that says what is downloaded and run. goose, Gemini CLI and Junie were installed this way. No conversation has been tried, since that needs a sign-in |
| Agents run commands in the visible terminal, after approval | 2 | Works. "Agent: Never Ask" turns the cards off, in the person's own settings only, and "Agent: Silent" the notices about what went through. [The list](parity/ai.md#5-mcp-servers) says which two cards stay |
| Agents send input, read output and stop a terminal | 2 | Works for the agent's own last command. Typing has a card each time |
| Agents show things in the window | 2 | Partly: an agent opens files at marked lines, puts two side by side, runs palette commands and puts the window back. One agent at a time controls the window, and the person can take it back. Commands that take arguments work, and the layout, Zen Mode and the look of the window go back in one step. FreeHand, which has only its shell, does the same with the command `bloodcode-window`. Tried with Claude, Copilot and FreeHand on Linux with a stand-in model |
| Agent edits shown as a diff to accept or refuse | 2 | Partly: keep or undo one change, a file or all, with VS Code's commands. The list shows in every mode, also in "Auto". A file whose earlier text is not known is listed without Undo. Text that the person or another program changed since is left alone |
| Several agents at the same time | 2 | Works on Linux with a stand-in agent, up to eight. Each has its own conversation, mode, cards and terminal. A row in the panel says which one works, asks or is done, and the list of changes names the agent. Each has a profile, which the person or the agent itself can change (`bloodcode.agent.setProfile`). Its page says how the agent does, with the reasons, which BloodCode works out itself. In a Git folder one can work in a worktree of its own: its changes are looked at from the panel and brought into the open folder, all or none. After a restart the same agents are there, each in its own folder, and nothing starts by itself: a button goes on with the last conversation. Permissions are not kept, and with two windows on a folder the first one has the agents. Not tried on a Mac yet |
| One agent for each worktree | 2 | Partly: each worktree opens in its own window, and by the code each window has its own agent in its own folder. Not tried on a Mac yet |
| An agent in a container of its own | 2 | Works on Linux with the real Claude and Copilot programs, without an account: a worktree, a terminal and a sign-in of its own, and the network open or limited to its model. On a Mac, a signed-in Copilot was tried in Apple's `container` from the window, and Claude was not. When making one fails, the panel says why and tries again on a click. See [agent-containers.md](agent-containers.md) |
| Copilot inline suggestions, through its language server | 3 | Partly: Tab takes one, Command-Right its next word, Escape drops it, and Option-Backslash asks now. Off until the person says yes on a card. Option-] and Option-[ go through several. Suggestions show with a real account on a Mac. A change elsewhere in the file shows as a card, where Tab goes to it and then makes it; that was tried with a stand-in server only. Tab beside an open list has not been tried there since it was changed `github.copilot.enable` turns them off by language |
| Inline suggestions from extensions | 3 | Partly: grey text shows, Tab takes it and runs its command, and Option-] and Option-[ go through several. A suggested snippet shows too, and Tab then goes through its gaps. Extensions are not asked in files where Copilot suggests. Changes elsewhere in the file are not shown |
| Chat participants, tools and models from extensions | 3 | Partly: an agent can use an extension's tool, after a yes on a card each time. Tools with a `when` condition are offered when it holds as the agent starts. An extension can use another's language model, after a yes on a card for those two. Pictures are not passed on. A prompt that starts with `@name` goes to that chat participant, which needs a language model from an extension. Its buttons, file trees and edits are not shown |
| MCP servers from extensions and settings | 3 | Partly: from the folder's `.vscode/mcp.json` and `.mcp.json`, with a card for each server before it starts, and from the person's own `~/.config/bloodcode/mcp.json` and from extensions. A server with an `input` asks for it in a box, each time the agent is chosen or BloodCode starts. Servers with a sandbox, or with an `input` of the type `command`, are left out |
| Events of MCP servers | 3 | VS Code has none. An event of a tool server starts a turn of an agent, for any agent (MCP Events, a beta extension). See [events](events.md) |
| Pages of MCP servers (MCP Apps) | 3 | Partly: a tool's page opens in a tab beside the file, on a Mac. Each tool that the page wants has a card, which can allow that tool for the session. Servers reached by URL have pages too, also after "MCP: Sign In to a Tool Server", when BloodCode keeps the key and sends the requests itself. Without that, a server that wants a sign-in stays with the agent, and so does the older kind with `sse`. A page gets the theme's colours, and what it has for the agent waits above the prompt until the person adds it. It can save a file into Downloads after a question. It can't use the camera, microphone or place, offer tools of its own, or see a tool's input while it is written |
| Inline chat | 3 | Partly: Command-I opens a prompt at the selected lines. The agent changes the file, and Return keeps that and Escape takes it back. A file with changes that still wait goes on in the panel, as in VS Code. The prompt lies over the text and does not move the lines apart, and the change itself shows in the comparison. The question goes into the panel's conversation. "Fix with the agent" on the card of a problem, or the command, sends the problem along. Not tried on a Mac yet |
| Dictation in the text | 5 | No |
| Voice chat, and four more extras of Copilot Chat | Out | They belong to Copilot's own agent. [The list](parity/ai.md#left-out) has the reasons |
| Copilot Chat's own panel | Out | Needs a library licensed only for VS Code. The agent panel replaces it |

## Git

| Feature | Step | Status |
| --- | --- | --- |
| Status, stage, commit, push, pull | 2 | Works |
| Switch branch, stash, discard a change | 2 | Works for branches, stash, fetch, undoing the last commit, and discarding a file or all changes after a question. A commit with nothing staged offers to take everything. Selected lines can be staged and taken back |
| Worktrees: list, create, open, remove | 2 | Works. Each opens in its own window, from the Git list, the status bar or the palette. On a Mac with bzsh the files are clones, which take no space until they change, and `bloodcode.worktree.clones` names ignored folders that come along |
| Change marks beside the text, blame, history graph | 2 | Partly: marks beside changed lines, and Option-F5 goes to the next. A click on a mark, or Option-F3, shows the old and the new lines under it, to stage or revert that change. They can't be edited there, and they lie over the text below. Blame shows in the status bar, and after the line with `git.blame.editorDecoration.enabled`, and a click shows what the commit changed in the file. Its other files are not listed. No history graph |
| Source control API for other extensions | 3 | Partly: sources of extensions show in the side bar with their groups, menus, counts, message and accept button. Git keeps BloodCode's own list, where extensions can add to the menus and use the message. An extension's history of commits and its check of the message are missing, and at most 1,000 files of a group are listed |

## Languages

| Feature | Step | Status |
| --- | --- | --- |
| Errors and warnings from extensions, problems panel | 3 | Partly: marked under the text and at its edge, counted, and Option-F8 goes to the next, or F8 through all files. A panel lists all of them, with a filter for words, files and `@source:`. No table, quick fixes from the list, related places or `problems.*` settings |
| Completion, hover, parameter hints | 3 | Partly: completion, with the imports it adds, hover, and parameter hints. Without an extension the list has the words of the open files |
| Go to definition, references, peek, call and type hierarchy | 3 | Partly: going to definitions, references and implementations, and peeking at them in the text with a list by file. The text in a peek can't be edited. Back and forward go through the places where one was, also to the last edit. Call and type hierarchy are missing |
| Rename, quick fixes, refactoring preview | 3 | Partly: quick fixes, refactoring, organizing imports and fixing all, also with a save (`editor.codeActionsOnSave`), and renaming with F2. Extensions can make, move and delete files in one change, which undo does not take back. No preview and no suggested names, and undo goes file by file. Files that are not open are written even when `files.refactoring.autoSave` is off |
| Formatting | 3 | Works for a whole file, also on save |
| Outline, symbols, inlay hints, code lens, semantic colours | 3 | Partly: Shift-Command-O lists the symbols of a file. Marking the same word is proven, and not in the window yet. The rest is missing |
| Built-in HTML, CSS, JSON and Markdown support | 3 | Partly: VS Code's own HTML, CSS, JSON and TypeScript extensions come with the Homebrew install, as far as the window shows what they offer. No Markdown preview |

## Run, test and debug

| Feature | Step | Status |
| --- | --- | --- |
| Tasks, with problem matchers | 3 | Partly: from `tasks.json`, npm and extensions, with problem matchers, and before and after debugging. A folder's own start tasks run only after a yes. Tasks that an extension runs by itself (custom execution) work, but only the person can start them. A profile has no `tasks.json` |
| Debugger: breakpoints, stepping, variables, console | 3 | Partly: all of these, with and without `launch.json`. Breakpoints can have a condition, a hit count or a message, values show on hover, and `compounds` start together. They are kept for the next start. `debug.saveBeforeStart` is missing. Each run opens a new terminal |
| Test explorer and coverage | 3 | Partly: a tree with what went wrong, marks beside the text that run a test, debugging and stopping, output in a tab, and the coverage of each file. Tests run only after a click, a key or a command, and agents can't start them. Coverage of single lines, running again after each change, and a history of runs are missing |
| Output and log panels | 3 | Partly: the channels and logs of extensions, and what they asked for that is missing. No filter, log levels, or several logs in one view |
| Notebooks and interactive windows | 3 | Partly: a notebook opens in a tab with its cells, runs them with a kernel from an extension, and shows results as text, Markdown, errors and pictures. HTML shows as plain text, and SVG, widgets and scripts do not show. Rename and parameter hints do not work in cells, and a changed notebook is not among the copies of unsaved files. No interactive window |

## Extensions

| Feature | Step | Status |
| --- | --- | --- |
| Run unmodified extensions in VS Code's own host | 3 | Partly: in the window, in a folder that the person trusts. The Homebrew install has them on, and needs Node for them. Other builds need the start option `--host`. Extensions can change settings, also names that no extension declared, which VS Code refuses. Passwords and file dialogs are not in the window yet, and each says so |
| Browse, install, update and disable, from Open VSX | 3 | Partly: the window searches the store, installs an extension with those that it needs, lists what is installed and removes one. It takes the newest stable version unless you choose another, and an extension can be turned off, also for one folder. 18 extensions were installed from the real open-vsx.org this way, on Linux. The Extensions view lists what is installed and searches the store, and updates are found and installed as in VS Code ([how](extensions.md)). Each extension has a page with its description, what it adds and its changes, without pictures. Any version can be chosen, also a preview, and a new publisher is asked about. No recommendations, ratings or sorting |
| Install from a `.vsix` file | 3 | Works: opening the file offers to install it. Damaged and hostile files are refused |
| Colour, icon and product icon themes | 3 | Partly: colour themes of extensions, from "Preferences: Color Theme" or `workbench.colorTheme`, VS Code's high contrast themes, and a theme that follows the Mac. No icon themes, and none in the older XML format |
| Commands, menus, tree views, status bar items | 3 | Partly: commands in the palette, status bar items, and lists in the side bar with their menus and conditions. No icons, dragging, or menus inside menus |
| Webviews and custom editors | 3 | Partly: extensions show pages of HTML in tabs, in the side bar and beside the agent, drawn by macOS's own web view. A link in a page can run a command only if the extension allowed all of them for it. A list of allowed commands counts as none. An extension's own editor for a file shows in the file's tab, with Undo, Save, Revert and "Reopen Editor With...", over a text or over what only the extension can read. No restoring after a restart, find in a page, outline or comparison for such an editor, or a copy of its unsaved changes after a crash unless it is over a text |
| Account sign-in and secret storage | 3 | Proven: VS Code's own GitHub extension signed in with a stand-in server, and the Mac's keychain keeps the secrets. Real GitHub is not tested. The window does not use it yet |
| Review comments beside the text | 3 | Partly: a list in the side bar, marks beside the text, and answering, changing and adding comments. Not tried with a real pull request |
| Limits on what an extension may reach | 3 | No |
| Start late, stop when idle | 3 | Works: the process starts for a language, a command or at the start, and stops after five idle minutes. After three crashes in a row it stays off. A file in the folder can start one too (`workspaceContains`). Changed files are only noticed on a Mac |
| Microsoft's Marketplace | Out | Its terms do not allow other editors. Open VSX replaces it |

## Remote work

| Feature | Step | Status |
| --- | --- | --- |
| Dev containers | 3 | Proven: own support on `@devcontainers/cli`, tested with Docker on Linux. On a Mac it uses Docker, which was not tried there, or Apple's `container`. With that one Microsoft's Node image, a Dockerfile with a feature from ghcr.io, and ESLint from the store inside the container worked. [What Apple's can't do](dev-containers.md). Before a start it shows what runs on this computer and which folders the container gets. Microsoft's extension is not in the store |
| Port forwarding | 3 | Partly: ports of a dev container are reachable on this computer, and a terminal lists them. No Ports panel, no `portsAttributes`, and no API for extensions |
| Remote SSH | 5 | No. Open Remote - SSH, which is in the store, takes the place of Microsoft's. Not tried |
| Tunnels and the browser version | 5 | No |
| WSL | 5 | No. Suggested: it waits until there is a Windows build |
| Live Share | 5 | No. Open Collaboration Tools, which is in the store, takes the place of Microsoft's. Not tried |

## Release

| Feature | Step | Status |
| --- | --- | --- |
| Signed and notarised Mac build, Homebrew cask | 4 | No |
| Updates for people who did not use Homebrew | 4 | No |
| Screen readers, high contrast, keyboard-only use, sounds | 4 | Partly: files, panels, lists and tabs have names and states for a screen reader, and new messages are announced. High contrast and less motion follow the Mac. Accessibility help (Option-F1) and the accessible view (Option-F2) explain and read each part, VS Code's sounds and announcements are there for what exists here, and whatever has the keyboard has a line around it. In the terminal's text, Option-Up and Option-Down go from command to command. A Mac in CI checks what VoiceOver says, but nobody has listened to it yet. The card about the code at the caret opens by key and is said, and lines between panels move with the arrow keys. The marks beside the text can't be reached by a screen reader. [The list](accessibility.md) has the rest |
| Memory and speed budgets in CI | 4 | Partly: memory is measured, with no limit |
| Process explorer and startup report | 4 | No |
| Issue reporter | 4 | No |
| Organisation policies | 5 | No |
| Intel Macs, Linux and Windows | 5 | No. The first release is for Apple silicon |
| Microsoft's telemetry, surveys and experiments | Out | Not wanted |

## Must-work extensions

Tried on 2026-12-31 with the packages from the real Open VSX, in BloodCode's window on Linux. None of it has been tried
on a Mac yet, and none with a real account. "Needs" is what the code still lacks. It is inferred where the text says so.

| Extension | Step | Status and what it needs |
| --- | --- | --- |
| Any colour theme | 3 | Works: Dracula and GitHub's themes, without an extension process |
| ESLint | 3 | Works: finds errors |
| Prettier | 3 | Works: formats on save |
| TypeScript and JavaScript | 3 | Works. VS Code's own extension comes with BloodCode, so there is nothing to install. The store's copy is old |
| React (JSX, TSX and a snippets extension) | 3 | Works, without an extension process |
| Python | 3 | Works with BasedPyright in place of Pylance, which is not in the store: it finds the interpreter and type errors. The test explorer is there and has not been tried with it |
| JavaScript and Python debuggers | 3 | Works: both stop at breakpoints and show variables |
| Claude Code | 2, 3 | Works as an agent, also with a real account on a Mac. Its extension opens in the terminal. Its own panel can be shown since HTML pages work, and has not been tried on a Mac |
| Copilot | 2, 3 | Not in the store. BloodCode uses its command line tool as an agent and its language server for suggestions |
| GitLens | 3 | Partly: it runs. Its commit graph is an HTML page, which the window can show now. Not tried on a Mac |
| GitHub Pull Requests | 3 | Partly: it runs as far as its sign-in. Review comments are there and have not been tried with it |
| AWS Toolkit | 3 | Partly: it runs as far as its sign-in. The rest is not tried |
| Docker | 3 | Partly: help for Dockerfiles works. Not tried with Docker running |
| Dev Containers | 3 | Not in the store. BloodCode's own support takes its place |
| Jupyter | 3 | Partly: `.ipynb` files open as cells, and a kernel from an extension runs them. Widgets, charts drawn by scripts and HTML tables do not show |

## What decides whether parity is possible

Four things carry most of the risk:

1. **Webviews.** Claude Code's panel, GitLens, GitHub Pull Requests, AWS and Jupyter all need them. A small
   extension's panel works in a test window on a Mac. None of theirs has been drawn there yet.
2. **Account sign-in.** GitHub and AWS need it. It works with a stand-in server. Neither real service has been tried.
3. **Dev containers without Microsoft's extension.** BloodCode's own support works in tests on Linux, with Docker.
   It was tried on a Mac with Apple's `container`, and not with Docker there.
4. **Notebooks.** Cells run and show simple results. Results that bring their own HTML and scripts are still to be built.
