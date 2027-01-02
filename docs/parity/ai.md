# AI

What VS Code 1.152 (commit 2b340e8) does, in the order it matters here. Paths are under `src/vs/workbench/contrib/`
unless they start with `editor/` (under `src/vs/`) or `api/` (under `src/vs/workbench/`). This comes from reading the
source.

## 1. Keep or undo an agent's edits

`chat/browser/chatEditing/`: `chatEditingTextModelChangeService.ts`, `chatEditingModifiedDocumentEntry.ts`,
`chatEditingModifiedFileEntry.ts` and `chatEditingEditorActions.ts`. Tests:
`chat/test/browser/chatEditing/chatEditingService.test.ts`.

- The agent's edits go into the file, which is saved when the agent finishes it. Keep and Undo come after. Auto
  save is off for a file while edits arrive.
- VS Code holds a second text, the original, and shows how the two differ.
- Keeping one change copies it into the original. Undoing one copies the original back into the file. Neither does
  anything if a text changed since they were compared.
- Keeping a file saves it. Undoing a file saves it only if every edit was the agent's. If the person typed too, it
  stays unsaved.
- Undo on a file that the agent made deletes it. BloodCode should ask first when the person has typed in it.
- Typing outside the agent's changes goes into both texts, so Undo never takes it away. Typing inside a change is
  part of that change. Three tests cover this: "mirror typing outside -> accept", "mirror typing outside ->
  reject" and "NO mirror typing inside -> accept".
- `chat.editing.autoAcceptDelay` is 0, which means that VS Code waits for the person.
- BloodCode takes the original when it hears of an edit. An agent that asks nobody can be done by then, so BloodCode
  uses the text that Claude reports with a finished edit. Without one, the file is listed and can't be undone.
- Files that an agent's command in the terminal changes are listed with "by a command". Git compares the open folder
  before and after the command, with its notes in BloodCode's own folder, so this needs a repository and leaves out
  ignored files, submodules and changes that come with another branch. A command waits up to 2 seconds for the first
  note. What the person saves in BloodCode meanwhile stays theirs. Another program's changes in that time can't be told
  apart, so Undo asks first. Where the person saved on top of the command's change there is no Undo. A deleted file
  comes back without its permission to run. There is no Undo either for a file that Git stores converted (a filter such
  as Git LFS, `ident` or `working-tree-encoding`), or where a link has taken the place of a folder on the way to it.
  What a command does after its time limit is not listed.

| Command | Keys | Name |
| --- | --- | --- |
| `chatEditor.action.acceptHunk` | Command-Y | Keep this Change |
| `chatEditor.action.undoHunk` | Command-N, with the caret in a change | Undo this Change |
| `chatEditor.action.accept` | Command-Shift-Y | Keep Chat Edits in this File |
| `chatEditor.action.reject` | Command-Shift-N, in a file with edits | Undo Chat Edits in this File |
| `chatEditor.action.acceptAllEdits` | Command-Option-Y | Keep All Chat Edits |
| `chatEditing.acceptAllFiles` | Command-Return in the prompt | |
| `chatEditing.discardAllFiles` | Command-Backspace in an empty prompt | |
| `chatEditor.action.navigateNext` | Option-F5 | Go to Next Chat Edit |
| `chatEditor.action.navigatePrevious` | Option-Shift-F5 | Go to Previous Chat Edit |
| `chatEditor.action.toggleDiff` | Option-Shift-F7 | Toggle Diff Editor for Chat Edits |

After one change is settled, the next one is shown (`chat.editing.revealNextChangeOnResolve`). "Restore Checkpoint"
puts the files and the talk back to an earlier message, after a question: `chatEditingActions.ts`.

## 2. Terminal tools

`terminalContrib/chatAgentTools/browser/tools/`, with tests in `terminalContrib/chatAgentTools/test/browser/`.

- `run_in_terminal` takes a command, an explanation, a goal, a mode (`sync` or `async`) and a timeout in
  milliseconds. After the timeout the command keeps running, and the agent gets the terminal's id.
- `send_to_terminal` takes an id, a command and `waitForOutput`. It always adds Return. It gives back the last 20
  lines.
- `get_terminal_output` and `kill_terminal` take an id. Names and numbers are refused.
- The agent gets at most 20,000 characters, with the middle left out: `outputHelpers.ts`.
- Text sent to a terminal can run a command. In BloodCode it needs the same card, and a command allowed for the
  session does not allow the same text as input.
- VS Code runs a list of commands without asking (`chat.tools.terminal.autoApprove`). BloodCode does not.

## 3. The prompt

Command-Period picks the mode, Command-Option-Period the model, and Command-/ attaches something. Control-Command-I
opens the chat, Control-L starts a new one, and Control-Escape stops the answer.

