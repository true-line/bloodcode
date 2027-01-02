# Accessibility and languages

Both belong to every feature. This page says what there is, and what a change has to do.

## What a change has to do

1. Whatever can be clicked also works from the keyboard. Icons and rows have `v.describe_label` with what they are and their
   state, such as "a.ts, not saved". Drawn parts inside them are `v.decorative()`.
2. Colour never says something alone. A word, a letter or a shape says it too, and is in the label.
3. Nothing pulses, slides or fades when `a.is_calm()`. What only shows, such as a warning at the edge, is also said with
   `a.announce(text)`.
4. Text has a contrast of at least 4.5 to 1, and icons and edges that matter 3 to 1. Colours come from the skin.
5. Text that is shown goes through the table: `a.t("Close")`, `phrase(a.t("Ln {0}, Col {1}"), [...])` or
   `a.many(n, "1 file", "{0} files")`. It is a whole sentence, never put together from pieces.
6. Ids of commands, JSON, and what agents and extensions read stay English.
7. Words have no fixed width, and a `str` is never cut by bytes or measured by `len`.
8. A new panel or list has a case in `tests/window.py` with the step `tree:`, which prints what a screen reader finds.

## Screen readers

- A file is one text field, and not a field for each word. With a screen reader on, it has the page of lines with the caret
  (`editor.accessibilityPageSize`, 500), and without one only what is on screen.
- `ui` gives VoiceOver names, kinds and focus. `native/spoken_mac.m` adds reading by line and by part, the place of the caret,
  and moving the selection.
- A list that gets the keyboard has a name of its own beside its keys. Without one VoiceOver reads all its rows. The chosen row is
  said after that. The next ones are said at once, but under a field they wait, or the sound of the key would cut them off.
- `tests/mac_senses.py` turns VoiceOver, less motion, more contrast and the light look on for a whole Mac in CI, and prints what
  VoiceOver says at each step.
- A suggestion in grey is said when it comes, unless `editor.screenReaderAnnounceInlineSuggestion` is off.
- The line that is chosen in quick open, in a list, among suggestions or among files is said when it changes. So are messages.
- With a screen reader on, the terminal is one text too, with the lines on screen and the cursor. What a program prints is said
  once it is quiet, up to 20 lines. See `app/spoken_terminal.blood`.
- `editor.accessibilitySupport` and `workbench.reduceMotion` are `auto`, `on` or `off`. With `auto` the Mac's own settings
  count, also when they change.

## Accessibility help and accessible view

