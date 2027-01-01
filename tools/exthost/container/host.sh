#!/bin/sh
# Starts the extension host in a dev container, after bringing over the extensions that it does not have yet.
#
#     sh host.sh DOCKER CONTAINER USER RUN NODE HOST_DIR EXTENSIONS_DIR STATE_DIR FOLDER
set -eu
docker=$1 id=$2 user=$3 run=$4 node=$5 host=$6 extensions=$7 state=$8 folder=$9
"$docker" exec -u root "$id" sh -c 'for d in "$2" "$3"; do mkdir -p "$d" && chown "$1" "$d"; done' - "$user" "$extensions" "$state"
"$docker" exec -u "$user" "$id" sh -c 'cd "$1" && mkdir -p global workspace logs kept' - "$state"
have=$("$docker" exec -u "$user" "$id" ls -1 "$extensions")
mkdir -p "$extensions"
cd "$extensions"
set --
for d in */; do
	d=${d%/}
	[ -d "$d" ] || continue
	printf '%s\n' "$have" | grep -Fqx -- "$d" || set -- "$@" "./$d"
done
if [ $# -gt 0 ]; then
	# Under another name first, so that a copy that was cut off is not taken for a whole one.
	COPYFILE_DISABLE=1 tar -cf - "$@" | "$docker" exec -i -u "$user" "$id" sh -c 'cd "$1" && rm -rf .half && mkdir .half && tar -xof - -C .half && mv .half/* . && rmdir .half' - "$extensions"
fi
exec "$docker" exec -i -u "$user" -w "$folder" "$id" "$run" "$node" "$host/container/relay.mjs" "$host/host.mjs"