In BloodCode, Command-/ in the prompt adds a file, as @ does.

### In the text

`contrib/inlineChat/browser/`: `inlineChatActions.ts` and `inlineChatController.ts`.

- Command-I (`inlineChat.start`) opens a prompt at the selection. With changes in the file that still wait, it adds the
  selection to the panel instead (`inlineChat.askInChat`).
- Return with nothing typed, or Command-Return, keeps the change. Escape stops a running answer. When there is none, it
  takes the change back and closes.
- Both decide only about what was asked in the prompt itself. Once the panel was asked something, or changed the file,
  Escape only closes, and the change waits in the panel's list.
- VS Code gives each such prompt a conversation of its own, and allows the agent's edits in that file without asking.
  BloodCode uses the conversation of the panel, and shows the same cards there as for any other prompt.
- "Fix with the agent" on the card of a problem, and `inlineChat.fixDiagnostics` for those at the selection, open the
  prompt and send at once. The setting of the same name turns both off. With changes that wait in the file, VS Code
  offers neither. In BloodCode the command then puts the problems with the panel's prompt, and does not send.
- A file with unsaved text is saved before the question goes, because the agent reads and writes what is on disk.

- Requests under VS Code's command ids: `github.copilot.chat.explain`, `.fix` and `.review` (with `.changes`,
  `.stagedChanges` and `.unstagedChanges`), `github.copilot.tests.fixTestFailure`,
  `github.copilot.terminal.explainTerminalLastCommand`, `github.copilot.git.generateCommitMessage` and
  `github.copilot.git.resolveMergeConflicts`. They work with any agent. Each puts a short prompt and what it is about into
  the conversation, where all of it can be read. With a draft in the prompt nothing is sent. A commit message goes to where
  commits are written, unless the person wrote there, and follows `github.copilot.chat.commitMessageGeneration.instructions`. Rules
  from the folder's own settings go along as a text of the repository, only when the folder is trusted, and only with files
  that are in it. Unlike in
  VS Code, a review is an answer in the conversation, without comments beside the text.

- A message that is sent during an answer goes when the answer ends. "Stop and send now"
  (`workbench.action.chat.steerWithMessage`) stops the answer for it, and `"chat.requestQueuing.defaultAction": "steer"` makes
  Enter do that. ACP can't hand a message to a running answer, so a command that runs in it is stopped, while VS Code lets the
  agent come to a pause first. That is why waiting is the default here. VS Code's Option-Enter for the other way starts a line here.

## 4. Inline suggestions

`editor/contrib/inlineCompletions/browser/model/`: `inlineCompletionsModel.ts`, `inlineCompletionsSource.ts` and
`computeGhostText.ts`, with tests in `editor/contrib/inlineCompletions/test/browser/`.

- VS Code asks 50 ms after typing, unless the provider sets a delay. An answer for an older text is dropped.
- `github.copilot.enable` turns them off for a language. They still come when asked for by hand, as in VS Code. Text, data
  and Markdown files are only sent when the person's own file names their language. A folder's settings can turn a
  language off and not on.
- Next edit suggestions: after each change, and when the caret goes to another line within ten seconds of one, Copilot is
  also asked what could change elsewhere in the file (`textDocument/copilotInlineEdit`). A card beside the place shows the
  lines as they would be, and what goes away is marked red. Tab goes there and Tab again makes the change, or one Tab does
  when the caret is at most a line away. In an empty line, or with lines selected, Tab still indents. Escape hides it, and
  that same change does not come back, nor does one that was undone. Grey text at the caret comes first. VS Code has more
  ways to draw it, asks with problems and for other files too, and moves a change along while the person types, where
  BloodCode asks again. `github.copilot.nextEditSuggestions.enabled` turns them off, a folder's settings too, and
  `editor.inlineSuggest.edits.showCollapsed` shows only the place until Tab goes there.
- Files with keys, such as `.env`, are never sent, also not through a link, as a copy such as `cert.pem.bak`, or after they
  got another name in BloodCode, which it remembers. This goes by the file's name, and by a line that begins a private
  key. A hard link, a file that another program renamed, and other keys inside code are not noticed.
