# BloodCode plan

## Goal

An editor for daily use by a team, installed with Homebrew or from a download. It keeps VS Code's
extensions, Git and AI tools, and uses much less memory. The first release is for Apple silicon Macs.

## Scope

Everything that VS Code does, except what Microsoft does not allow outside its own builds. Each of those has a
replacement:

| Not allowed | Instead | Checked |
| --- | --- | --- |
| Visual Studio Marketplace | Open VSX | Works: extensions were found and installed from the real store |
| Copilot Chat's panel | The agent panel, with the Copilot CLI | Works |
| Pylance | BasedPyright (MIT) | Works on Linux |
| Dev Containers | BloodCode's own support, on `@devcontainers/cli` (MIT) | Not tried |
| Remote - SSH | Open Remote - SSH, `jeanp413.open-remote-ssh` (MIT) | It is in the store. Not tried |
| The Settings Sync service | A store of BloodCode's own | Not designed |
| Live Share | Open Collaboration Tools, `typefox.open-collaboration-tools` (MIT) | It is in the store. Not tried |

The licence texts of Live Share and Dev Containers could not be opened, so that they are not allowed is not confirmed.

Two suggestions: support for WSL waits until there is a Windows build, and Microsoft's telemetry stays out.

## Design

- **The editor is native Blood.** Window, text, files, terminal and Git need no browser engine.
- **Extensions run in VS Code's own extension host**, unmodified, in a separate Node process. Blood
  speaks its protocol. Node starts only when an extension needs it, so its memory is spent only then.
