# Menus

Every item of VS Code 1.152's menu bar (commit 2b340e8), compared on 2026-12-31 with BloodCode's commands at 903c78a.
The items were read from the `MenuRegistry` entries and `registerAction2` calls in its source. Of 195 items with a command,
45 had the same command in BloodCode. On 2027-01-01 it was 112 of 202, counted by a script that looks for each command's
name in the code. Some others work under another name, which the last section lists.

The menu bar shows a row as soon as its command exists (`app/menus.blood`). So an item below needs a command first.
**Bold** ones matter most in daily use. Keys are VS Code's for the Mac. Paths are under `src/vs/workbench/` unless they
start with `editor/`.

## View

| Item | Command | Keys |
| --- | --- | --- |
| **Full Screen** | `workbench.action.toggleFullScreen` | Control-Command-F |
| Editor Area | `workbench.action.toggleEditorVisibility` | |
| Split in Group, Join in Group | `workbench.action.splitEditorInGroup`, `joinEditorInGroup` | Command-K Shift-Command-Backslash, which also splits a cell of a notebook, so it needs a condition |
| Copy Editor into New Window | `workbench.action.copyEditorToNewWindow` | Command-K O |
| Open View... | `workbench.action.openView` | |
| Browser | the built-in browser, not started | |

The rest of View > Appearance and View > Editor Layout is there: `app/frame.blood`, `app/grids.blood` and `app/strip.blood`.
The activity bar can also go to any edge of the window or against one panel. That is more than VS Code's four places.

## File

| Item | Command | Keys |
| --- | --- | --- |
| New Window with Profile | comes with profiles | |
| New File... | `welcome.showNewFileEntries` | Control-Option-Command-N |
| Open Workspace from File, Add Folder, Save As, Duplicate | `workbench.action.openWorkspace`, `addRootFolder`, `workbench.action.saveWorkspaceAs`, `workbench.action.duplicateWorkspaceInNewWindow` | |
| Close Remote Connection | `workbench.action.remote.close`, comes with remote work | |
| Share > Export Profile | `workbench.profiles.actions.exportProfile`, comes with profiles | |

## Edit and Selection

| Item | Command | Keys |
| --- | --- | --- |
| Emmet: Expand Abbreviation | `editor.emmet.action.expandAbbreviation` | Tab |
| Copy As | a submenu that extensions and the editor fill | |
| Column Selection Mode | `editor.action.toggleColumnSelection` | |
| Command-click or Option-click for several cursors | `workbench.action.toggleMultiCursorModifier`, setting `editor.multiCursorModifier` | |

## Go

| Item | Command | Keys |
| --- | --- | --- |
| **Go to Symbol in Workspace** | `workbench.action.showAllSymbols` | Command-T |
| **Implementations** | `editor.action.goToImplementation` | Command-F12 |
| Type Definition, Declaration | `editor.action.goToTypeDefinition`, `editor.action.revealDeclaration` | |
| Switch Editor: used, in the group, used in the group | `workbench.action.openNextRecentlyUsedEditor`, `nextEditorInGroup` and so on | Command-K Option-Command-Right or Left goes within the group |
| Switch Group: 5 and up | `workbench.action.focusFifthEditorGroup` and so on | Command-5 to Command-8 |

## Run

Starting, stepping and stopping work. These are missing, in `contrib/debug/browser/`:

- **Conditions, log points** and editing a breakpoint: `editor.debug.action.conditionalBreakpoint`, `addLogPoint` and
  `editBreakpoint`.
- Enable, disable and remove all breakpoints: `workbench.debug.viewlet.action.enableAllBreakpoints` and so on.
- Breakpoints inside a line (Shift-F9), on a function, on data (also at an address), and those that wait for another
  breakpoint.
- Add Configuration, Install Additional Debuggers, and `workbench.action.debug.continue` as a command of its own (F5).

## Terminal

**Split** (`workbench.action.terminal.split`, Command-Backslash in the terminal), Run Active File
(`workbench.action.terminal.runActiveFile`) and Run Selected Text (`runSelectedText`) are missing. Of the tasks,
`workbench.action.tasks.restartTask` and `configureDefaultBuildTask` are, in `contrib/tasks/browser/task.contribution.ts`.

## Settings, and the application menu

| Item | Command |
| --- | --- |
| **Keyboard Shortcuts**, as a page | `workbench.action.openGlobalKeybindings` (Command-K Command-S). Those keys open the file for now |
| Snippets of one's own | `workbench.action.openSnippets` |
| User tasks | `workbench.action.tasks.openUserTasks` |
| The profile editor (`workbench.profiles.actions.manageProfiles`), and Backup and Sync | step 5 |
| About | `workbench.action.showAboutDialog` |

## Help

Wanted, with BloodCode's own content: Welcome and walkthroughs (`workbench.action.openWalkthrough`), Documentation,
Release Notes (`update.showCurrentReleaseNotes`), Keyboard Shortcuts Reference, accessibility help, Report Issue and
View License.

## Left out

Decided on 2026-12-31. Everything else in this list stays in scope.

| Item | Why |
| --- | --- |
| Video Tutorials, Tips and Tricks, YouTube, Ask @vscode, Search Feature Requests, Privacy Statement | They open Microsoft's own pages about VS Code. BloodCode's documentation and issues would take their place |
| Editor Playground | A tour of the editor that few open twice. A welcome page covers it |
| Toggle Developer Tools | They look inside VS Code's own browser window, which BloodCode does not have. Tools for the pages of extensions stay useful |
| Menu Bar and Custom Title Bar switches | For Windows and Linux. A Mac always has its menu bar |
| Online Services Settings | A filter for the settings of Microsoft's services |

Process Explorer stays: BloodCode starts processes too, for extensions, agents and terminals.

## Works under another name

- Open File and Open Folder are one command, `workbench.action.files.openFileFolder` (Command-O).
- Undo, redo, cut, copy, paste and select all work with their keys, but have no command. So `keybindings.json` can't move
  them, and a menu can't show them yet.
- Quit works with Command-Q, and `workbench.action.closeWindow` closes the window.
- Next and Previous Problem have commands, with Option-F8 and Shift-Option-F8.