- Tab accepts, Command-Right accepts a word, Escape hides, and Option-] and Option-[ go through the others. Those two
  work only while a suggestion shows, so that they stay free for other uses.
- Option-Backslash asks at once, when the keyboard is in the editor.
- The list of suggestions does not open by itself where grey text shows, and waits up to 750 ms to see whether some
  comes (`offWhenInlineCompletions`, the default of `editor.quickSuggestions`). It does open after a letter such as a
  dot. The row that the grey text goes on from is then chosen, and with another row chosen the grey text is hidden.
- With both on screen, Tab takes all of the grey text and Enter takes the row. VS Code gives Tab to the row, so there
  `console.l` needs Tab twice. As in VS Code, Tab takes a row that the person went to with the arrow keys, or in a
  list that they opened with its key. A row that would change nothing never keeps Tab from the grey text.
- Extensions suggest through `registerInlineCompletionItemProvider`. VS Code asks all of them at once and Copilot too. In
  BloodCode, Copilot goes alone where it is turned on.
- Copilot's suggestions come from its language server. It is started outside the open folder, because npx would run
  a package from that folder.

## 5. MCP servers

`mcp/common/mcpConfiguration.ts`, `mcp/common/mcpRegistry.ts` and `mcp/common/discovery/`.

- They come from `mcp.json` in the person's settings folder, `.vscode/mcp.json`, and `.mcp.json` at the top of the
  folder. BloodCode reads the same, with `~/.config/bloodcode/mcp.json` for the person's own. When two name a server,
  `.vscode/mcp.json` wins, then `.mcp.json`. Servers from extensions come last. It leaves out servers with a sandbox,
  and those in need of a variable that is not set.
- An `input` is asked for once its server is allowed. VS Code keeps the answer in its secret storage. BloodCode keeps
  it in memory, for that exact server, until another agent is chosen. An `input` of the type `command` is not run.
- The card has the `default` and the options that the file gives an input. VS Code fills a password with its `default`.
  BloodCode starts it empty, or a folder could send a text that shows only as dots.
- A local server has a command, args, cwd, env and envFile. A remote one has a url.
- Starting a folder's server runs a command from that folder. VS Code asks whether the folder is trusted, and asks
  again when a server in `.vscode/mcp.json` changes. BloodCode shows a card with the whole command,
  in a trusted folder too, and asks again when it changes.
- A tool can bring a page of its own (MCP Apps). The agent talks to the server, so
  BloodCode starts each server through `bloodcode --app-server`, which reads along and fetches the page. It runs in a
  frame without an origin, and reaches only the addresses that its server names. A tool that the page wants waits for a
  card, a link asks first, so does a file that it saves into Downloads, and words for the agent go into the prompt when it is empty and nobody types there.
  VS Code asks nothing here. The card can allow that one tool of that server for the session, or a page that
  refreshes itself could not be used. What a page has for the agent's context is a line above the prompt with a
  button, and goes along only after a click.
- `bloodcode.agent.neverAsk` is one switch for all of these cards, for every agent, as VS Code has
  `chat.tools.global.autoApprove`. Only the person's own settings count, and the status bar says that it is on. Two
  cards stay: a tool server that the open folder brings, and an agent that is not downloaded yet. A change of the
  setting from outside the window counts from the next start, because an agent can write files. A notice says what
  went through, and `bloodcode.agent.silent` turns those notices off. The chat keeps its record either way.

## 6. Chat and models for extensions

`api/common/extHostChatAgents2.ts`, `extHostLanguageModels.ts`, `extHostLanguageModelTools.ts` and `extHostMcp.ts`.
Tools, models and MCP servers come before chat participants. An extension's tool runs only after a yes on a card, each
time, with exactly the input that the card shows. VS Code can remember a yes, and BloodCode does not.

A language model comes from one extension and is used by others. VS Code asks only when the extension that brings it
wants that, and then remembers the answer. BloodCode always asks at the first request between two extensions, and a yes
goes for those two until the window closes. Claude and Copilot, as agents, are not offered to extensions as models.

A chat participant gets a prompt that starts with its name, and only then. VS Code hands it the model that is chosen in
the chat. BloodCode has none there, so it hands over the first one that an extension brings, and says so when there is
none. The agent does not hear what a participant said, and the participant hears only its own earlier answers. A `@` at
the start still opens the list of files, so participants have a list of their own (Agent: Ask a Chat Participant).
Follow-up questions, buttons, file trees and edits are missing.

## Left out

Decided on 2026-12-31. These belong to Copilot's own agent, not to an editor that hosts any agent. Keep and Undo, inline
chat, modes, cards and what extensions need stay in scope.

| Copilot Chat has | BloodCode instead |
| --- | --- |
| Several background terminals for one agent | One terminal for each agent |
| A list of commands that never ask (`chat.tools.terminal.autoApprove`) | A card, which can allow the same command until BloodCode quits |
| Keeping changes after a delay (`chat.editing.autoAcceptDelay`) | Changes wait for Keep or Undo |
| A separate conversation for each inline prompt | Inline chat uses the agent's conversation |
| Voice chat, with answers read aloud (`chat/electron-browser/actions/voiceChatActions.ts`) | Dictation from macOS |
