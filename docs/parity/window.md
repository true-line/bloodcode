# Window, files, search, terminal and Git

Compared with VS Code 1.152 (commit 2b340e8) on 2026-12-31, when BloodCode was at 0a9735f. Each part is in
order of daily use. Paths are under VS Code's `src/vs/`. This comes from reading both sources, except where
it says "tried". A pull request that closes a gap takes it off the list.

## Differences to know

- **Control-Tab** goes back through the tabs in the order they were used, without VS Code's list of them.
- **Search with a pattern:** inside `[...]`, `\D`, `\W` and `\S` go to Git unchanged, because Git has no way to write
  them there. Git then looks for something else than VS Code does.

## Terminal

Moving, deleting, clearing, selecting, copying, finding, scrolling, splitting, and going to the previous or next command
work with VS Code's keys and command names. `app/splits.blood` has the splits and `app/shell_settings.blood` the settings:
profiles, `env`, `cwd`, `splitCwd`, `scrollback`, the cursor, the line height, the contrast, `copyOnSelection`,
`rightClickBehavior`, `macOptionIsMeta`, `confirmOnExit`, `confirmOnKill` and `shellIntegration.enabled`. What starts a
program counts from a folder's own settings only when the folder is trusted.

Different from VS Code: a terminal keeps 10,000 lines where VS Code keeps 1000, `scrollback` and the profile count for new
terminals only, and the panes of a split are equally wide. "Terminal: Create New Terminal (With Profile)"
lists the profiles of extensions, too, but one of them can't be the default, and `source` is not read.

Next: terminals in tabs of the editor (`defaultLocation`), links to `path:line:column` (`terminalContrib/links/`, whose
tests list the formats), tabs named by their process, and sessions kept after a restart.

## Files

1. Choose several files, drag them in the list, and undo what was done to files:
   `workbench/contrib/files/browser/views/explorerViewer.ts` and `workbench/contrib/bulkEdit/browser/bulkFileEdits.ts`.
2. Notice changes on disk without being asked (`files.watcherExclude`).
3. `files.exclude` from the settings. Only VS Code's defaults are hidden now.
4. Colours for ignored files.
5. Pinned tabs.

## Quick open

Files are found and ordered as in `base/common/fuzzyScorer.ts`, recent ones first, and `name:12:3` and `:12` go to a
line. `@` lists the symbols of the open file. The palette follows
`platform/quickinput/browser/commandsQuickAccess.ts`. Still to do there: similar commands, `preserveInput`, and Clear
Command History.

## Search

1. VS Code stops at 20,000 results, and BloodCode at 2,000 lines.
2. The search editor (`contrib/searchEditor/browser/`).

## Git

1. Unstage selected lines in a comparison, not only whole changes (`git.unstageSelectedRanges`).
2. The history graph (`contrib/scm/browser/scmHistory*.ts`), and a card with the whole message at a line's blame.
3. The choices in `git.promptToSaveFilesBeforeCommit`. BloodCode always asks. Of those in `scm.diffDecorations`, "all"
   and "gutter" show the marks beside the text, and the others hide them.

## Window

Still to do:

1. The rest of the menus: see [the list of menus](menus.md).
2. A condition on a rule that takes a shortcut away is not looked at.
3. Notifications: progress in a message, Do Not Disturb for one extension, and the setting for the corner. The time of
   a message goes on while the window is in the background or the pointer is on it, and in VS Code it waits:
   `workbench/browser/parts/notifications/notificationsToasts.ts`.
4. `"last"` for `breadcrumbs.symbolPath`. It shows all symbols for now.

Command-= and Command-Minus change the size of the text in files and terminals, but not that of the panels. Some palette names differ from VS Code's, such as
"Tab: Close" for "View: Close Editor".

A `when` that can't be read counts as no condition, so its shortcut always works: `keybindingIO.ts` and
`ContextKeyExpr.deserialize` in `src/vs/platform/contextkey/common/contextkey.ts`. `!a == 'b'` and `!!a` can't be
read, and `n>2` without spaces is a name.

## Minimap

`editor/browser/viewParts/minimap/`, with the settings in `EditorMinimap` in `editor/common/config/editorOptions.ts`.

| Setting | Default |
| --- | --- |
| `editor.minimap.enabled` | true |
| `editor.minimap.side` | right |
| `editor.minimap.size` | proportional. The others are `fill` and `fit` |
| `editor.minimap.autohide` | none. The others are `mouseover` and `scroll` |
| `editor.minimap.showSlider` | mouseover |
| `editor.minimap.renderCharacters` | true |
| `editor.minimap.maxColumn` | 120 |
| `editor.minimap.scale` | 1 |
| `editor.minimap.showRegionSectionHeaders`, `showMarkSectionHeaders` | true |

BloodCode has `enabled`, `maxColumn`, `renderCharacters` and `showSlider`. The others are missing. Headings come from
`#region` and `MARK:` comments (`editor/contrib/sectionHeaders/`).
