# Window, files, search, terminal and Git

Compared with VS Code 1.152 (commit 2b340e8) on 2026-12-31, when BloodCode was at 0a9735f. Each part is in
order of daily use. Paths are under VS Code's `src/vs/`. This comes from reading both sources, except where
it says "tried". A pull request that closes a gap takes it off the list.

## Wrong today

1. **Search with a pattern: `\d` finds nothing.** `Find.command` passes `-E` to `git grep`. Tried on Linux:
   `-E '\d+'` finds nothing in `abc123`, and `-P` finds it. Not tried on a Mac. Git can be built without
   `-P`, so check for it, or turn `\d`, `\D`, `\s` and `\S` into bracket classes. Replace uses Blood's
   `regex`, so the two can disagree.
2. **Control-Tab** goes to the most recently used editor in VS Code
   (`workbench.action.quickOpenPreviousRecentlyUsedEditorInGroup`), not to the next tab.
3. **Closing a tab** shows the most recently used one (`workbench.editor.focusRecentEditorAfterClose`, true).
   BloodCode shows the neighbour.
4. **A new tab** opens to the right of the current one (`workbench.editor.openPositioning`, "right").
   BloodCode puts it at the end.
5. **Pasting several lines in the terminal** always asks. VS Code does not ask when the shell takes bracketed
   paste (`terminal.integrated.enableMultiLinePasteWarning`, "auto"):
   `workbench/contrib/terminalContrib/clipboard/browser/terminalClipboard.ts`. Keep the question for control
   characters and an end-of-paste mark inside the text.
6. **Quick open with a space**, such as "app tabs", finds only paths with that space. VS Code matches each
   word by itself.

## Terminal

Of the Command keys, only C and V work. VS Code has:

| Keys | What |
| --- | --- |
| Command-Left, Command-Right | sends `\x01`, `\x05` |
| Command-Backspace | sends `\x15` |
| Option-Left, Option-Right | sends `\x1bb`, `\x1bf` |
| Option-Backspace, Option-Delete | sends `\x17`, `\x1bd` |
| Command-K | clears |
| Command-F, Command-G, Command-Shift-G | finds. Blood's terminal pane already has a find box |
| Command-A | selects all |
| Command-Up, Command-Down | previous and next command, from the marks BloodCode already keeps |
| Command-Home, Command-End, Page Up, Page Down | scrolls |
| Command-Backslash | splits |

The sequences are in `workbench/contrib/terminalContrib/sendSequence/browser/terminal.sendSequence.contribution.ts`.
After these: links to `path:line:column` (`terminalContrib/links/`, whose tests list the formats), tabs named by
their process, `terminal.integrated.scrollback` (1000), profiles, and sessions kept after a restart.

## Files

1. New file, new folder, rename, duplicate, copy path, reveal in Finder, and delete to the Trash after a
   question: `workbench/contrib/files/browser/fileActions.ts`. Return renames, Command-Backspace deletes.
2. Show the open file in the tree (`explorer.autoReveal`).
3. `files.exclude` also hides .svn, .hg, .jj and Thumbs.db.
4. `file2` comes before `file10`: `compareFileNamesDefault` in `base/common/comparers.ts`.
5. Folders that hold only one folder share a row (`explorer.compactFolders`). Git colours and letters.
6. `files.autoSave` ("off", "afterDelay" with 1000 ms, "onFocusChange", "onWindowChange"),
   `files.trimTrailingWhitespace` and `files.insertFinalNewline`.
7. Unsaved text comes back after quitting, without a question (`files.hotExit`). BloodCode asks, and brings
   text back only after a crash.
8. A preview tab that the next single click replaces (`workbench.editor.enablePreview`), Command-N,
   Command-Shift-T, pinned tabs, and the open tabs brought back at the start.

## Quick open

`base/common/fuzzyScorer.ts`, with tests in `base/test/common/fuzzyScorer.test.ts`, and
`workbench/contrib/search/browser/anythingQuickAccess.ts`. Recent files come first. `name:12`, `name:12:3`
and `:12` go to a line. `@` lists symbols. The palette remembers the last commands.

## Search

1. Files to include and exclude, with `search.exclude` (node_modules, bower_components, `*.code-search`).
2. Replace one match or one file, with a preview (`search.useReplacePreview`).
3. Command-Shift-F takes the selected text. F4 and Shift-F4 go through the results. Files fold.
4. VS Code stops at 20,000 results, and BloodCode at 2,000 lines.

## Git

1. Discard a change, after a question. New files go to the Trash (`git.discardUntrackedChangesToTrash`).
2. Commit with nothing staged offers to stage everything (`git.suggestSmartCommit`).
3. Switch and make branches. Stash.
4. Stage or discard single changes (`git.stageSelectedRanges`, Command-K Command-Option-S).
5. Change marks beside the text (`scm.diffDecorations`), blame in the status bar, history graph.
6. Offer to save open files before a commit (`git.promptToSaveFilesBeforeCommit`, "always").

## Window

Status bar, notifications, `when`, two shortcuts in a row, breadcrumbs, menus, full screen, zoom with
Command-= and Command-Minus, and Command-J to hide the panel. Some palette names differ from VS Code's, such as
"Tab: Close" for "View: Close Editor".

A `when` that can't be read counts as no condition, so its shortcut always works: `keybindingIO.ts` and
`ContextKeyExpr.deserialize` in `src/vs/platform/contextkey/common/contextkey.ts`. `!a == 'b'` and `!!a` can't be
read, and `n>2` without spaces is a name.
