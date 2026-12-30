# BloodCode

A native editor written in [Blood](https://blood-lang.org/) that runs VS Code's extensions, with
[bzsh](https://github.com/true-line/bzsh) as its shell. The aim is VS Code's features in far less memory.

There is no editor to use yet. This repository holds the proofs for step 1 of [the plan](docs/plan.md).

| Folder | What it is |
| --- | --- |
| `exthost` | The wire format of VS Code's extension host |
| `workshell` | A shell session that a person and an AI agent can share |
| `textview` | The text editor: its buffer, keys and drawing |
| `shell` | The zsh startup file that marks where each command starts and ends |
| `probes` | Small programs that prove one risky part each |

## Build and test

Install the Blood version named in `workspace.blood`, then:

```sh
blood check
blood lint
blood test
blood build agentterm.main -o /tmp/agentterm
python3 tests/terminal.py /tmp/agentterm /opt/homebrew/opt/bzsh/bin/bzsh
```
