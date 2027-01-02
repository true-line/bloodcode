# An agent in your own terminal

An agent in BloodCode normally works in a terminal of BloodCode's. It can also work in one of yours, in the terminal app that you use anyway:

```sh
bloodcode terminal
```

BloodCode asks once whether the agent may use it. From then on the agent's commands run there, where you see them and can type as ever. Each command
still waits for its card in BloodCode, just as before.

- With several agents it asks which one. `bloodcode terminal Claude` names it. Each agent has its own terminal.
- The agent waits while something is typed at the prompt, and while a program of yours runs there, such as vim. After five minutes it is told that
  you are busy, and nothing ran.
- `exit` takes the terminal back. So does "Take back" above the conversation, or "Agent: Take Back Your Terminal". That also stops a command of the
  agent's that is running. Your shell stays, and the same command lends it again.
- If you close the terminal, the agent goes on in BloodCode's own. A command that was running counts as stopped. To come back, run
  `bloodcode terminal` in a new one. BloodCode doesn't ask again when that is from the same running terminal app and only one agent waits for it.
- If you close BloodCode, your shell stays.

## What to know

- It starts a new shell inside your terminal, so variables and functions that you typed in by hand and did not export are missing in it.
- This needs zsh or bzsh. With another shell you get the one that BloodCode uses.
- What was on screen before is not given to the agent.
- An agent in a container stays there.
- Only your own user can connect. A program that an agent started can't lend a terminal. One that has cut itself loose from the agent could get as far as
  the question, which names the program that shows the terminal. If you don't know that name, say no.
- Extensions don't see this terminal.
- A folder with the name `terminal` opens with `bloodcode ./terminal`.
