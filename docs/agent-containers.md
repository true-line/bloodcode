# Agents in containers

"Agent: Start Another Agent" can put an agent into a container of its own. It needs [Apple's `container`](https://github.com/apple/container)
1.0 or newer on macOS 26, or Docker, and a folder with a Git repository. The first one takes a few minutes, because the image is built then.

It is a choice for each agent. One that you start in this folder or in a worktree runs on this Mac as before. "Move into a container" on
the agent's page, or "Agent: Move Into a Container", starts it again in there: with all the files of its worktree, or with a copy of the last commit
if it had none. It does not know the earlier conversation then.

When the service of Apple's `container` is off, the panel has a button that starts it and goes on. That also installs the Linux kernel that
`container` recommends, if there is none. The builder that `container` starts for the image is stopped after it, unless it ran before or is in use. Agents that start at the same time, also in other windows, build one image after the other and share it when it is the same. Whatever goes wrong, "Try again" keeps the agent and its worktree.

## How to tell where an agent runs

- An agent in a container has a faint broken line around the letter of its program. Its terminal has a box with the same line in the
  list of terminals.
- The panel says "On this Mac", "On this Mac, own worktree" or "In a container". "Agent: Switch Between Words and Icons for
  Where It Runs" shows an icon instead (`bloodcode.agent.place`, `words` or `icons`). A click shows what the agent can reach, and the name that
  the container has in `container ls` while the agent runs.
- A card always says in words whether something runs in the container or on this Mac, and whether the network there is limited. For a web page
  it says before you allow it that the limited network will block it, and the conversation says so afterwards.

## What it gets

- A Git worktree of its own, at the same path as outside, and its branch. "Changes" and "Bring here" in the agent panel
  look at its work and bring it into the open folder.
- The commits of the repository, which it can only read. Its own commits stay in the container. Only its files come out.
- A terminal in the container, which you can use too. Its commands ask on a card as always.
- A sign-in of its own. BloodCode asks for it once, has a button that leads to it, and keeps it in the keychain:

| Agent | Sign-in |
|---|---|
| Claude | The token that `claude setup-token` prints. It lasts a year |
| FreeHand | An Anthropic API key |
| Copilot | A fine-grained GitHub token with the permission "Copilot Requests" |

  "Agent: Change the Sign-in for Containers" replaces it. Without one, the agent offers its own sign-in in the container.

The first container builds an image. If Apple's image builder says nothing for five minutes, BloodCode ends the build, restarts the
builder unless something else builds with it, and tries once more.

The container stays as long as its worktree, and stops when the agent or BloodCode ends. An agent from `agent_servers` runs in one too, if the
image has its program.

## What it protects, and what it does not

The agent and its commands can't see or change any other file of your computer, your keychain, your SSH keys or your
settings for agents. They have no rights over the system in the container, and Docker itself is out of reach.

- **What the agent writes can still run on your computer**, when you run it there: a build script, a test, a task. Look at the changes
  before you bring them over, and before you open the worktree in a window and trust it.
- **It can send away what it sees**: the project with its whole history, and its own sign-in. "In a container, limited
  network" only lets it reach the servers of its model, over HTTPS. The web search of its provider runs on those servers, so it still works. That makes it much harder, but not impossible, because those servers take
  text from anyone.
- **It reaches neither your computer nor the devices near it**, with and without that limit: no local servers, no router, no printer.
  The container has no network. BloodCode carries its connections, and refuses each address that is not on the internet after it has looked up the
  name. Programs need to know proxies for that, as Git over HTTPS, npm, pip and curl do. SSH doesn't work.
- **BloodCode's tools for it stay inside.** They run commands in the container's terminal, read that terminal and type into it. It can't see your open folder,
  your unsaved text or your other terminals, and it can't write to your clipboard. Tools of extensions and tool servers run on your computer, so it
  gets none.
- **It sees what you give it**: your messages, and the files, selections and terminal output that you add to them.
- **Extensions hear nothing of its files** while your own folder is open, because a linter or a Git extension can run what lies
  beside a file. In a window with the worktree itself they do, once you trust it.
- With Apple's `container` each agent has a small virtual machine of its own, with up to 4 GB of memory. An
  empty one takes about 540 MB of the Mac's, measured with version 1.8.0. Docker's containers share a kernel, on a Mac
  that of Docker's virtual machine.

FreeHand never asks before a command. In a container, as outside, the only `bash` it finds is BloodCode's, so each command has its card and runs in
the container's terminal. Your own FreeHand settings and hooks stay outside, because they name programs of your computer. So does the model that
they name: a container starts with FreeHand's own choice for Anthropic. The panel reads it from the container and shows it before anything is
sent, or says that it is not known. A click on it picks another one, which BloodCode keeps for that container.

## Settings

Only your own settings file counts for these, never that of a folder.

| Setting | |
|---|---|
| `bloodcode.agent.startsIn` | What the list offers first for one more agent: `mac`, `worktree`, `container` or `limited` |
| `bloodcode.agent.container.engine` | `apple` or `docker`. Without it BloodCode takes Apple's `container` on a Mac that has it, and else Docker. A container stays with the program that made it |
| `bloodcode.agent.container.image` | The image to start from, `node:24-bookworm-slim` if there is none. It needs Node 22 or newer. Programs that are missing are added with `apt` and `npm` |
| `bloodcode.agent.container.hosts` | More that it may reach, such as `["registry.npmjs.org", "*.example.com", "localhost:5432"]`. A name without a star can also be on your computer or near it. `localhost` with a port shows as the same port in the container, for a database for example. With a limited network, a name without a port means HTTPS |

## How it works

`tools/agentbox/box.mjs` makes and runs the container. The agent speaks the Agent Client Protocol over `docker exec -i`, so
no port is open. Its tool server is a small program that passes everything to BloodCode's own, over a second `docker exec`, and the
network goes the same way. `tests/agentbox.py` runs all of it, and tries to get out. A new
container that has a network, or that can write what it should only read, is deleted and not used.
