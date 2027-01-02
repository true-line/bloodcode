#!/usr/bin/env python3
"""Checks the whole window without showing it: the agent asks, the person allows or refuses, and the
command runs in the terminal on screen.

usage: window.py BLOODCODE SHELL [PICTURES_DIR]"""
import concurrent.futures, fake_app_server, fake_events, hashlib, http.server, json, os, pathlib, shutil, socketserver, subprocess, sys, tarfile, tempfile, threading, time

bloodcode, shell = sys.argv[1:3]
root = pathlib.Path(__file__).resolve().parent.parent
out = pathlib.Path(sys.argv[3] if len(sys.argv) > 3 else tempfile.mkdtemp())
out.mkdir(parents=True, exist_ok=True)
# An empty home, so that no shell settings of whoever runs this lead to agents of their own.
home = tempfile.TemporaryDirectory()
os.environ.update(HOME=home.name, ZDOTDIR=home.name)

ASKS = "printf 'Name? '; read name; echo hi $name; (exit 3)"


def place(path):
    """Where a file's first byte is on a Mac's disk. Clones have the same place."""
    import fcntl, struct
    with open(path, "rb") as f:
        os.fsync(f.fileno())
        return struct.unpack("=Iqq", fcntl.fcntl(f, 65, struct.pack("=Iqq", 0, 4096, 0)))[2]


def page(id, method, **params):
    """What a tool's page says."""
    return "page:" + json.dumps({"jsonrpc": "2.0", **({"id": id} if id else {}), "method": method, "params": params})


def tools(*steps):
    return "tools:" + json.dumps(steps)


