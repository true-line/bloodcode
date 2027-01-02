# Extensions

BloodCode runs VS Code's extensions, and gets them from [Open VSX](https://open-vsx.org/). [The parity list](parity.md#extensions)
says what works.

## The Extensions view

It opens from the icon in the activity bar, with Shift-Command-X, or with "View: Show Extensions". Type to search what is
installed and what Open VSX has. Down and Up choose an extension, and Enter or a click opens its page. The three dots at its end,
or a click with the right button, list what can be done with it: install, update, turn off, turn off in this folder,
install a certain version, or remove.
Under its name is who made it, since anybody can give any name.

These words show one part alone, and more words can follow them: `@updates`, `@installed`, `@enabled`, `@disabled`, `@builtin`
and `@restart`.

A `.vsix` file is installed when you open it.

Before the first extension of a publisher is installed from the store, BloodCode asks whether you trust them, and says whether Open
VSX has verified that the publisher's name is theirs. It asks the same about publishers of extensions that come along. Those of
extensions that you already have from the store count as trusted.

"Install" installs the version that its page or the list shows. If the store no longer has that one, BloodCode asks about the version
that it has now. It also asks before an update brings along an extension that you don't have, with its name and version.

## Choosing a version

"Install Specific Version..." lists all versions that run here, with their dates. It also has the previews, which extensions call
pre-releases. The newest version, and the newest preview, go on with updates, and after a preview those can be previews, too. Any
other version stays until you choose its update or turn on "Auto Update" in the same list. "Update All" leaves it alone.

## The page of an extension

It has buttons for the same things, and three parts: the description, what the extension adds to the editor, such as commands,
settings and themes, and what changed in each version. Up, Down, Page Up, Page Down, Home and End scroll, and Left and Right go to
the next part. Back and Forward, and "Reopen Closed Editor", bring a page back.

For an extension that is not installed, these texts come from Open VSX when the page opens. Pictures are not loaded, because that
would tell their servers that you look. In their place is a link, and before a link opens you see where it goes. Texts of more
than 200 KB end with "[...]".

## Updates

BloodCode looks for newer versions some seconds after a window opens and then every 12 hours, and a number at the icon says how
many updates wait for you, and how many extensions wait for a restart. "Extensions: Check for Extension Updates" looks at once, and "Extensions: Update All Extensions" installs those of
extensions that came from the store. You get the version that you saw, or none.
To look, it sends the names of your installed extensions to Open VSX, each in a request of its own. An answer about another
extension counts as none, and a package with another name or version than the store said is not installed.

An update comes by itself when all of this is so:

- It was in the store for 12 hours.
- The extension is turned on, and was installed from the store. An extension from a file of your own is not replaced by one that
  only has the same name there. To move it to the store's version, choose
  "Replace with ... from Open VSX" in its list.
- You didn't choose an older version, or turn off "Auto Update" for it.
- It brings no code to an extension that had none, such as a theme, and no other extensions.

Otherwise the update waits in the view. BloodCode did not always note where an extension came from. For those from that time
"Update All" asks you once, and with a yes their updates come like the others.

Extensions that run go on in their older version after an update. They change when you choose "Restart Extensions", when they
rest because nothing needs them, or with the next window. "Developer: Restart Extension Host" starts them again at any time.
The folder of an older version is deleted a week after the last window stopped using it. A window whose extensions rest also takes
in what another window installed, updated or removed.

| Setting | Usual | What it does |
| --- | --- | --- |
| `extensions.autoCheckUpdates` | `true` | Looks for updates by itself |
| `extensions.autoUpdate` | `"on"` | Installs them by itself. `"off"` only shows them |
| `extensions.autoUpdateDelay` | `12` | How many hours an update has to be in the store before that |

They count only in your own settings, not in those of a folder, and in every profile.

Extensions in a dev container come from its configuration and are not updated.

## What extensions do in the window

- **Before a save** an extension can change the file, such as EditorConfig. The file is written once all are done, and
  after 1.75 seconds at the latest, as in VS Code. Extensions are not asked before the debugger, a task or a commit saves files, and
  not for notebooks.
- **Indenting and line ends** that an extension sets for a file count for that file, over your settings. Its character set can't be changed.
- **Commands.** An extension on this computer runs nearly every command of the window under VS Code's name. What gives a right or answers
  a question stays yours. "Developer: Reload Window" restarts the extensions, and the window stays as it is.
- **Terminals.** An extension can draw a terminal itself, without a program in it, and hears what you type there. It can bring
  terminal profiles, which "Terminal: Create New Terminal (With Profile)" lists. A task that an extension runs itself shows what
  it does in such a terminal. These terminals end when the extensions stop.