- **The AI core belongs to no vendor.** The editor talks to an agent with the
  [Agent Client Protocol](https://agentclientprotocol.com/) and gives it tools with the Model Context
  Protocol. Claude and Copilot are two agents behind the same code, so either can replace the other.
- **Agents use the user's terminal.** `run_in_terminal` types into a visible bzsh session and reports
  the output and exit status. The editor shows each command in full and runs it only when the person
  allows it. It refuses a command while the person is typing at the prompt.
- **Agents can use what people can use.** Every feature comes with a way for agents to control it: windows, panels,
  appearance and the rest. So a feature has commands that take arguments, state that an agent can read, and a mark for
  whether a command asks the person first. General tools list the commands, run them and read the window's state.
- **Accessibility and translation belong to every feature.** All of it works from the keyboard and says what it is to a
  screen reader, no meaning rests on colour alone, nothing moves for those who want less motion, and text can be translated.
- **Git worktrees are part of the editor.** Each worktree can have its own window, terminal and agent.
- **Blood and VS Code versions are pinned.** Blood is not stable before 1.0, and VS Code's internal
  protocol changes with each release.

### AI features in VS Code's core

VS Code itself, not only Copilot, provides these to any extension. BloodCode should too.

| Feature | API |
| --- | --- |
| Chat participants | `chat.createChatParticipant` |
| Tools | `lm.registerTool` |
| MCP servers | `lm.registerMcpServerDefinitionProvider` |
| Models | `lm.registerLanguageModelChatProvider` |
| Inline suggestions | `languages.registerInlineCompletionItemProvider` |
| Terminal commands with output and status | `terminal.shellIntegration.executeCommand` |

VS Code's own agent also has built-in tools to run a command, send input, read output and stop a
terminal. BloodCode offers all four. Typing into a command has a card each time. Reading and stopping have
none, and reach only the agent's own last command.

### Copilot

- Microsoft's Copilot Chat extension is MIT, but it depends on `@vscode/copilot-api`, whose licence
  covers only VS Code. It also uses 67 proposed APIs. BloodCode does not use it.
- BloodCode uses `@github/copilot-language-server` (MIT) for inline suggestions, and the Copilot CLI
  as an agent. The CLI's licence lets another app ship it unmodified.
- Claude Code's npm package may not be redistributed, so users install it themselves.

### Extensions

The Visual Studio Marketplace terms do not allow other editors to use it, so extensions come from
[Open VSX](https://open-vsx.org/). On 2026-12-31 it had every
extension below, except Copilot and Microsoft's Dev Containers.
[The parity list](parity.md#must-work-extensions) says how each one ran.

| Kind | Must work |
| --- | --- |
| AI | Claude Code, Copilot (through its CLI and language server) |
| Languages | TypeScript and JavaScript, React, Python |
| Checking and formatting | ESLint, Prettier |
| Git and reviews | Built-in Git with worktrees, GitLens, GitHub Pull Requests |
| Cloud and containers | AWS Toolkit, Docker, dev container support |
| Debugging | JavaScript and Python debuggers |
| Notebooks | Jupyter |
| Looks | Any colour theme |

"React" means VS Code's built-in JSX and TSX support plus one common snippets extension.

Some Microsoft extensions are licensed only for Microsoft's own builds, or are listed by
[VSCodium](https://github.com/VSCodium/vscodium/blob/master/docs/extensions-compatibility.md) as not
working outside them:

| Extension | Instead |
| --- | --- |
| Pylance | BasedPyright |
| Python | None needed so far. VSCodium lists Microsoft's as incompatible, but the edition on Open VSX ran on Linux |
| Dev Containers | BloodCode's own support, on the open `@devcontainers/cli`. Not tried |
| Remote - SSH | Open Remote - SSH, in step 5 |

### Default theme

Taken from the style sheet of blood-lang.org. Other VS Code themes stay installable.

| Use | Colour |
| --- | --- |
| Background | `#0a0a0a` |
| Text, dim text, faint text | `#f2f2f2`, `#8a8a8a`, `#686868` |
| Keywords, cursor, selection, accent | `#dc1f3a` |
| Errors | `#f4475f` |
| Functions and attributes | `#ffffff` |
| Types | `#a8a195` |
| Strings and numbers | `#d1bc8c` |
| Comments (italic) and punctuation | `#686868` |

The site's code font is Open Mono, then IBM Plex Mono and the system monospace font.

## Steps

[Path to feature parity](parity.md) lists each VS Code feature area and must-work extension, with its
step and status.

1. **Prove the risky parts.** Extension host, AI agents in the terminal, a native window that edits a
   large file, and VS Code's memory and startup time as the baseline.
2. **Build the core editor.** Files, tabs, search, settings, keybindings, syntax colours, the default
   theme, the bzsh terminal, Git with worktrees, and the agent panel. Also undo, several cursors,
   folding, diff and merge editors, a command palette, workspaces with several folders, crash recovery
   with local history, a `bloodcode` command, and agent tools to send input, read output and stop a
   terminal.
3. **Widen extension support.** In this order:
   1. The store picks a stable version when it lists many nightly ones. Done.
   2. Panels that extensions draw with HTML. Done, for tabs and the side bar.
   3. Themes. Colour themes are done, and icon themes for files too. Product icon themes are not.
   4. Account sign-in.
   5. Tasks. Done, and so are terminals for extensions, which came before them.
   6. The source control API. Done.
   7. Review comments. Done.
   8. The test explorer. Done, without coverage of single lines.
   9. The debugger. Works, with gaps that the checklist names.
   10. Notebooks. Cells and simple results are done. Results with HTML and scripts are not.
   11. Dev containers.

   Beside that: limits on what each extension may reach, the AI features above, problems and output
   panels, snippets and Emmet, and Markdown preview.
4. **Harden and ship.** Memory and speed budgets in CI, a signed Mac build, and a Homebrew cask. Also
   screen reader support, input methods, and updates for people who did not install with Homebrew.

5. **The rest of VS Code**, after the first release: the rest of profiles, Settings Sync, translations,
   dictation, remote SSH, tunnels and a browser version, Live Share's replacement, organisation policies, and
   Intel Macs, Linux and Windows. [The list](parity/later.md) says what VS Code does in each.

## What step 1 has shown

| Question | Answer | How it was checked |
| --- | --- | --- |
| Can Blood drive VS Code's real extension host? | Yes, for these two extensions | VS Code 1.152.0's host with its Git extension and ESLint 3.0.35. ESLint reported real problems |
| Do Git worktrees come through? | Yes | The Git extension found a second worktree by itself |
| Can an agent use a bzsh session and get output and status? | Yes | Multi-line commands, kept state, colours, time limits, forged marks |
| Can Claude and Copilot be swapped? | Yes, in the same code | Both ran a bzsh command and read its result. The model was a stand-in |
| Can a native window edit a large file? | Yes | 100 MB, 1.1 million lines: opens in 0.27 s, a key takes under 1 ms, a frame about 4 ms |

Memory on one Apple silicon Mac, as the physical footprint of all processes. VS Code is 1.150.0 with a
new profile and no added extensions. Each figure is one run of the `measure` workflow.

| Open file | BloodCode's window | VS Code |
| --- | --- | --- |
| 40 KB | 36 MB, 1 process | 1,230 MB, 12 processes |
| 100 MB | 148 MB, 1 process | 1,032 MB, 9 processes |

VS Code took 1.4 to 2.5 s to start in three runs. **This is not yet a fair comparison.** BloodCode's
window has no side bar, search, Git, terminal or extension host. It shows how much room those have.

Memory on Linux (proportional set size, so not comparable with macOS figures): the extension host
took 122 MB with Git, and 105 MB with ESLint plus 48 MB for ESLint's own server. **This is the main
threat to the memory goal**, and why Node must start late and stop when idle.

Not shown yet:

- Signing in to Claude or Copilot, or a real model.
- Claude Code's own VS Code extension, which draws its panel in a webview.
- Extensions as published. The two above were built from source.

## Step 2 so far

- One window shows a folder, its files in tabs, a live bzsh terminal and an agent panel, in the default
  theme. Quick open finds a file by name.
- The Git panel stages, commits, pulls and pushes. It lists worktrees, and opens each one in its own
  window with its own terminal and agent.
- The side bar, terminal and agent panel can be dragged to any side of each other or of the editor, and
  resized. BloodCode keeps the layout in `~/.config/bloodcode/layout`.
- The editor splits into groups, each with its own tabs. Long lines scroll sideways.
- A command palette lists what the window can do, and can put the layout back.
- Settings use VS Code's names, from `~/.config/bloodcode/settings.json` and then the folder's
  `.vscode/settings.json`. Shortcuts come from `~/.config/bloodcode/keybindings.json`.
- A changed file in the Git list opens as two versions side by side. It reads what is on disk, so it
  does not see unsaved changes.
- Search looks through the folder with the person's own `git grep`, and keeps at most 2,000 lines. It
  reads what is on disk, so it does not see unsaved changes. Replacing asks first, changes only the
  lines in the results, and leaves files with unsaved changes alone.
- Claude and Copilot each ran an allowed command in that terminal, and were told when one was refused.
  The model was a stand-in.
- An agent's own tools, such as its file editor, ask through the same panel. BloodCode only ever
  answers "once". The agent decides which of these it asks about. The panel shows its mode for that,
  such as "Auto", where Claude Code often does not ask.
- Every command that comes to the terminal is asked about, unless the person's own settings start
  Claude Code in its "Bypass permissions" mode. Then it runs without a card, and the panel says so.
  "Allow for this session" also skips the card, for exactly that command in the folder it was asked
  about in, until the window closes. "Agent: Ask About Every Command Again" takes it back, and so does
  choosing another agent.
- The agent panel starts Claude or Copilot by name and remembers the choice in `~/.config/bloodcode/agent`. It
  goes back to earlier conversations, and changes the model, the mode and other settings that the agent
  offers. It leaves out modes that end all questions.
- "Agent: Start Another Agent" runs up to eight at the same time. Each keeps its own conversation, cards, mode
  and terminal, and what is allowed for one is asked about again for another. In the same folder they can
  change the same files, and two commands that run at the same time there can't be told apart. A second Claude
  took about 100 MB more in a short talk on Linux, all of it in its own programs.
- An agent in a worktree starts from the last commit, on a branch `agent/NAME`, beside the folder. Its terminal, its
  files and its tool servers are there. "Bring here" applies what it changed to the open folder without a commit. Git
  refuses all of it when one file does not fit. Files that Git ignores, such as `node_modules`, are not in a new
  worktree. A closed agent's worktree is only deleted after a question, and never with work that was not brought. Submodules and other
  repositories in it are never brought and never deleted, and neither is a worktree that BloodCode did not make.
- On a Mac with bzsh, BloodCode makes worktrees through it, its own and those for agents. Their files are then clones, which take
  no space until they change. `bloodcode.worktree.clones`, such as `["node_modules", "target"]`, names ignored folders that come along
  as clones, from your own settings file only. They don't come into a container, where programs for a Mac don't run, nor into any
  new worktree while one of the repository's worktrees belongs to a container, because its agent could have changed them.
- An agent chosen in the window gets the tool servers in the folder's `.vscode/mcp.json` and in the
  person's own `~/.config/bloodcode/mcp.json`, and those that extensions bring. Each one has a card with all
  that it runs, until another agent is chosen, and a changed one is asked about again. BloodCode leaves out
  servers with a sandbox, and says so.
- Agents get one more tool, `window`. With it an agent reads which files are open and how the window is laid
  out, shows a file at lines that it marks, and runs commands of the palette. Commands on a short list only
  show something and run at once. Every other one has a card with its id and arguments, and an agent can't
  run those that answer cards, keep or undo changes, or change the agent itself. Nothing moves while the
  person types or while a card or a list is open. "Agent: Put the Window Back" takes back what the agent
  changed in the window during its last answer. The list is in `app/steer.blood`.
- What an agent changes in files waits to be kept or undone, by change or by file. What the person saves
  outside those changes stays when they are undone. This list is lost when the window closes, but the files are not.

Still to do in step 2: the rest
of the [parity list](parity.md). BloodCode turns off the own shell of Claude Code, and of Copilot when it is chosen
in the window. Another agent's own shell can still run commands outside the visible terminal.

## Risks

- **The text editor is written here.** The multi-line editor in Blood 0.0.28's `ui` package does not
  yet draw a caret or selection across lines, or move up and down. `textview` replaces it. Input
  methods have not been tried with it on a Mac.
- **Webviews.** Claude Code's panel, GitLens, Jupyter and others draw with HTML. BloodCode would use
  the system WebKit view, and only while such a panel is open.
- **Proposed APIs.** Some extensions use APIs that Microsoft can change at any time.
- **A Blood trap ends the process.** Text from files, extensions and shells must use checked
  arithmetic, and unsaved work must be written to disk often.
- **Security.** An extension can do anything its Node process can. A sandbox for that process is part
  of step 3, not a finished design.