- Option-F1 opens the help: what the part with the keyboard can do, with the shortcuts as they are set now. Option-F2 opens the
  view: a text to go through with the arrow keys, such as an answer of the agent, what the terminal printed, a suggestion in
  grey, a problem at the caret, or a message. Option-] and Option-[ go to the next one and the one before. Both can be searched
  and copied from, and never change anything. Escape closes them, and the keyboard goes back to where it was.
- Shift-Command-O in an answer lists its headings and its pieces of code, and goes to the one that is chosen.
- In what the terminal printed, Option-Up and Option-Down go from command to command and say how each ended. Shift-Command-O
  lists them. The shell's marks say where they are (`app/commands_read.blood`).
- Hints tell people with a screen reader about the view and the help: after a message, a card and a suggestion in grey, and in the
  names of the terminal and the prompt. `accessibility.verbosity.*` turns each off (`app/told_ways.blood`).
- Command-K Command-I shows the card about the code at the caret and says it. The same keys again open it in the view.
- A new panel adds its lines to `App.help_for` and its text to `App.view_for`, both in `app/reader.blood`. A line about a command
  that does not exist is left out.
- "Accessibility: Announce Cursor Position" says the line and the column.

## Sounds and announcements

- `app/signals.blood` has VS Code's sounds and announcements for what this editor does, such as an error on the caret's line, a
  command that failed, a task that ended or a card that waits. A new feature with such a moment calls `a.signal("key")`.
- `accessibility.signals.*` sets the sound and the announcement of each. With `auto` they are there when a screen reader is on.
  "Help: List Signal Sounds" and "Help: List Signal Announcements" play them and turn them on and off.
- The sounds are made from notes in the code, so there are no sound files. Only the Mac plays them.

## The keyboard

- Tab writes a tab in the text. Control-Shift-M, or `editor.tabFocusMode`, makes it go to the next control, in the terminal too,
  and the bar at the bottom says so. Shift-Tab goes back.
- What has the keyboard gets a line around it, in the theme's `focusBorder`, or in the colour of the text where that is fainter
  than 3 to 1. `app/rings.blood` draws it for every button and field, so a new one needs nothing. The text, the terminal, the
  files and the prompt show it with a caret or a lit row.

- The line between two panels moves with the arrow keys, and five times as far with Shift. On the bar of a panel and on the
  activity bar they move it to that side of the window. "View: Increase Current View Size" and the five commands beside it do
  the same from the palette, 60 points at a time.

## Right-to-left text

- Hebrew and Arabic show in the right order, and the caret, what is chosen and a click find their letter there. As in VS Code, a
  line goes from left to right and each part with a colour of its own is turned by itself, so the code around a string stays
  in its order. `textview/turned.blood` has the rules.
- Columns in `textview` are those of the line. Before something is drawn or a click is looked up, they go through `spread`,
  `edge_at` or `under`, and a new mark in the text goes through `blocks`.
- Lines over 10,000 bytes are not turned. The window itself stays from left to right, as in VS Code.

## High contrast

- VS Code's two high contrast themes come with the extensions. With "Increase contrast" or "Invert colours" on the Mac one of
  them is on, light or dark as the Mac is, unless `window.autoDetectHighContrast` is `false`. `workbench.preferredHighContrastColorTheme` and
  `workbench.preferredHighContrastLightColorTheme` name others, and the list of themes changes the one that counts at the moment.
- `window.autoDetectColorScheme` goes by light or dark without high contrast, with `workbench.preferredDarkColorTheme` and
  `workbench.preferredLightColorTheme`.
- There is often no ground behind what is chosen, only a line around it. So a style for something chosen goes through
  `outlined(skin, ...)`, and one for a button through `framed(skin, ...)`. `skin.edge` is a strong colour there and no ground.

## Colour

- Colour never says something alone. Problems and messages have a sign for each grade (`Grade.sign`), a comparison has `+` and
  `-`, and lines that changed have a striped mark, all as in VS Code.
- With "Differentiate without colour" on the Mac (`Look.shapes`), the line under an error stays wavy, a warning's is straight
  and double, and the others' has gaps. `--again shapes:` shows it.

## Languages

- English is in the code, where it is used, and a text without a translation shows in English. See `app/words.blood`.
- Translations come from VS Code's language packs on Open VSX. "Preferences: Configure Display Language" lists those that are
  installed and looks for more. The window changes at once.
- `tools/vscode/words.py` writes `app/pack_words.blood`, which says where a pack has our texts.
- The texts for Git are in the pack's file for VS Code's own extension `vscode.git`.
- A pack can have texts of BloodCode's own in a file with the id `bloodcode`, with all forms of a plural.
- Packs come from any installed extension. So what asks for a right never uses the table: the cards that ask whether an agent
  may do something, and the questions about trusting a folder, installing, and opening a page.
- `textview` has no table. Its texts are in `TEXT_WORDS`, and `App.give_words` gives it their translations.
- Extensions get the language too. Their names, commands and settings come from the pack where it has a file for them, and
  else from their own `package.nls.<language>.json`; what their programs say comes from the pack or from their own
  `bundle.l10n.<language>.json`. See `exthub/words.blood`. Their process starts again when the language changes, as it does
  when one is installed.
- The language `qps-ploc`, through the command's argument, shows every text of the table in brackets and longer. What has no
  brackets is not in the table yet.

## Not done yet

- What Git itself prints stays English, and so do a few reasons for a failure that come from deep in the code.
- Right-to-left text in the terminal stands in the order in which the program wrote it, as in VS Code. In a long line that is scrolled sideways, a comparison can have a
  word of it in the wrong place.
- Sounds for what does not exist here yet, such as notebooks and dictation.
- The hints that tell of the accessible view, and going from command to command in the terminal's text.
- With some themes the edge of an input field is fainter than 3 to 1, as it is in VS Code. In ours it is not.
- Chosen text in the terminal keeps its colour in high contrast, on a softer ground than VS Code's.