- **Fixes in the terminal.** When a command ends, a lamp beside the prompt offers what can be done: a mistyped Git command, a
  first push, a busy port, and what extensions bring, such as npm's "Did you mean". Command-period lists the fixes. One that
  ends another program is only typed, and you press Return. This needs the marks of our shell, so zsh or bzsh.
- **Links in the terminal.** Command-click opens web addresses, after a question, and files, also at a line, as in
  `src/a.ts:12:5`. Extensions can add links of their own, which are underlined under the mouse. "Terminal: Open Detected
  Link..." lists the addresses and files on the screen, without those of extensions. Folders and names without a path or a known
  ending are no links.
- **Editors.** An extension can show a file with a page of its own, such as a table for a CSV file. You save, undo and go back to the
  file on disk as with any other. "View: Reopen Editor With..." lists the editors a file can have, and "Reopen Editor with Text
  Editor" shows its text. To choose for every file of a kind, name the editor in the settings, where `default` is the one for text:
  `"workbench.editorAssociations": { "*.csv": "default" }`. Some of these editors keep the file to themselves instead of showing its
  text. Save those before you restart the extensions: what wasn't saved is lost if the extensions stop.
- **In a dev container** an extension runs only commands that show something or change the text in front. It can't open another folder,
  install extensions, run tasks or reach files outside the container.

A shortcut can run several commands with `runCommands`, as in VS Code:

```json
{ "key": "cmd+k cmd+d", "command": "runCommands", "args": { "commands": ["editor.action.copyLinesDownAction", "cursorUp"] } }
```

## Beside the agent

Some extensions, such as Codex and Claude Code, want their chat on the right, in what VS Code calls the secondary side bar. Here that
is the agent's panel. It then has a row at its top with our agent and each such extension, and a click changes between them. When an
agent asks for something while an extension is in front, its button in the row says so, and your answer counts only once you see the
question.

To put an extension's views on the other side, drag its name from the row or its icon from the strip, use "View: Move View", or
choose it under the dots beside the title. BloodCode keeps the place. "View: Reset View Locations" puts all back.

## What extensions say about a file's language

When an extension has something to say about the language of a file, such as the TypeScript version or a missing schema, the status bar
shows `{ }` beside the language. It is `{!}` for a warning or an error and `{…}` while the extension works. A click, or "Editor: Show
Language Status", lists it all, and Enter does what an entry offers. Pinning one entry to the status bar is missing.

An agent reads the same as `languageStatus` and opens the list with `bloodcode.languageStatus.show`.

## What extensions draw into the text

Extensions such as GitLens can mark places in the text, colour them, and write words beside them that are not in the file. Pointing at
such a place, or Cmd+K Cmd+I there, shows what the extension says about it. Their colours follow your theme. Missing are their
pictures beside the line numbers, their marks at the scroll bar, and letters of another font or weight.

Where an extension knows the colours in a file, as in CSS, each has a small square in front, also one with a name such as `red`. Changing
a colour there with a colour picker is missing.

An agent reads the words in the text with the buttons above lines, as `lenses`.

## Tabs

Extensions know your tabs and groups and can close them. A tab with unsaved changes asks you first, as when you close it yourself, and
the extension hears what you chose. It doesn't hear of a tab whose file it can't reach.

## Output

"Output" in the panel below (Cmd+Shift+U) shows what extensions write to their output channels and logs. "Extension Host" has the
errors that an extension didn't catch, and what it asked for that BloodCode doesn't have, with the extension's name. The logs are files beside your extensions, and
those of starts older than two weeks are deleted. VS Code's filter, log levels, and several logs in one view are missing.

## Agents

An agent sees which terminals extensions draw (`by_extension`), but can't start a task that an extension runs itself, because nobody can
say before what it does. It asks you before it opens a terminal with a profile.
It can read the fixes after the last command (`terminalFixes`) and show their list, but not take one.

An agent sees which editor shows a file (`editor` in the state of the window) and can choose another with
`workbench.action.reopenWithEditor` and `{"editor": "default"}`, but not while the file has unsaved changes that this would lose.

An agent can open the view and read what is installed and which updates there are (`extensions` in the state of the window). It
can ask to search, install, update, remove or restart extensions, and you see a card each time. Without a card it can show you the
page of an installed extension or of one that a search found, and read its text. With `publisher.name@1.2.3` it asks for one version.
Whether you trust a publisher is always your own answer.

An agent can show the views of an extension with `bloodcode.views.show`, and put them on the other side with
`bloodcode.layout.moveView`. It sees where each is, and not what a page says.

An agent can show you an output channel by its name, and reads the end of the text that is on screen. One in a container can't read it.
