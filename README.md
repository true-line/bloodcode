# BloodCode

A native editor written in [Blood](https://blood-lang.org/) that runs VS Code's extensions, with
[bzsh](https://github.com/true-line/bzsh) as its shell. The aim is VS Code's features in far less memory.

It is not ready for daily use. One window opens a folder and edits its files in tabs, with a terminal
and an AI agent beside them.
See [the plan](docs/plan.md) for what comes next.

| Folder | What it is |
| --- | --- |
| `app` | The editor's window: folder, tabs, terminal and agent panel |
| `agent` | The editor's side of the Agent Client Protocol |
| `exthost` | The window's side of VS Code's extension host |
| `exthub` | Starts the extension process when a file or command needs it, and stops it when nothing does |
| `extstore` | Installs extensions from `.vsix` files and from Open VSX |
| `native` | What needs the system itself: dropped files, the Open dialog, and saving in place |
| `hostlink` | Starts the Node process that extensions run in |
| `webview` | Panels that extensions draw with HTML |
| `keychain` | Passwords and tokens in the Mac's keychain |
| `treewatch` | Says which files change below a folder |
| `workshell` | A shell session that a person and an AI agent can share |
| `textview` | The text editor: its buffer, keys and drawing |
| `shell` | The zsh startup file that marks where each command starts and ends |
| `probes` | Small programs that prove one risky part each |

## Install

On an Apple silicon Mac with macOS 15 or later:

```sh
brew tap true-line/bloodcode https://github.com/true-line/bloodcode
brew install --HEAD true-line/bloodcode/bloodcode
```

This builds the newest source on your Mac. `bloodcode` opens the current folder, and `bloodcode PATH`
opens a file or folder. Update it with `brew update && brew upgrade --fetch-HEAD bloodcode`, then quit
and open it again.

## Build and test

Install the Blood version named in `workspace.blood`, then:

```sh
blood check
blood lint
blood test
blood build agentterm.main -o /tmp/agentterm
python3 tests/terminal.py /tmp/agentterm /opt/homebrew/opt/bzsh/bin/bzsh
```

VS Code's extension host is built from its source, and needs Node and npm:

```sh
tools/exthost/build.sh /tmp/exthost
blood build exthostprobe.main -o /tmp/exthostprobe
python3 tests/extensions.py /tmp/exthostprobe /tmp/exthost/host.mjs
blood build extprobe.main -o /tmp/extprobe
python3 tests/vsix.py /tmp/extprobe
blood build hubprobe.main -o /tmp/hubprobe
python3 tests/hub.py /tmp/hubprobe /tmp/extprobe /tmp/exthost/host.mjs
```

On a Mac, `probes/panel` shows an extension's HTML panel in a window. `tests/mac_panel.py` checks it, and presses keys while it runs:

```sh
blood build panelprobe.main -o /tmp/panelprobe
python3 tests/mac_panel.py /tmp/panelprobe /tmp/exthost/host.mjs /tmp/panel.png
```

To try the window, give it a file or a folder. "Agent: Choose an Agent" in the command palette starts Claude or
Copilot, when `claude-agent-acp`, `npx` or `copilot` is installed. Any other agent that speaks the Agent Client
Protocol can be added to the list in `~/.config/bloodcode/settings.json`, in the format that Zed uses. A folder's own
settings can't add one. BloodCode shows a card only when an agent asks, and some never do:

```json
{ "agent_servers": { "My agent": { "command": "my-agent", "args": ["--acp"], "env": {} } } }
```

FreeHand is in the list when `freehand` is installed, and has to be 0.2.0 or newer. The panel says when it is older, and updates it. It never asks by itself, so BloodCode stands in for its shell: each
command waits for a card and runs in the terminal on screen.

Its shell is all it has, so it uses the window with a command, `bloodcode-window`, where other agents have a tool. BloodCode
doesn't tell it so. If you want that, put a line into your own rules for it, such as: "In BloodCode, run `bloodcode-window`
to learn how to show me files and change my editor window." What only shows something needs no card, as with other agents.

Other agents that you have installed, such as Muse Code, goose, Cursor or Gemini CLI, are in the list by themselves, with the path of
the program. None is started before you choose it. They follow their own rules, so cards show only when they ask.

OpenCode is in the list when `opencode` is installed (version 2 or newer), and otherwise under "More agents...". By itself it
runs commands and changes files without asking. BloodCode starts it with a small plugin that makes it ask, turns its hidden
shell off, and stops it when a change gets past that. Tools of its own that would not ask, such as its desktop app's
browser before version 2.7.0, get a card or are off. Your own OpenCode settings stay as they are, and their rules can still
refuse things. A folder's OpenCode settings, plugins and `AGENTS.md` only count once you trust the folder. It has free models
that need no account, and the panel says when one may learn from what you send. When its list of models was old at the start,
it starts again with the new one.

A message that fails before the agent has begun to answer goes back into the prompt box, with the reason above it.

An agent can also follow `--`. A name from the list, as in `bloodcode . -- copilot`, starts it just as the list does.
Anything longer runs as you write it, and `npx @agentclientprotocol/claude-agent-acp` or `copilot --acp` still counts as Claude
or Copilot:

```sh
blood build bloodcode.main -o /tmp/bloodcode
/tmp/bloodcode README.md
/tmp/bloodcode README.md -- my-agent --acp
python3 tests/window.py /tmp/bloodcode /opt/homebrew/opt/bzsh/bin/bzsh
python3 tests/app_server.py /tmp/bloodcode
python3 tests/extwindow.py /tmp/bloodcode /bin/zsh /tmp/exthost/host.mjs /tmp/extprobe
```

`bloodcode terminal`, in any terminal of yours, lets an agent work in that one instead of BloodCode's: see [own terminal](docs/own-terminal.md).
`python3 tests/lend.py /tmp/bloodcode /bin/zsh` tries it.

A picture that is pasted into the prompt is kept as a file in `~/.config/bloodcode/pictures`, which only you can
open, because an earlier conversation may name it. The newest 50 stay there until you delete them.