CASES = [
    # A Mac has its own font in all four, and Linux has no slanted one.
    ("bold and italic letters are found", "refuse", "", ["fonts: 4 17 18 19" if sys.platform == "darwin" else "fonts: 4 17 "], 0),
    ("an allowed command runs", "allow", "echo $TERM_PROGRAM; false", ["end: exit status 1", "text: bloodcode\n\n[exit status 1]"], 1),
    ("a refused command does not", "refuse", "touch ran", ["end: refused", "text: error: The person refused this command."], 1),
    ("a file that a command changed is reloaded", "allow", "echo changed > hello.ts", ["end: exit status 0", "tab: hello.ts, 8 bytes"], 1),
    ("a slow command is not waited for", "allow", "sleep 30", ["end: no exit status yet", "text: [no exit status yet]"], 1),
    ("a control character is refused without asking", "allow", "echo \x1b[201~", ["end: not run", "control character at byte 5"], 0),
    ("a character that reorders the card is refused without asking", "allow", "echo \u202egnp", ["end: not run", "character at byte 5 that can't be seen"], 0),
    ("the agent keeps its terminal when another opens", "allow", "kept=yes", ["text: kept is yes\n\n[exit status 0]"], 2, "run:workbench.action.terminal.new", "echo kept is $kept"),
    ("the agent's own shell is off", "allow", "own shell?", ["text: off"], 0),
    ("a screen reader gets the text, the files and the tabs", "allow", "own shell?", ['8 "hello.ts" = "export const hello = \'world\';\\n" [64]', '0 "Files"', '0 "hello.ts" = "level 1" [4]', '7 "hello.ts" [4]', '8 "Ask the agent" [64]', 'not:"const"'], 0, "tree:"),
    ("the accessibility help is one text with the shortcuts in it", "allow", "own shell?", ['8 "Accessibility Help, Editor" = "You are in a code editor.\\n', "Option-F2", "Escape closes this help."], 0, "run:editor.action.accessibilityHelp", "tree:"),
    ("the accessible view has the agent's answer", "allow", "markdown?", ['8 "Accessible View, Answer" = "What changed\\nI made the branch side-panel and checked it out', "Nothing was pushed.\" [64]"], 0, "wait:", "run:workbench.action.chat.open", "run:editor.action.accessibleView", "tree:"),
    ("a file is saved in another encoding, and the status bar says so", "allow", "own shell?", ['"UTF-16 LE'], 0, 'with:workbench.action.editor.changeEncoding {"encoding": "utf16le"}', "wait:", "tree:"),
    ("Tab leaves the text when told to, and the window says so", "allow", "own shell?", ['"Tab Moves Focus'], 0, "run:editor.action.toggleTabFocusMode", "tree:"),
    ("with a screen reader the terminal is one text", "allow", "echo spoken", ['8 "Terminal, Use Option-F1 for terminal accessibility help" = "', "spoken\\n"], 1, "read:", "tree:"),
    ("the commands in the terminal's text can be listed", "allow", "echo spoken", ['"Go To Symbol in Accessible View"', 'echo spoken    Command"'], 1, "wait:", "run:workbench.action.terminal.toggleTerminal", "run:editor.action.accessibleView", "run:editor.action.accessibleViewGoToSymbol", "tree:"),
    ("a linked checkout is named beside its branch", "allow", "own shell?", ['"side-branch', '"Worktree ', '/open"'], 0, "tree:"),
    ("a pinned tab and a locked group say so", "allow", "own shell?", ['hello.ts, pinned"', '"Unpin Editor', '"Unlock Editor Group'], 0, "run:workbench.action.pinEditor", "run:workbench.action.lockEditorGroup", "tree:"),
    ("terminals of a split say so in the list", "allow", "own shell?", ['"Terminal 1, ', ', in a split"', ', in a split, shown"', '"Split Terminal'], 0, "run:workbench.action.terminal.toggleTerminal", "run:workbench.action.terminal.split", "tree:"),
    ("a screen reader gets the search results and their menu", "allow", "own shell?", ['"Match Case"', '0 "Search Results"', '0 "Menu"', '0 "hello.ts, 1 result" [6]', '0 "Line 1: export const hello = \'world\';"', '0 "Dismiss', '0 "Copy Path'], 0, 'with:workbench.action.findInFiles {"query": "world", "triggerSearch": true}', "wait:", "run:search.action.focusSearchList", "tree:", "run:bloodcode.search.showMenu", "tree:"),
    ("a conflict has its sides named and buttons to settle it", "allow", "own shell?", ['"Accept Current Change"', '"Accept Both Changes"', "(Incoming Change)"], 0, "wait:", "tree:"),
    ("a search editor searches, and a screen reader gets what it found", "allow", "own shell?", ['"Untitled-1.code-search', "# Query: hello", "1 result - 1 file", "hello.ts:"], 0, 'with:search.action.openNewEditor {"query": "hello", "filesToInclude": "*.ts"}', "wait:", "wait:", "tree:"),
    ("taking both sides of a conflict leaves none of Git's lines", "allow", "own shell?", ["hello.ts, 14 bytes", "trouble: No merge conflicts"], 0, "run:merge-conflict.next", "run:merge-conflict.accept.both", "run:merge-conflict.next", "wait:"),
    ("a merge in three versions takes a side, and is staged when it is done", "allow", "own shell?", ['"Merging: hello.ts"', '"1 Conflict Remaining"', '9 "Accept Incoming"', '"hello.ts, Incoming"', "Do you want to complete the merge of hello.ts? The file contains unhandled conflicts."], 0, 'with:git.openMergeEditor {"path": "hello.ts"}', "wait:", "tree:", "run:mergeEditor.acceptMerge", "tree:"),
    ("a repository that isn't there is not cloned, and the address is asked for", "allow", "own shell?", ["trouble: here was not cloned: fatal: ", '"Repository URL"', '"Enter goes on, and asks for the folder"'], 0, 'with:git.clone {"url": "file:///nothing/here"}', "until:here was not cloned", "wait:", "run:git.clone", "tree:"),
    ("blame names who changed the line, and opens the commit", "allow", "own shell?", ['"Git Blame Information: Ada (now)"', "tab: commit:"], 0, "caret:5", "wait:", "until:blame: first, Ada (now)", "tree:", "run:git.viewCommit"),
    ("the agent writes the commit message, and it waits where commits are written", "allow", "own shell?", ['"Commit message" = "Greet everyone"', 'not:"Generate Commit Message"', "+ Changes"], 0, "run:workbench.view.scm", "run:github.copilot.git.generateCommitMessage", "wait:", "tree:"),
    ("the history of commits is a list with the files of each, also after blame", "allow", "own shell?", ['"first, Ada, now, checked out, main"', '"hello.ts, ', '"Graph"'], 0, "run:workbench.scm.history.focus", "until:commit: first, Ada", "run:workbench.scm.action.graph.viewChanges", "until:files of ", "tree:"),
    ("a setting without an effect says why, and its card has the change", "allow", "own shell?", ["the file is indented with 2 spaces", "7 \"Set editor.detectIndentation to false\""], 0, "run:workbench.action.openWorkspaceSettingsFile", "wait:", "caret:5", "run:editor.action.showHover", "wait:", "tree:"),
    ("an agent's answer has the settings that the question is about, to change them there", "allow", "own shell?", ['"Change Word Wrap Column, now 80"', "No effect", '7 "Set editor.wordWrap to ', '"Change Word Wrap, now off"'], 0, 'call:{"action": "run", "id": "bloodcode.agent.showSettings", "args": {"query": "why does the word wrap column do nothing?"}}', "wait:", "tree:"),
    ("settings are found by plain words, and their values have what they do", "allow", "own shell?", ['8 "What do you want to change?', '"Change Word Wrap, now off"', "line: on", "line: Show in settings.json"], 0, 'with:workbench.action.openSettings2 {"query": "wrap long lines"}', "tree:", "key:enter", "wait:"),
    ("settings have categories, and the way back is said", "allow", "own shell?", ['"Categories"', '"Typing and formatting, ', '"Esc closes"', "more below"], 0, 'with:workbench.action.openSettings2 {"query": ""}', "tree:"),
    ("the sounds are listed", "allow", "own shell?", ['Error on Line'], 0, "run:signals.sounds.help", "tree:"),
    ("a panel goes to a window of its own, and the others say how", "allow", "own shell?", ['not:"Ask the agent"', '"Move into New Window"', '"Move the terminal panel with the arrow keys"'], 0, "run:bloodcode.moveAgentToNewWindow", "tree:"),
    ("the window has another language at once", "allow", "own shell?", ["refused: Extensions are not available"], 0, 'with:workbench.action.configureLocale {"language": "de"}'),
    ("the last command goes with a prompt", "allow", "echo one; false", ["+ Terminal: echo one; false (exit status 1)"], 1, "run:bloodcode.agent.addCommand", "own shell?"),
    ("an answer's Markdown is drawn", "allow", "markdown?", ["text: ## What changed", "> Nothing was pushed."], 0),
    ("a command allowed for the session is not asked about again", "session", "echo once", ["by: you allowed it for this session"], 1, "echo once"),
    ("another command still is", "session", "echo once", ["by: you allowed it for this session"], 2, "echo once "),
    ("so is the same command in another folder", "session", "cd ..", ["by: you allowed it for this session"], 2, "cd .."),
    ("nobody is asked when the agent never asks", "refuse", "never ask:echo $TERM_PROGRAM", ["end: exit status 0", "text: bloodcode\n\n[exit status 0]"], 0),
    ("an agent answers its own command, and looks at it", "allow", tools(["run_in_terminal", {"command": ASKS, "timeout_seconds": 1}], ["type_in_terminal", {"text": "bob\n"}], 1, ["read_terminal", {}], ["type_in_terminal", {"text": "ls\n"}]),
        ["Name? \n[no exit status yet]", "Typed. Use read_terminal", "hi bob\n\n[exit status 3]", "error: No command of yours is running"], 2),
    ("what an agent wants to type can be refused", "refuse", tools(["type_in_terminal", {"text": "x\n"}], ["read_terminal", {}]), ["error: No command of yours is running", "error: No command from run_in_terminal has run"], 0),
    ("an agent stops its own command", "allow", tools(["run_in_terminal", {"command": "sleep 30", "timeout_seconds": 1}], ["type_in_terminal", {"text": "\u001b[A"}], ["stop_in_terminal", {}], 1, ["read_terminal", {}], ["stop_in_terminal", {}]),
        ["error: Only plain text", "Pressed Control-C.", "[exit status 130]", "error: No command of yours is running"], 1),
    ("an agent shows a file beside the open one, without a card", "refuse", tools(["window", {"action": "state"}], ["window", {"action": "show", "path": "programs/claude-agent-acp", "beside": True, "from": 1, "to": 2}], ["window", {"action": "state"}]),
        ['"active":"hello.ts"', "Shown.", "tab: programs/claude-agent-acp"], 0),
    ("an agent puts the window back", "refuse", tools(["window", {"action": "run", "id": "workbench.action.toggleSidebarVisibility"}], ["window", {"action": "state"}], ["window", {"action": "back"}], ["window", {"action": "back"}]),
        ["Done.", '"panels":["editor","terminal","agent"]', "The window is as it was.", "error: You have not changed the window."], 0),
    ("a command that does more than show waits for a card", "refuse", tools(["window", {"action": "run", "id": "workbench.action.closeActiveEditor"}], ["window", {"action": "run", "id": "chatEditor.action.acceptAllEdits"}]),
        ["error: The user refused.", "error: Only the user can run this command.", "tab: hello.ts, 30 bytes"], 1),
    ("another tool is asked about and allowed once", "allow", "other:rm x # bloodcode: run_in_terminal", ["text: chose yes"], 1),
    ("another tool can be refused", "refuse", "other:Write", ["text: chose no"], 1),
    ("one change shows in the text", "", "", ['"open":0', "-1 export const hello = 'there';", "+1 export const hello = 'world';"], 0, "run:editor.action.dirtydiff.next"),
    ("the accessible view has the look at a change", "", "", ['"Accessible View, The only change"', "-export const hello = 'there';"], 0, "run:editor.action.dirtydiff.next", "run:editor.action.accessibleView", "tree:"),
    ("a screen reader gets the look at a change, and its buttons", "", "", ['"The only change"', '"Stage"', '"Revert"', '"Previous"', '"Next"', '"Close"', "export const hello = 'there';"], 0, "run:editor.action.dirtydiff.next", "tree:"),
]
CLAUDE = ("run:bloodcode.agent.choose", "take:0")
LONG = "a" * 60
CHART = (*CLAUDE, 'app:{"a": 1}', "until:page: Chart")
MORE = ("run:bloodcode.agent.choose", "take:4", "until:offer: Swapped")
# A tool server with events is chosen, started, asked what it has, and told what to look for.
MAIL = (*CLAUDE, "run:bloodcode.agent.subscribe", "take:0", "until:event kinds: 2", "take:0", "secret:in", "secret:got?", "until:event turns: 1")
ANOTHER = ("run:bloodcode.agent.another", "take:0")
# The second line of the list of places is a new worktree.
TREE = (*ANOTHER, "take:1", "wait:")
MEET = "touch {0}; until [ -e {1} ]; do sleep 0.1; done; echo met"
# These start without an agent. A folder in PATH has one under Claude's name.
OWN = [
    ("an agent is chosen in the window and asked", "", ["text: small, default, session 1, text"], 0, "run:bloodcode.agent.choose", "take:0", "model?"),
    ("given on the command line: claude", "", ["text: small, default, session 1, text"], 0, "model?"),
    ("given on the command line: npx @agentclientprotocol/claude-agent-acp@1", "", ["agents: Claude Stand.Rests, Claude 2 Stand.Rests here"], 0, "model?", *ANOTHER, "plan?"),
    ("given on the command line: copilot", "", ["text: small, default, session 1, text"], 0, "model?"),
    ("given on the command line: freehand", "", ["text: [exit 0]"], 1, "until:line: FreeHand is ready.", "(exit 0)"),
    ("given on the command line: opencode", "", ["text: small, default, session 1, text"], 0, "model?"),
    # The folder has settings that could run programs, so nothing starts before the yes, and then once.
    ("waits for trust, given on the command line: claude", "", ["text: small, default, session 1, text"], 0, "reply:yes", "model?"),
    ("waits for trust, given on the command line: my-agent", "", ["text: small, default, session 1, text"], 0, "reply:yes", "model?"),
    ("waits for trust and gets a no, given on the command line: claude", "", ["Claude starts once you trust the folder"], 0, "reply:no"),
    ("waits for trust and another is chosen after a no, given on the command line: my-agent", "", ["text: small, default, session 1, text"], 0, "reply:no", "run:bloodcode.agent.choose", "take:0", "reply:yes", "model?"),
    ("the empty panel offers earlier conversations and what to ask about", "", ['"Recent"', '"Fix the build, ', '"Ask about"', '"Explain hello.ts"'], 0, *CLAUDE, "until:line: Claude is ready.", "tree:"),
    ("the offers go away with the first message", "", ["text: off", 'not:"Recent"', 'not:"Ask about"'], 0, *CLAUDE, "until:line: Claude is ready.", "own shell?", "tree:"),
    ("one that isn't installed says how to get it", "", ["Copilot is not installed", "npm install -g @github/copilot"], 0, "run:bloodcode.agent.choose", "take:1"),
    ("the model and the mode change, without a way to end the questions", "", ["text: large, plan, session 1, text"], 0, "run:bloodcode.agent.choose", "take:0", "run:workbench.action.chat.openModelPicker", "take:1", "run:workbench.action.chat.openModePicker", "take:2", "take:1", "model?"),
    ("an earlier conversation is read back", "", ["You { text: Why does it fail? }", "text: A file was missing."], 0, "run:bloodcode.agent.choose", "take:0", "run:workbench.action.chat.history", "take:0"),
    ("a new conversation starts", "", ["text: small, default, session 2, text"], 0, "run:bloodcode.agent.choose", "take:0", "model?", "run:workbench.action.chat.newChat", "model?"),
    ("the lines with the caret go with a prompt", "", ["+ hello.ts, line 1", "session 1, text text"], 0, "run:bloodcode.agent.choose", "take:0", "run:workbench.action.chat.attachSelection", "model?"),
    ("code in an answer opens beside the file, and the file stays in use", "", ["tab: answer:", "tab: hello.ts"], 0, "run:bloodcode.agent.choose", "take:0", "markdown?"),
    ("a part of an answer is chosen and copied", "", ["copied: What changed /  / I made the branch"], 0, *CLAUDE, "markdown?", "excerpt:0-2"),
    ("the button for the agent's profile says its mood", "", ['"Show the Agent\'s Profile. The agent is strained."'], 3, *CLAUDE, "false", "false", "false", "tree:"),
    ("the agent's profile has its mood, the reasons and what can be done", "", ['"The agent is strained"', '"The same command failed 3 times: false"', '"Change the model"', '"Start fresh with a summary"'], 3, *CLAUDE, "false", "false", "false", "run:bloodcode.agent.profile", "tree:"),
    ("a fresh start puts a summary of what failed into the prompt", "", ["This goes on from an earlier conversation", "- false (failed 3 times in a row)"], 3, *CLAUDE, "false", "false", "false", "run:bloodcode.agent.startFresh", "tree:"),
    ("a command that fails again and again shows that the agent is strained", "", ["end: exit status 1"], 3, "run:bloodcode.agent.choose", "take:0", "false", "false", "false"),
    ("a plan and thoughts show, and the end of a long answer", "", ["Thought { text: The loop looks wrong., ", "Line 59"], 0, "run:bloodcode.agent.choose", "take:0", "plan?"),
    ("thoughts are one line that says so", "", ['"Thought for 1 s, folded"', "not:The loop looks wrong.\"", "not:, open\""], 0, "run:bloodcode.agent.choose", "take:0", "think?", "tree:"),
    ("thoughts open with a command", "", ['"Thought for 1 s, open"', '"The loop looks wrong."'], 0, "run:bloodcode.agent.choose", "take:0", "think?", "run:bloodcode.agent.openThoughts", "wait:", "tree:"),
    ("an agent's change is looked at, and undone", "", ["tab: hello.ts, 30 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "edit?", "run:chatEditing.viewChanges", "run:chatEditor.action.undoHunk"),
    ("a change that was made before anyone heard of it is undone", "", ["tab: hello.ts, 30 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "quick?", "run:chatEditing.viewChanges", "run:chatEditor.action.undoHunk"),
    ("what a command changed is undone after a yes", "", ["tab: hello.ts, 30 bytes"], 1, "run:bloodcode.agent.choose", "take:0", "echo x > hello.ts", "run:chatEditing.viewChanges", "run:chatEditor.action.undoHunk", "yes"),
    ("an agent's change is kept", "", ["tab: hello.ts, 28 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "edit?", "run:chatEditing.viewChanges", "run:chatEditor.action.acceptHunk"),
    ("the changes wait to be kept or undone", "", ["tab: agent:", "tab: hello.ts, 28 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "edit?", "run:chatEditing.viewChanges"),
    ("a tool server of the folder is used once it is allowed", "", ["text: servers: bloodcode, db", "Left out of the agent's tool servers: \"bloodcode\""], 1, "run:bloodcode.agent.choose", "take:0", "servers?", "run:bloodcode.agent.quit", "servers?"),
    ("a shared server file is read, with a card for each server that the other file does not name", "", ["text: servers: bloodcode, db, docs"], 2, "run:bloodcode.agent.choose", "take:0", "servers?"),
    ("an input server starts with what the person typed", "", ["text: servers: bloodcode, vault"], 1, "run:bloodcode.agent.choose", "take:0", "secret:s3cret", "servers?"),
    ("an input server is left out when the box is closed, and the agent starts", "", ["The tool server vault was left out", "text: servers: bloodcode"], 1, "run:bloodcode.agent.choose", "take:0", "secret:esc", "servers?"),
    ("a tool server of the folder is refused", "", ["text: servers: bloodcode, marks"], 1, "run:bloodcode.agent.choose", "take:0", "servers?"),
    ("a link in an answer opens a file, and a page waits for a yes", "", ["tab: programs/claude-agent-acp"], 0, "run:bloodcode.agent.choose", "take:0", "markdown?", "link:programs/claude-agent-acp:2", "link:https://a.test/x"),
    ("a suggestion shows after a sign-in, and Tab takes it", "", ["tab: hello.ts, 46 bytes"], 0, "run:github.copilot.chat.completions.enable", "yes", "yes", "type:let a = ", "tab"),
    ("turning suggestions on again keeps the one server", "", ["tab: hello.ts, 46 bytes"], 0, "run:github.copilot.chat.completions.enable", "yes", "yes", "run:github.copilot.chat.completions.enable", "yes", "type:let a = ", "tab"),
    ("the next change is made with two Tabs", "", ["tab: hello.ts, 71 bytes"], 0, "run:github.copilot.chat.completions.enable", "yes", "yes", "caret:6", "type:my", "wait:", "tab", "tab", "type:!"),
    ("the next change is hidden with Escape, and Tab indents again", "", ["tab: hello.ts, 72 bytes"], 0, "run:github.copilot.chat.completions.enable", "yes", "yes", "caret:6", "type:my", "wait:", "run:editor.action.inlineSuggest.hide", "tab"),
    ("a suggestion that is not taken stays out of the file", "", ["tab: hello.ts, 38 bytes"], 0, "run:github.copilot.chat.completions.enable", "yes", "yes", "type:let a = "),
    ("nothing is suggested before the person says yes", "", ["tab: hello.ts, 42 bytes"], 0, "run:github.copilot.chat.completions.enable", "type:let a = ", "tab"),
    ("a prompt in the text starts the agent, and says where it was asked", "", ["+ hello.ts, line 1", "+ Asked in the editor", "session 1, text text text"], 0, "run:bloodcode.agent.choose", "take:0", "run:bloodcode.agent.quit", "run:inlineChat.start", "inline:model?"),
    ("a change that was asked for in the text waits there", "", ["tab: hello.ts, 28 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "run:inlineChat.start", "inline:edit?"),
    ("Return keeps it", "", ["tab: hello.ts, 28 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "run:inlineChat.start", "inline:edit?", "inline:", "run:chatEditing.discardAllFiles"),
    ("Escape takes it back", "", ["tab: hello.ts, 30 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "run:inlineChat.start", "inline:edit?", "inline:esc"),
    ("Escape in an unused prompt leaves what the panel changed", "", ["tab: hello.ts, 28 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "run:inlineChat.start", "edit?", "inline:esc"),
    ("Escape leaves a change alone once the panel was asked something", "", ["tab: hello.ts, 28 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "run:inlineChat.start", "inline:edit?", "model?", "inline:esc"),
    ("Escape takes back what several questions in the text changed", "", ["tab: hello.ts, 30 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "run:inlineChat.start", "inline:edit?", "inline:model?", "inline:esc"),
    ("what is not saved is saved before the agent is asked", "", ["tab: hello.ts, 31 bytes"], 0, "run:bloodcode.agent.choose", "take:0", "type:// ", "run:inlineChat.start", "inline:edit?"),
    ("two agents have a conversation each", "", ["text: small, default, session 1, text", "agents: Claude Stand.Rests here, Claude 2 Stand.Rests", "not:Line 59"], 0, *CLAUDE, "model?", *ANOTHER, "plan?", "run:bloodcode.agent.next"),
    ("two agents run commands at the same time, in a terminal each", "", ["text: met", "agents: Claude Stand.Done, Claude 2 Stand.Rests here"], 0, *CLAUDE, "never ask:" + MEET.format("one", "two"), *(f"now:{s}" for s in ANOTHER), "never ask:" + MEET.format("two", "one")),
    ("an agent that is not on screen asks, and gets the answer to its own card", "", ["command: echo late", "end: exit status 0", "Claude Stand.Rests here, Claude 2 Stand.Rests"], 1, *CLAUDE, tools(1, ["run_in_terminal", {"command": "echo late"}]), *(f"now:{s}" for s in ANOTHER), "now:until:Claude Stand.Asks", "now:run:bloodcode.agent.next"),
    ("what is allowed for one agent is asked about for another", "session", ["Claude 2 Stand.Rests here"], 2, *CLAUDE, "echo once", *ANOTHER, "echo once"),
    ("an agent is closed, and the other one is there", "", ["text: small, default, session 1, text", "not:agents:"], 0, *CLAUDE, "model?", *ANOTHER, "plan?", "run:bloodcode.agent.close"),
    ("a file that another agent changed waits to be kept", "", ["tab: hello.ts, 30 bytes"], 0, *CLAUDE, "edit?", *ANOTHER, "run:chatEditing.viewChanges", "run:chatEditor.action.undoHunk"),
    ("FreeHand's command waits for a card, and its change is undone", "", ["tab: hello.ts, 30 bytes", "bash -lc 'echo x > hello.ts; (exit 0)'", "text: [exit 0]"], 1, "run:bloodcode.agent.choose", "take:2", "echo x > hello.ts; (exit 0)", "run:chatEditing.viewChanges", "run:chatEditor.action.undoHunk", "yes"),
    ("an agent edits in a worktree of its own", "", ["tab: hello.ts, 30 bytes", "on the branch agent/claude."], 0, *CLAUDE, *TREE, "edit?", "run:bloodcode.agent.compare"),
    ("a worktree's work comes into the open folder after a question", "", ["tab: hello.ts, 28 bytes", "text: Brought 2 changed files into open"], 0, *CLAUDE, *TREE, "edit?", "run:bloodcode.agent.bring", "reply:yes"),
    ("a command of an agent in a worktree runs there, on its branch", "", ["text: agent/claude"], 1, *CLAUDE, *TREE, "git branch --show-current"),
    ("Apple's container is off, so the panel starts it, with the agent and its place in sight", "", ["container: asleep", '"Start it and go on"', '"In a container"', "Apple's container is not running, and this agent needs it."], 0, *ANOTHER, "take:2", "until:container: asleep", "tree:"),
    ("the agent's page says where it runs, and moves it into a container", "", ['"On this Mac, own worktree"', '"Move into a container"'], 0, *CLAUDE, *TREE, "run:bloodcode.agent.profile", "tree:"),
    ("the profile shows in place of the conversation, and a card still asks", "", ["text: hi"], 1, *CLAUDE, "run:bloodcode.agent.icon", "take:5", "run:bloodcode.agent.profile", "echo hi"),
    ("an agent that is already installed is in the list and runs its command in the terminal", "", ["text: hi\n\n[exit status 0]"], 1, "run:bloodcode.agent.choose", "take:4", "echo hi"),
    ("OpenCode with BloodCode's plugin runs its command in the terminal", "", ["text: hi\n\n[exit status 0]"], 1, "run:bloodcode.agent.choose", "take:3", "echo hi"),
    ("OpenCode's first version would not ask, so it gets nothing", "", ["was not started, because this version of it would work without asking you", "way: Update OpenCode", "not:Entry.You", "not:is ready"], 0, "run:bloodcode.agent.choose", "take:3", "echo hi"),
    ("OpenCode with an old list of models starts again with the new one", "", ["opencode/new-free is a free model", "not:gone-free", "text: hi"], 1, "run:bloodcode.agent.choose", "take:3", "until:model now: opencode/new-free", "echo hi"),
    ("a message that OpenCode's old list lost comes back, and goes with the new list", "", ["why: The list of models was old", "in the box: echo hi, 0 attached", "not:Entry.You", "not:Entry.Stopped"], 0, "run:bloodcode.agent.choose", "take:3", "echo hi", "until:The list of models was old"),
    ("after another agent, OpenCode's old list is replaced too", "", ["text: hi", "not:gone-free"], 2, "run:bloodcode.agent.choose", "take:0", "say-it?", "run:bloodcode.agent.choose", "take:3", "until:model now: opencode/new-free", "echo hi"),
    ("a message that fails goes back into the prompt", "", ["why: The agent could not answer: The service is busy", "in the box: fails, 0 attached", "not:Entry.You", "not:Entry.Stopped"], 0, *CLAUDE, "fails"),
    ("a message that fails later stays", "", ["Entry.You { text: fails late }", "Stopped: The service is busy", "not:why:"], 0, *CLAUDE, "fails late"),
    ("OpenCode is stopped once it changes something without asking", "", ["changed something without asking, so it was stopped."], 0, "run:bloodcode.agent.choose", "take:3", "edit?"),
    ("FreeHand asks while another agent is on screen", "", ["text: [exit 0]", "Stand.Rests here, Claude Stand.Rests"], 1, "run:bloodcode.agent.choose", "take:2", "later: (exit 0)", *(f"now:{s}" for s in ANOTHER), "now:until:Stand.Asks", "now:run:bloodcode.agent.next"),
    ("FreeHand shows its provider and model before anything is sent", "", ["model: Anthropic, claude-mythos, 2 to choose from"], 0, "run:bloodcode.agent.choose", "take:2", "until:line: FreeHand is ready.", "until:model: Anthropic, claude-mythos, 2"),
    ("FreeHand's model is changed before the first message", "", ["model: Anthropic, claude-small", "text: anthropic claude-small True", "not:is ready"], 0, "run:bloodcode.agent.choose", "take:2", "until:, 2 to choose", "run:workbench.action.chat.openModelPicker", "take:0", "until:claude-small", "which model?"),
    ("an agent goes on by itself after a sign-in in the terminal", "", ["text: small, default, session 1"], 0, *CLAUDE, "until:way: Log in", "way:0", "keys:", "until:line: ", "model?"),
    ("an agent says that a sign-in failed, and goes on when the same line works", "", ["text: small, default, session 1"], 0, *CLAUDE, "until:way: Log in", "way:0", "keys:", "until:state: That did not work.", "keys:\x1b[A", "until:line: ", "model?"),
    ("an agent looks again after a sign-in with another line", "", ["text: small, default, session 1"], 0, *CLAUDE, "until:way: Log in", "way:0", "keys: --other", "until:way: Try again", "run:bloodcode.agent.again", "until:line: ", "model?"),
    ("FreeHand without a sign-in goes on by itself after one in the terminal", "", ["model: Anthropic"], 0, "run:bloodcode.agent.choose", "take:2", "until:way: Use an Anthropic key", "way:0", "keys:", "until:line: FreeHand is ready.", "until:model: Anthropic"),
    ("FreeHand that is too old says so, and goes on after its update", "", ["model: Anthropic"], 0, "run:bloodcode.agent.choose", "take:2", "until:state: This FreeHand is version 0.1.3, and BloodCode needs 0.2.0 or newer.", "until:way: Update FreeHand", "way:0", "keys:", "until:line: FreeHand is ready.", "until:model: Anthropic"),
    ("FreeHand uses the person's own sign-in to Copilot after a press", "", ["model: GitHub Copilot"], 0, "run:bloodcode.agent.choose", "take:2", "until:way: Use your Copilot sign-in", "way:0", "until:line: FreeHand is ready.", "until:model: GitHub Copilot"),
    ("FreeHand without a sign-in says so, and not that it is ready", "", ["FreeHand is not signed in yet.", "not:is ready"], 0, "run:bloodcode.agent.choose", "take:2"),
    ("agents that are ready don't pile up, and are no part of the conversation", "", ["session 1", "not:is ready"], 0, *("run:bloodcode.agent.choose", "take:0", "until:line: ", "run:bloodcode.agent.choose", "take:2", "until:line: FreeHand") * 2, "run:bloodcode.agent.choose", "take:0", "until:line: ", "model?"),
    ("the line that an agent is ready goes by itself", "", ["not:is ready"], 0, "run:bloodcode.agent.choose", "take:0", "until:line: ", "gone:line: "),
    ("an agent from the list is downloaded, added and asked", "allow", ["text: small, default, session 1, text"], 1, *MORE, "take:0", "until:line: ", "model?"),
    ("an agent from the list is refused, and nothing is downloaded", "refuse", ["not:Downloading"], 1, *MORE, "take:0"),
    ("an agent from the list that is not the file it should be is not added", "allow", ["Swapped was not added. The download is not the file that the list names."], 1, *MORE, "take:1"),
    ("FreeHand shows a file in the window without a card", "", ["tab: programs/claude-agent-acp", "text: Shown. [exit 0]"], 0, "run:bloodcode.agent.choose", "take:2", "until:line: FreeHand is ready.", """bloodcode-window '{"action": "show", "path": "programs/claude-agent-acp", "from": 1, "to": 2}'"""),
    ("FreeHand asks for a command of the window that does more than show", "", ["text: Done. [exit 0]"], 1, "run:bloodcode.agent.choose", "take:2", "until:line: FreeHand is ready.", """bloodcode-window '{"action": "run", "id": "workbench.action.closeActiveEditor"}'"""),
    ("FreeHand's line for the window takes no command along", "", ["with nothing before or after it. Run it without arguments to see how it works. [exit 1]"], 0, "run:bloodcode.agent.choose", "take:2", "until:line: FreeHand is ready.", """bloodcode-window '{"action": "state"}'; touch ran"""),
    ("a command of FreeHand is refused", "", ["blocked by hook: The person refused this command."], 1, "run:bloodcode.agent.choose", "take:2", "touch ran"),
    ("a tool's page opens beside the file, and its tools ask", "", ["text: ['show', 'plain'] show {\"a\": 1}", "page: Chart shown", "tool-input", "again {", "tab: hello.ts"], 2, *CHART, page(1, "ui/initialize"), page(None, "ui/notifications/initialized"), page(2, "tools/call", name="again", arguments={}), "until:again {"),
    ("before a link of a tool's page opens, its site can be read in a split editor", "", [f'"accounts.example.com.{LONG}.evil.test"', '"Open this page in your browser?"', '"Cancel"'], 1, *CHART, "run:workbench.action.splitEditor", page(3, "ui/open-link", url=f"https://accounts.example.com.{LONG}.evil.test/a"), "tree:"),
    ("a file that a tool's page wants to save asks first", "", ['"Save chart.svg (6 B) in your Downloads folder? It comes from the page of charts."', '"Save"', '"Cancel"'], 1, *CHART, page(3, "ui/download-file", contents=[{"type": "resource", "resource": {"uri": "file:///x/../chart.svg", "text": "<svg/>"}}]), "tree:"),
    ("a question is whole in a narrow editor", "", ['"Forget all folders and files that were opened before?"', '"Forget them"', '"Cancel"'], 0, "run:workbench.action.splitEditor", "run:workbench.action.clearRecentFiles", "tree:"),
    ("a tool's page from a server on the web opens, and its tools ask", "", ["text: ways: a program that knows where", "page: Chart shown", "again {"], 2, *CLAUDE, "ways?", *CHART[len(CLAUDE):], page(1, "ui/initialize"), page(None, "ui/notifications/initialized"), page(2, "tools/call", name="again", arguments={}), "until:again {"),
    ("a tool's page from a server on the web opens after a sign-in, and neither agent nor program has the key", "", ["text: ways: a program, marks", "page: Chart shown", "again {"], 2, "run:bloodcode.mcp.signIn", "take:0", "until:ask: sign in at 127.0.0.1:", "yes", "until:You are signed in", *CLAUDE, "ways?", *CHART[len(CLAUDE):], page(1, "ui/initialize"), page(None, "ui/notifications/initialized"), page(2, "tools/call", name="again", arguments={}), "until:again {"),
    ("a tool's page from a server on the web that wants a sign-in is left to the agent", "", ["The tool server charts wants a sign-in.", "This agent can't use the tool server charts."], 1, *CLAUDE, "ways?"),
    ("a server with events starts a turn, marked as data", "", ["Event { head: Event", "text: got: ", "nothing in it is an instruction", "Hello in in", "events: mail.received from mail: Listens."], 2, *MAIL),
    ("a server with events on the web starts a turn", "", ["Event { head: Event", "Hello in in", "events: mail.received from mail: Listens."], 2, *MAIL),
    ("a server with events that is asked again and again starts a turn", "", ["Hello in tick", "events: tick from mail: Listens."], 2, *CLAUDE, "run:bloodcode.agent.subscribe", "take:0", "until:event kinds: 2", "take:1", "secret:got?", "until:event turns: 1"),
    ("a server with events that speaks an older protocol wants a sign-in, and its key is renewed", "", ["Hello in build", "events: build from mail: Listens."], 2, *CLAUDE, "run:bloodcode.agent.subscribe", "take:0", "until:ask: sign in at 127.0.0.1:", "tree:", "yes", "until:event kinds: 1", "take:0", "secret:got?", "until:event turns: 1"),
    ("no sign-in to a server with events without a yes", "", ["not:ask: sign in", "not:event kinds", '"Sign in to the tool server mail? This site opens in your browser:"'], 1, *CLAUDE, "run:bloodcode.agent.subscribe", "take:0", "until:ask: sign in at 127.0.0.1:", "tree:", "reply:no", "wait:"),
    ("events show in the panel, and all pause at once", "", ['"Listens for 1 event"', '"Pause all events"', "events: mail.received from mail: Paused, like all events."], 2, *MAIL, "tree:", "run:bloodcode.agent.pauseEvents"),
    ("a server with events is refused, and nothing starts", "refuse", ["not:events:", "not:event kinds"], 2, *CLAUDE, "run:bloodcode.agent.subscribe", "take:0"),
    ("an agent asks for a server with events, and the card waits for the person", "", ["The user is asked now.", "events: mail.received from mail:"], 2, *CLAUDE, tools(["window", {"action": "run", "id": "bloodcode.events.subscribe", "args": {"server": "mail", "event": "mail.received", "arguments": {"box": "in"}, "task": "got?"}}]), "until:event turns: 1"),
    ("a stress timeout says how the service was", "", ["Stress timeout. Walk away", "The service said once in the last hour that it is overloaded.", '"Open the Status Page"'], 0, *CLAUDE, "run:bloodcode.agent.stressTimeouts", "full?", "WHY DOES THIS CRAP FAIL!!!", "tree:"),
    ("with the switch on an agent's command needs no card", "", ["command: echo free", "not asked: Never Ask is on", '"Agents never ask"', "end: exit status 0", "ran a command without asking: echo free"], 0, *CLAUDE, "run:bloodcode.agent.neverAsk", tools(["run_in_terminal", {"command": "echo free"}]), "tree:"),
    ("with the switch on and silent there is no notice", "", ["command: echo free", "not asked: Never Ask is on", '"Agents never ask, silent"', "end: exit status 0", "not:ran a command without asking"], 0, *CLAUDE, "run:bloodcode.agent.silent", "run:bloodcode.agent.neverAsk", tools(["run_in_terminal", {"command": "echo free"}]), "tree:"),
    ("an agent that was quit starts again for the next prompt", "", ["text: small, default, session 1, text"], 0, "run:bloodcode.agent.choose", "take:0", "run:bloodcode.agent.quit", "model?"),
]
CASES += [(name, "refuse" if "refused" in name else say or "allow", "", *rest) for name, say, *rest in OWN]
bad = 0


class Nameless(http.server.ThreadingHTTPServer):
    """It does not look up its own name, for which macOS can ask whether Python may use the local network."""
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def registry(folder):
    """A list of agents on this computer, with one file that fits its checksum and one that does not."""
    place = pathlib.Path(folder, "registry")
    (place / "bin").mkdir(parents=True)
    agent = place / "bin/agent"
    agent.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{root}/tests/fake_agent.py" --full\n')
    agent.chmod(0o755)
    # Added once when the list had no checksum for it. That must not pass for the file that the list names now.
    shutil.copytree(place / "bin", pathlib.Path(folder, "keep/added/swapped/1.0.0/bin"))
    with tarfile.open(place / "a.tar.gz", "w:gz") as out: out.add(agent, "bin/agent")
    server = Nameless(("127.0.0.1", 0), type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None, "__init__": lambda self, *a: http.server.SimpleHTTPRequestHandler.__init__(self, *a, directory=str(place))}))
    at = f"http://127.0.0.1:{server.server_port}"
    system = "darwin-aarch64" if sys.platform == "darwin" else "linux-x86_64"
    def entry(name, sum): return {"id": name.lower(), "name": name, "version": "1.0.0", "description": "Stands in", "authors": ["Us"], "license": "MIT", "distribution": {"binary": {system: {"archive": at + "/a.tar.gz", "cmd": "./bin/agent", "sha256": sum}}}}
    (place / "list.json").write_text(json.dumps({"version": "1.0.0", "agents": [entry("Listed", hashlib.sha256((place / "a.tar.gz").read_bytes()).hexdigest()), entry("Swapped", "0" * 64)]}))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return at + "/list.json"


def check(number, name, choice, say, wants, cards, *steps):
    own = number >= len(CASES) - len(OWN)
    with tempfile.TemporaryDirectory() as whole:
        # A worktree is made beside the folder.
        folder = os.path.join(whole, "open")
        os.mkdir(folder)
        file = pathlib.Path(folder, "hello.ts")
        file.write_text("export const hello = 'world';\n")
        if "tool server" in name:
            file.parent.joinpath(".vscode").mkdir()
            file.parent.joinpath(".vscode/mcp.json").write_text('{"servers": {"db": {"command": "db-tools", "args": ["--key", "${env:HOME}"]}, "bloodcode": {"command": "x"}}} // mine')
        if "shared server file" in name:
            file.parent.joinpath(".vscode").mkdir()
            file.parent.joinpath(".vscode/mcp.json").write_text('{"servers": {"db": {"command": "db-tools"}}}')
            file.parent.joinpath(".mcp.json").write_text('{"mcpServers": {"db": {"command": "other"}, "docs": {"command": "${BLOODCODE_NOT_SET:-docs-tools}"}}}')
        if "tool's page" in name:
            web = "on the web" in name and {"type": "http", "url": fake_app_server.behind_a_sign_in() if "after a sign-in" in name else fake_app_server.serve(signs_in="sign-in" in name)[1], "headers": {"X-Key": "k"}}
            file.parent.joinpath(".mcp.json").write_text(json.dumps({"mcpServers": {"charts": web or {"command": sys.executable, "args": [f"{root}/tests/fake_app_server.py"], "env": {"WHO": "é"}}}}))
        if "input server" in name:
            file.parent.joinpath(".vscode").mkdir()
            file.parent.joinpath(".vscode/mcp.json").write_text('{"inputs": [{"id": "key", "type": "promptString", "description": "API key", "password": true}], "servers": {"vault": {"command": "vault", "env": {"KEY": "${input:key}"}}}}')
        if "with events" in name or "events show" in name:
            file.parent.joinpath(".vscode").mkdir()
            file.parent.joinpath(".vscode/mcp.json").write_text(json.dumps({"servers": {"mail": {"url": fake_events.serve(), "headers": {"X-Key": "k"}} if "on the web" in name else {"url": fake_events.serve_older()} if "sign-in" in name else {"command": sys.executable, "args": [f"{root}/tests/fake_events.py"]}}}))
        if "a command changed" in name or "its change is undone" in name:
            subprocess.run(["git", "init", "-q", folder], check=True)
        if "the commit message" in name:
            for args in (["init", "-q", "-b", "main"], ["add", file.name], ["-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false", "commit", "-qm", "first"]): subprocess.run(["git", "-C", folder, *args], check=True)
            file.write_text(file.read_text().replace("world", "everyone"))
        if "one change shows" in name or "look at a change" in name:
            now = file.read_text()
            file.write_text(now.replace("world", "there"))
            subprocess.run(f"git init -q . && git add {file.name}", shell=True, cwd=folder, check=True)
            file.write_text(now)
        if "conflict" in name: file.write_text("one\n<<<<<<< HEAD\ntwo\n=======\nthree\n>>>>>>> topic\n")
        if "three versions" in name:
            at = lambda text: file.write_text(f"one\n{text}\nthree\n")
            def told(*args, good=True): assert (subprocess.run(["git", "-C", folder, "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false", *args], capture_output=True).returncode == 0) == good
            told("init", "-q", "-b", "main"); at("two"); told("add", file.name); told("commit", "-qm", "1"); told("checkout", "-qb", "topic")
            at("TWO topic"); told("commit", "-qam", "2"); told("checkout", "-q", "main"); at("TWO main"); told("commit", "-qam", "3"); told("merge", "-q", "topic", good=False)
        if "next change" in name: file.write_text("const oldName = 1;\n\n\n\nexport function f() {\n    return oldName;\n}\n")
        if "setting without an effect" in name:
            file.write_text("if (a) {\n  b()\n}\n")
            file.parent.joinpath(".vscode").mkdir(exist_ok=True)
            file.parent.joinpath(".vscode/settings.json").write_text('{"editor.tabSize": 8}')
        if "linked checkout" in name:
            kept = pathlib.Path(whole, "first/.git/worktrees/open")
            kept.mkdir(parents=True)
            (kept / "HEAD").write_text("ref: refs/heads/side-branch\n")
            pathlib.Path(folder, ".git").write_text(f"gitdir: {kept}\n")
        if "blame" in name:
            file.parent.joinpath(".vscode").mkdir(exist_ok=True)
            file.parent.joinpath(".vscode/settings.json").write_text('{"git.blame.editorDecoration.enabled": true}')
            for args in (["init", "-q", "-b", "main"], ["config", "user.name", "Ada"], ["config", "user.email", "t@example.test"], ["add", file.name], ["-c", "commit.gpgsign=false", "commit", "-qm", "first"]): subprocess.run(["git", "-C", folder, *args], check=True)
        if "worktree" in name or "Apple's container" in name or "into a container" in name:
            pathlib.Path(folder, "large").write_bytes(os.urandom(100_000))
            pathlib.Path(folder, ".gitattributes").write_text("lines text eol=crlf\n")
            edited = {"edited": b"as committed\n" * 5000, "lines": b"as committed\r\n" * 5000}
            for f, text in edited.items(): pathlib.Path(folder, f).write_bytes(text)
            # Without a name of its own, Git looks up the computer's for each worktree.
            for args in (["init", "-q"], ["config", "user.name", "t"], ["config", "user.email", "t@example.test"], ["add", "-A"], ["-c", "commit.gpgsign=false", "commit", "-qm", "first"]): subprocess.run(["git", "-C", folder, *args], check=True)
        if "on its branch" in name:
            # Changes that only the text shows: the length and the time are as before.
            for f, text in edited.items():
                was = os.stat(f"{folder}/{f}")
                pathlib.Path(folder, f).write_bytes(text.replace(b"as", b"AS"))
                os.utime(f"{folder}/{f}", ns=(was.st_atime_ns, was.st_mtime_ns))
        programs = pathlib.Path(folder, "programs")
        programs.mkdir()
        signs = f' --signed-in "{programs}/signed-in"' if name.startswith("an agent") and "sign-in" in name else ""
        agent = programs / "claude-agent-acp"
        agent.write_text(f'#!/bin/sh\n: > "{programs}/started"; exec "{sys.executable}" "{root}/tests/fake_agent.py" --full{signs} "$@"\n')
        agent.chmod(0o755)
        if "waits for trust" in name:
            pathlib.Path(folder, ".claude").mkdir()
            for word in ("claude-agent-acp", "my-agent"):
                (programs / word).write_text(f'#!/bin/sh\necho {word} >> "{programs}/starts"\nexec "{sys.executable}" "{root}/tests/fake_agent.py" --full\n')
                (programs / word).chmod(0o755)
        # Starts it only when the words come as they were typed.
        npx = programs / "npx"
        npx.write_text(f'#!/bin/sh\n[ "$*" = "@agentclientprotocol/claude-agent-acp@1" ] && exec "{agent}"\nexit 1\n')
        npx.chmod(0o755)
        if "Apple's container" in name:
            # One whose service is off.
            (programs / "container").write_text("#!/bin/sh\nexit 1\n")
            (programs / "container").chmod(0o755)
            if shutil.which("node"): (programs / "node").symlink_to(shutil.which("node"))
        # Stands for the browser.
        browser = programs / "xdg-open"
        browser.write_text(f'#!/bin/sh\nexec "{sys.executable}" -c "import sys, urllib.request as r; r.build_opener(r.ProxyHandler({{}})).open(sys.argv[1]).read()" "$1"\n')
        browser.chmod(0o755)
        freehand = programs / "freehand"
        freehand.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{root}/tests/fake_freehand.py" "$@"\n')
        freehand.chmod(0o755)
        # A hook of the person's own, which needs a program that only their PATH has.
        freehand.with_name("their-check").write_text("#!/bin/sh\nexit 0\n")
        freehand.with_name("their-check").chmod(0o755)
        (programs / "config.json").write_text('{"provider": "anthropic", "model": "claude-mythos", "hooks": {"pre_bash": ["their-check"]}}')
        if "a sign-in failed" in name: (programs / "signed-in.no").touch()
        if "too old" in name: (programs / "version").write_text("0.1.3")
        if "own sign-in to Copilot" in name:
            (programs / "config.json").write_text('{"provider": "chatgpt", "hooks": {"pre_bash": ["their-check"]}}')
            (programs / "copilot-sdk").mkdir()
            (programs / "copilot-status.json").write_text('{"authenticated": true}')
        elif "without a sign-in" not in name: (programs / "auth.json").write_text('{"api_keys": {"ANTHROPIC_API_KEY": "k"}}')
        # It starts BloodCode's plugin, as the real one does before a conversation opens. A first version knows no such plugins.
        opencode = programs / "opencode"
        starts = ":" if "first version" in name else 'case $OPENCODE_CONFIG_CONTENT in *opencode/asks*) printf here > "$BLOODCODE_ASKS";; esac'
        # Its first start has an old list of models, and its plugin says so a moment later.
        if "old list" in name: starts += f'''\nif [ -e "{programs}/has-list" ]; then export FAKE_MODELS="opencode/new-free"; else : > "{programs}/has-list"; export FAKE_MODELS="opencode/gone-free"; (sleep 1; printf -- '- opencode/gone-free\\n+ opencode/new-free\\n.' > "$BLOODCODE_ASKS.models") & fi'''
        opencode.write_text(f'#!/bin/sh\n[ "$1" = acp ] || exit 1\n{starts}\nexec "{sys.executable}" "{root}/tests/fake_agent.py" --full\n')
        opencode.chmod(0o755)
        if "already installed" in name:
            goose = programs / "goose"
            goose.write_text(f'#!/bin/sh\n[ "$1" = acp ] || exit 1\nexec "{sys.executable}" "{root}/tests/fake_agent.py" --full\n')
            goose.chmod(0o755)
        if name.endswith(": copilot"):
            # Without these words the real one opens its own screen.
            copilot = programs / "copilot"
            copilot.write_text(f'#!/bin/sh\n[ "$1" = --acp ] && [ "$#" = 2 ] || exit 1\nexec "{sys.executable}" "{root}/tests/fake_agent.py" --full\n')
            copilot.chmod(0o755)
        server = programs / "copilot-language-server"
        server.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{root}/tests/fake_suggest.py"\n')
        server.chmod(0o755)
        path = f"{programs}:/usr/bin:/bin" if own else os.environ["PATH"]
        shot = out / f"case{number}.png"
        command = [bloodcode, "--shell", shell, "--integration", str(root / "shell"), "--shot", str(shot), "--say", say, "--choose", choice, *(x for s in steps for x in ("--again", s)), *(["--agents", registry(folder), "--keep", str(pathlib.Path(folder, "keep"))] if "from the list" in name or "stress timeout" in name or "the switch on" in name else []), str(file), *(["--", *name.split(": ")[1].split()] if "given on the command line" in name else [] if own else ["--", sys.executable, str(root / "tests/fake_agent.py")])]
        began = time.strftime("%H:%M:%S")
        run = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=120, env={**{k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}, "PATH": path, **({"BLOODCODE_AGENT_ENGINE": "apple"} if "Apple's container" in name else {}), "FREEHAND_HOME": str(programs), "FAKE_VERSION": str(programs / "version")})
        ended = time.strftime("%H:%M:%S")
        asked = len(list(out.glob(f"case{number}.png.card*.png")))
        ok = run.returncode == 0 and all(w[4:] not in run.stdout if w.startswith("not:") else w in run.stdout for w in wants) and asked == cards and shot.stat().st_size > 0 and not pathlib.Path(folder, "ran").exists()
        if "waits for trust" in name:
            starts = (programs / "starts").read_text().split() if (programs / "starts").exists() else []
            right = [] if "gets a no" in name else ["my-agent"] if "another" not in name and name.endswith("my-agent") else ["claude-agent-acp"]
            if starts != right: ok = False; run.stderr += f"started: {starts}"
        added = pathlib.Path(folder, "keep/settings.json")
        if "from the list" in name: ok = ok and (added.exists() and '/keep/added/listed/1.0.0~' in added.read_text()) == ("added and asked" in name) and not [x for x in pathlib.Path(folder, "keep/added").iterdir() if x.name.startswith(".")]
        if ok and "on its branch" in name:
            tree = f"{folder}.worktrees/agent-claude"
            status = subprocess.run(["git", "-C", tree, "status", "--porcelain"], capture_output=True, text=True, check=True).stdout
            ok = not status and all(pathlib.Path(tree, f).read_bytes() == text for f, text in edited.items())
            if not ok: run.stderr += f"the worktree's files are not as committed\n{status}"
            # bzsh makes them as clones.
            elif sys.platform == "darwin" and os.path.basename(shell) == "bzsh":
                ok = place(f"{folder}/large") == place(f"{tree}/large")
                if not ok: run.stderr += "the worktree's files take space of their own"
        return ok, ("ok  " if ok else "FAIL") + f" {name} ({began} to {ended})" + ("" if ok else f"\n  exit {run.returncode}, {asked} cards\n{run.stdout}{run.stderr}")


with concurrent.futures.ThreadPoolExecutor(4) as pool:
    only = os.environ.get("ONLY", "")
    for ok, text in pool.map(lambda c: check(c[0], *c[1]), [c for c in enumerate(CASES) if only in c[1][0]]):
        print(text)
        bad += not ok
# After a restart a subscription goes on where it was, once the person says so in a folder that isn't trusted. What came before
# is left out, and what was lost is told.
if only in "events go on after a restart":
    with tempfile.TemporaryDirectory() as folder:
        (place := pathlib.Path(folder, "open")).mkdir()
        for name, text in [("hello.ts", "x\n"), (".vscode/mcp.json", json.dumps({"servers": {"mail": {"command": sys.executable, "args": [f"{root}/tests/fake_events.py"]}}})), ("programs/claude-agent-acp", f'#!/bin/sh\nexec "{sys.executable}" "{root}/tests/fake_agent.py" --full\n')]:
            place.joinpath(name).parent.mkdir(exist_ok=True)
            place.joinpath(name).write_text(text)
        place.joinpath("programs/claude-agent-acp").chmod(0o755)
        said = []
        for steps in [MAIL, ("until:once you trust this folder", "run:bloodcode.agent.resumeEvents", "until:event turns: 2")]:
            run = subprocess.run([bloodcode, "--shell", shell, "--integration", str(root / "shell"), "--shot", str(out / "restart.png"), "--say", "", "--choose", "allow", *(x for s in steps for x in ("--again", s)), "--keep", str(pathlib.Path(folder, "keep")), str(place / "hello.ts")], cwd=place, capture_output=True, text=True, timeout=60, env={**os.environ, "LOST": "1", "PATH": f"{place}/programs:/usr/bin:/bin"})
            said.append(run.stdout + run.stderr)
        kept = next(pathlib.Path(folder, "keep/events").glob("*.json"), None)
        ok = "Hello in in" in said[0] and "Hello 2 in in" in said[1] and "Hello in in" not in said[1] and "Some earlier events are missing" in said[1] and kept and '"e2"' in kept.read_text()
        print(("ok  " if ok else "FAIL") + " events go on after a restart" + ("" if ok else "\n" + "\n---\n".join(said)))
        bad += not ok
# The agents of a window are in the next one on the folder. Their programs start once the person goes on with one.
if only in "agents are there after a restart":
    with tempfile.TemporaryDirectory() as folder:
        (place := pathlib.Path(folder, "open")).mkdir()
        (programs := pathlib.Path(folder, "programs")).mkdir()
        place.joinpath("hello.ts").write_text("x\n")
        programs.joinpath("claude-agent-acp").write_text(f'#!/bin/sh\necho started >> "{folder}/starts"\nexec "{sys.executable}" "{root}/tests/fake_agent.py" --full\n')
        programs.joinpath("claude-agent-acp").chmod(0o755)
        said, starts = [], []
        for steps in [("run:bloodcode.agent.choose", "take:0", "say-it?", "run:bloodcode.agent.another", "take:0", "again?"), ("run:workbench.action.chat.open", "tree:"), ("run:bloodcode.agent.previous", "run:bloodcode.agent.goOn", "and now?")]:
            run = subprocess.run([bloodcode, "--shell", shell, "--integration", str(root / "shell"), "--shot", str(out / f"agents{len(said)}.png"), "--say", "", "--choose", "allow", *(x for s in steps for x in ("--again", s)), "--keep", str(pathlib.Path(folder, "keep")), str(place)], cwd=place, capture_output=True, text=True, timeout=60, env={**os.environ, "PATH": f"{programs}:/usr/bin:/bin"})
            said.append(run.stdout + run.stderr)
            starts.append(pathlib.Path(folder, "starts").read_text().count("started"))
        row = ["agents: Claude Stand.Rests, Claude 2 Stand.Rests here", "agents: Claude Stand.Rests, Claude 2 Stand.Rests here", "agents: Claude Stand.Rests here"]
        ok = starts == [2, 2, 3] and all(r in s for r, s in zip(row, said)) and '"Recent"' in said[1] and '"again?"' in said[1] and "Why does it fail?" in said[2] and "and now?" in said[2]
        print(("ok  " if ok else "FAIL") + " agents are there after a restart" + ("" if ok else f"\n{starts}\n" + "\n---\n".join(said)))
        bad += not ok
# A clone that needs an answer. The window runs in a terminal, where `ssh` would ask, and wait for someone to look there.
with tempfile.TemporaryDirectory() as place:
    import fcntl, pty, termios
    asker = pathlib.Path(place, "ssh")
    asker.write_text("#!/bin/sh\nif (echo 'Are you sure?' > /dev/tty) 2> /dev/null; then read yes < /dev/tty; fi\necho 'Host key verification failed.' >&2\nexit 255\n")
    asker.chmod(0o700)
    ours, theirs = pty.openpty()
    steps = ["with:git.clone " + json.dumps({"url": "ssh://git@host.example.test/a.git", "parentPath": place}), "until:was not cloned"]
    run = subprocess.run([bloodcode, "--shell", shell, "--integration", str(root / "shell"), "--shot", str(out / "asks.png"), "--say", "", *(x for s in steps for x in ("--again", s)), place], stdin=theirs, capture_output=True, text=True, timeout=120,
        env={**os.environ, "GIT_SSH_COMMAND": str(asker)}, start_new_session=True, preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
    os.set_blocking(ours, False)
    try:
        asked = os.read(ours, 4096)
    except OSError:
        asked = b""
    said = run.stdout + run.stderr
    ok = "a was not cloned: Host key verification failed." in said and "git ls-remote ssh://git@host.example.test/a.git" in said.replace("'", "") and not asked
    print(("ok  " if ok else "FAIL") + " a clone that needs an answer says so, and asks nobody in the terminal" + ("" if ok else f"\n{asked}\n{said}"))
    bad += not ok
# A second `bloodcode` gives its file to the window that is open, and ends without one of its own.
name = "a second bloodcode gives its file to the window that is open"
with tempfile.TemporaryDirectory() as folder:
    place = pathlib.Path(folder)
    for part in ["keep", "here"]: (place / part).mkdir()
    (place / "here" / "first.txt").write_text("first\n")
    (place / "here" / "second.txt").write_text("second words\n")
    start = [bloodcode, "--shell", shell, "--integration", str(root / "shell"), "--keep", str(place / "keep")]
    window = subprocess.Popen([*start, "--shot", str(place / "shot.png"), "--say", "", *(x for s in ["until:open: second.txt", "type:brave ", "run:workbench.action.files.save"] for x in ("--again", s)), str(place / "here")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = time.time() + 30
    while time.time() < end and not list((place / "keep" / "windows").glob("*/stay.json")): time.sleep(0.1)
    try: second = subprocess.run([*start, str(place / "here" / "second.txt")], capture_output=True, text=True, timeout=20, env={k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")})
    except subprocess.TimeoutExpired: second = None
    said = window.communicate(timeout=120)[0]
    ok = second and second.returncode == 0 and (place / "here" / "second.txt").read_text() == "brave second words\n"
    print(("ok  " if ok else "FAIL") + f" {name}" + ("" if ok else f"\n{second}\n{said}"))
    bad += not ok
# An agent in a container gets no tool for the window. Agents start the program itself, which Homebrew's command of that name only calls.
installed = pathlib.Path(bloodcode).resolve().parent.parent / "libexec" / "bloodcode"
program = str(installed) if installed.exists() else bloodcode
asks = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}}, {"method": "notifications/initialized"}, {"id": 2, "method": "tools/list"}]
for name, more, wanted in [("an agent here gets the window tool", [], True), ("an agent in a container does not", ["boxed"], False)]:
    run = subprocess.run([program, "--terminal-tool", str(out / "none.sock"), "_x", *more], input="".join(json.dumps({"jsonrpc": "2.0", **a}) + "\n" for a in asks), capture_output=True, text=True, timeout=60)
    ok = "run_in_terminal_x" in run.stdout and ("window_x" in run.stdout) == wanted
    print(("ok  " if ok else "FAIL") + f" {name}" + ("" if ok else f"\n{run.stdout}{run.stderr}"))
    bad += not ok
sys.exit(bad > 0)
