# Dev containers

"Dev Containers: Reopen in Container" starts what `.devcontainer/devcontainer.json` describes, and the window works in there: terminals, tasks,
Git and the extensions that are needed inside. Before a start you see what it runs on your computer, which folders it gets, and what it asks for.

It needs Docker, or [Apple's `container`](https://github.com/apple/container) 1.0 or newer on macOS 26. BloodCode takes Docker if both are there, because that can do more. The setting
`dev.containers.dockerPath` names another one, such as `container`. Only your own settings count for that, not those of the folder.

## With Apple's container

When its service is off, the question before the start says that it will be started. That also installs the Linux kernel that `container`
recommends, if there is none. A container has the name of the folder and a few letters, as `container ls` shows it. It gets 4 GB of memory,
or more if `hostRequirements.memory` says so.
A start that waits for a download names the server after a few seconds, because a firewall may be asking about it. After two minutes it gives up.
A start that prints nothing for five minutes is mentioned once, with a button that stops it. BloodCode never stops it by itself, because a build step can be silent for long.
The image that was built for a folder stays, so that the next start is quick. `container image list` shows it as `vsc-` and the name of the folder.
Images for dev containers and for agents are built one after the other, also in other windows, because its builder loses files otherwise.

Some of what a project can ask for does not exist there. BloodCode names it and starts nothing:

- Docker Compose (`dockerComposeFile`)
- `privileged`, and a graphics card
- a mount of a single file, because that would share the whole folder that it is in
- other options of Docker in `runArgs` and `build.options` that it has nothing for, such as `--network=host`, `--device` or `--hostname`

Docker inside of the container does not work either, because it needs `privileged`. A project that needs one of these works with Docker.
A folder with a colon, a comma or a quote in its name does not work.
