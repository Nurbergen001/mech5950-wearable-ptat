#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
engine=/mnt/wsl/docker-desktop/cli-tools/usr/bin/docker
if [[ ! -x $engine ]]; then engine=docker; fi
exec "$engine" run --pull=never --rm --user "$(id -u):$(id -g)" \
    --env HOME=/tmp --env PDK_ROOT=/opt/pdk/share/pdk --env PDKPATH=/opt/pdk/share/pdk/sky130A \
    --env SPICE_USERINIT_DIR=/work/.gr07-ngspice \
    --mount "type=bind,source=$project,target=/work,readonly" \
    --mount "type=bind,source=$project/gr07-final,target=/work/gr07-final" \
    --mount "type=bind,source=$project/jnw_gr07_wearable,target=/work/jnw_gr07_wearable" \
    --entrypoint /usr/bin/env --workdir /work wulffern/aicex:24.04_0.1.6 "$@"
