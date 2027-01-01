# Extensions

BloodCode runs VS Code's extensions, and gets them from [Open VSX](https://open-vsx.org/). [The parity list](parity.md#extensions)
says what works.

## The Extensions view

It opens from the icon in the activity bar, with Shift-Command-X, or with "View: Show Extensions". Type to search what is
installed and what Open VSX has. Down and Up choose an extension, and Enter or a click opens its page. The three dots at its end,
or a click with the right button, list what can be done with it: install, update, turn off, turn off in this folder, or remove.
Under its name is who made it, since anybody can give any name.

These words show one part alone, and more words can follow them: `@updates`, `@installed`, `@enabled`, `@disabled`, `@builtin`
and `@restart`.

A `.vsix` file is installed when you open it.

## The page of an extension

It has buttons for the same things, and three parts: the description, what the extension adds to the editor, such as commands,
settings and themes, and what changed in each version. Up, Down, Page Up, Page Down, Home and End scroll, and Left and Right go to
the next part. Back and Forward, and "Reopen Closed Editor", bring a page back.

For an extension that is not installed, these texts come from Open VSX when the page opens. Pictures are not loaded, because that
would tell their servers that you look. In their place is a link, and before a link opens you see where it goes. Texts of more
than 200 KB end with "[...]".

## Updates

BloodCode looks for newer versions some seconds after a window opens and then every 12 hours, and a number at the icon says how
many updates wait for you, and how many extensions wait for a restart. "Extensions: Check for Extension Updates" looks at once, and "Extensions: Update All Extensions" installs them.
To look, it sends the names of your installed extensions to Open VSX, each in a request of its own.

An update comes by itself when all of this is so:

- It was in the store for 12 hours.
- The extension is turned on, and was installed from the store. An extension from a file of your own is not replaced by one that
  only has the same name there. To move it to the store's version, choose the update yourself.
- It brings no code to an extension that had none, such as a theme, and no other extensions.

Otherwise the update waits in the view. One of an extension from before this version of BloodCode waits too, because it was not
noted then where it came from.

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

## Agents

An agent can open the view and read what is installed and which updates there are (`extensions` in the state of the window). It
can ask to search, install, update, remove or restart extensions, and you see a card each time. Without a card it can show you the
page of an installed extension or of one that a search found, and read its text.
