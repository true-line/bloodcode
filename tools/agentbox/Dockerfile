# What agents run in. Everything that the base image has already is left as it is, so an image of your own can bring other
# versions. It needs Node 22 or newer, and apt when a program is missing.
ARG BASE=node:24-bookworm-slim
FROM $BASE
USER root
# Steps that can take long say that they go on, because box.mjs ends a build that says nothing for minutes.
RUN (while sleep 20; do echo 'Still working...'; done) & for p in git zsh rg curl ps less; do command -v $p >/dev/null || miss=1; done; [ -z "$miss" ] || \
	{ apt-get update && apt-get install -y --no-install-recommends git zsh ripgrep curl procps less ca-certificates && rm -rf /var/lib/apt/lists/*; }
# Only the agent that runs in it, because each one is large.
ARG AGENT
RUN (while sleep 20; do echo 'Still working...'; done) & case "$AGENT" in \
	claude) command -v claude-agent-acp >/dev/null || npm install -g --no-audit --no-fund @agentclientprotocol/claude-agent-acp@0.120.1 ;; \
	copilot) command -v copilot >/dev/null || npm install -g --no-audit --no-fund @github/copilot@1.0.129 ;; \
	freehand) command -v freehand >/dev/null || { apt-get update && apt-get install -y --no-install-recommends python3 python3-venv && rm -rf /var/lib/apt/lists/* && \
		python3 -m venv /opt/freehand && /opt/freehand/bin/pip install --no-cache-dir freehand-ai==0.2.2 && ln -s /opt/freehand/bin/freehand /usr/local/bin/freehand; } ;; \
	esac
# Files that the agent makes in the folder belong to the person, so it has the same number there.
ARG ID
RUN [ "$ID" = 0 ] || useradd -o -m -u "$ID" -d /home/agent -s /bin/zsh agent; mkdir -p /home/agent /bloodcode && chown "$ID" /home/agent /bloodcode
# Apple's container shows the top folder of a mount as root's, and Git would refuse to work in it.
RUN git config --system --add safe.directory '*'
COPY inside.mjs wire.mjs /opt/bloodcode/
COPY shell /opt/bloodcode/shell
# FreeHand runs what it finds as `bash` and never asks. It finds only ours, which passes each command to a card outside.
RUN [ "$AGENT" != freehand ] || { real=$(command -v freehand) && cd /opt/bloodcode && mkdir fence bin && ln -s "$(command -v git)" fence/git && \
	printf '#!/bin/sh\nexec %s /opt/bloodcode/inside.mjs bash "$@"\n' "$(command -v node)" >fence/bash && \
	printf '#!/bin/sh\nexport FREEHAND_HOME=$HOME/.freehand\nmkdir -p "$FREEHAND_HOME"\n[ -z "$BLOODCODE_FREEHAND" ] || printf %%s "$BLOODCODE_FREEHAND" >"$FREEHAND_HOME/config.json"\nexport BLOODCODE_PROGRAM=/opt/bloodcode/fence/bash FREEHAND_NO_UPDATE_CHECK=1 PATH=/opt/bloodcode/fence\nexec %s "$@"\n' "$real" >bin/freehand && \
	chmod 755 fence/bash bin/freehand; }
ENV PATH=/opt/bloodcode/bin:$PATH HOME=/home/agent DISABLE_AUTOUPDATER=1 COPILOT_AUTO_UPDATE=false GIT_TERMINAL_PROMPT=0
# There is no network but through this, and outside BloodCode decides what it reaches.
ENV HTTP_PROXY=http://127.0.0.1:3128 HTTPS_PROXY=http://127.0.0.1:3128 http_proxy=http://127.0.0.1:3128 https_proxy=http://127.0.0.1:3128 NO_PROXY=localhost,127.0.0.1,::1 no_proxy=localhost,127.0.0.1,::1 NODE_USE_ENV_PROXY=1
# Nobody gets more rights in there than they start with.
RUN find / -xdev -type f -perm /6000 -exec chmod a-s {} +
USER $ID
ENTRYPOINT []
CMD ["sleep", "infinity"]
