# Menus

Every item of VS Code 1.152's menu bar (commit 2b340e8), compared on 2026-12-31 with BloodCode's commands at 903c78a.
The items were read from the `MenuRegistry` entries and `registerAction2` calls in its source. Of 195 items with a command,
45 had the same command in BloodCode. At 07b7a6e it was about 65 of 198, counted again with the same script. Some others
work under another name, which the last section lists.

The menu bar shows a row as soon as its command exists (`app/menus.blood`). So an item below needs a command first.
**Bold** ones matter most in daily use. Keys are VS Code's for the Mac. Paths are under `src/vs/workbench/` unless they
start with `editor/`.

## View > Appearance

`browser/actions/layoutActions.ts`

| Item | Command | Keys |
| --- | --- | --- |
| **Full Screen** | `workbench.action.toggleFullScreen` | Control-Command-F |
| **Zen Mode** | `workbench.action.toggleZenMode`, settings `zenMode.*` | Command-K Z, and Escape twice ends it |
| Centered Layout | `workbench.action.toggleCenteredLayout` | |
| **Activity Bar Position** | `workbench.activityBar.location`: `default`, `top`, `bottom`, `hidden` | |
| **Move Side Bar Right or Left** | `workbench.action.toggleSidebarPosition` | |
| Status Bar | `workbench.action.toggleStatusbarVisibility` | |
| Editor Area | `workbench.action.toggleEditorVisibility` | |
| Panel Position, Align Panel | `workbench.action.positionPanel...`, `workbench.action.alignPanel...` | |
| Tab Bar: several, one or none | `workbench.editor.showTabs` | |
| Editor Actions Position | `workbench.editor.editorActionsLocation` | |

BloodCode's activity bar is meant to go to any edge of the window, or against one panel. That is more than VS Code's four
places.

## View > Editor Layout

`browser/parts/editor/editorActions.ts`

| Item | Command | Keys |
| --- | --- | --- |
| **Split Up, Down, Left, Right** | `workbench.action.splitEditorUp` and so on | Command-K Command-Backslash splits across the usual direction |
| Split in Group, Join in Group | `workbench.action.splitEditorInGroup`, `joinEditorInGroup` | Command-K Shift-Command-Backslash |
| Copy Editor into New Window | `workbench.action.copyEditorToNewWindow` | Command-K O |
| **Single** | `workbench.action.editorLayoutSingle` | |
| **Two Columns, Three Columns** | `editorLayoutTwoColumns`, `editorLayoutThreeColumns` | |
| **Two Rows, Three Rows** | `editorLayoutTwoRows`, `editorLayoutThreeRows` | |
| **Grid (2x2)** | `editorLayoutTwoByTwoGrid`: two columns with two groups each | |
| Two Rows Right | `editorLayoutTwoRowsRight`: one group, and two above each other at its right | |
| Two Columns Bottom | `editorLayoutTwoColumnsBottom`: one group, and two beside each other below it | |
| **Flip Layout** | `workbench.action.toggleEditorGroupLayout` | Option-Command-0 |

Splits and layouts need one file to show in two groups, which BloodCode can't do yet.

## File

| Item | Command | Keys |
| --- | --- | --- |
| **New Window** | `workbench.action.newWindow` | Shift-Command-N |
| New Window with Profile | comes with profiles | |
| New File... | `welcome.showNewFileEntries` | Control-Option-Command-N |
| **Open Recent** | `workbench.action.openRecent`, `workbench.action.clearRecentFiles` | Control-R |
| Open Workspace from File, Add Folder, Save As, Duplicate | `workbench.action.openWorkspace`, `addRootFolder`, `workbench.action.saveWorkspaceAs`, `workbench.action.duplicateWorkspaceInNewWindow` | |
| **Save All** | `saveAll` | Option-Command-S |
| **Auto Save** | `workbench.action.toggleAutoSave` | |
| **Revert File** | `workbench.action.files.revert` | |
| Close Folder | `workbench.action.closeFolder` | Command-K F |
| Close Remote Connection | `workbench.action.remote.close`, comes with remote work | |
| Share > Export Profile | `workbench.profiles.actions.exportProfile`, comes with profiles | |

## Edit and Selection

| Item | Command | Keys |
| --- | --- | --- |
| **Replace in Files** | `workbench.action.replaceInFiles` | Shift-Command-H |
| Emmet: Expand Abbreviation | `editor.emmet.action.expandAbbreviation` | Tab |
| Copy As | a submenu that extensions and the editor fill | |
| Duplicate Selection | `editor.action.duplicateSelection` | |
| Add Previous Occurrence | `editor.action.addSelectionToPreviousFindMatch` | |
| Column Selection Mode | `editor.action.toggleColumnSelection` | |
| Command-click or Option-click for several cursors | `workbench.action.toggleMultiCursorModifier`, setting `editor.multiCursorModifier` | |

## View

| Item | Command | Keys |
| --- | --- | --- |
| Open View... | `workbench.action.openView` | |
| Browser | the built-in browser, not started | |

## Go

| Item | Command | Keys |
| --- | --- | --- |
| **Back, Forward** | `workbench.action.navigateBack`, `navigateForward` | Control-Minus, Control-Shift-Minus |
| **Last Edit Location** | `workbench.action.navigateToLastEditLocation` | Command-K Command-Q |
| **Go to Symbol in Workspace** | `workbench.action.showAllSymbols` | Command-T |
| **Implementations** | `editor.action.goToImplementation` | Command-F12 |
| Type Definition, Declaration | `editor.action.goToTypeDefinition`, `editor.action.revealDeclaration` | |
| **Next, Previous Problem** through all files | `editor.action.marker.nextInFiles`, `prevInFiles` | F8, Shift-F8 |
| Next, Previous Change, with the change shown in the text | `editor.action.dirtydiff.next`, `previous` | Option-F3, Shift-Option-F3 |
| Switch Editor: used, in the group, used in the group | `workbench.action.openNextRecentlyUsedEditor`, `nextEditorInGroup` and so on | Command-K Option-Command-Right or Left goes within the group |
| Switch Group: left, right, above, below | `workbench.action.focusLeftGroup` and so on | Command-K Command-arrow |
| Switch Group: 5 and up, next, previous | `workbench.action.focusFifthEditorGroup`, `focusNextGroup` and so on | Command-5 to Command-8 |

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
- Next and Previous Change go to the change with Option-F5, without showing the old text in the file.
- Next and Previous Problem have commands, with Option-F8 and Shift-Option-F8.
