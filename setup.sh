#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

dependency() {
    local dir=$1 url=$2 revision=$3
    if [[ ! -e $dir ]]; then git clone --no-checkout "$url" "$dir"; fi
    if [[ $(git -C "$dir" rev-parse HEAD) != "$revision" || ! -f "$dir/.git/mech5950-ready" ]]; then
        git -C "$dir" switch --detach "$revision"
        touch "$dir/.git/mech5950-ready"
    fi
}

dependency .reference-gr07 https://github.com/analogicus/jnw_gr07_sky130a.git 3e51957e43f1c15b002705a20bd43e0b349a7075
dependency cpdk https://github.com/wulffern/cpdk.git 3e13caebb3f793640ad37fb4a0366e492ecc3ed2
dependency tech_sky130A https://github.com/wulffern/tech_sky130A.git 7fcc942993f5099b0121066a548f1e9e6cb77b32
dependency jnw_atr_sky130a https://github.com/analogicus/jnw_atr_sky130A.git 35fbb50fbd095e2618e7dbcf616662c46bdfdd36
dependency jnw_tr_sky130a https://github.com/analogicus/jnw_tr_sky130A.git f1b7809ae86886694ff243b163c28d8783458a53

cp -an .reference-gr07/design .reference-gr07/work jnw_gr07_wearable/
ln -sfn ../tech_sky130A jnw_gr07_wearable/tech
for cell in ATR TR; do
    library="JNW_${cell}_SKY130A"
    package="jnw_${cell,,}_sky130a"
    ln -sfn "../../$package/design/$library" "jnw_gr07_wearable/design/$library"
done

engine=/mnt/wsl/docker-desktop/cli-tools/usr/bin/docker
if [[ ! -x $engine ]]; then engine=docker; fi
image=wulffern/aicex:24.04_0.1.6
"$engine" image inspect "$image" >/dev/null 2>&1 || "$engine" pull "$image"
if [[ ! -x .gr07-venv/bin/python ]]; then
    "$engine" run --rm --user "$(id -u):$(id -g)" --env HOME=/tmp \
        --mount "type=bind,source=$(pwd -P),target=/work" --entrypoint /bin/bash "$image" -c \
        'python3 -m venv /work/.gr07-venv && /work/.gr07-venv/bin/python -m pip install matplotlib==3.10.7 PyYAML==6.0.3'
fi
bash gr07-final/run-in-docker.sh /work/.gr07-venv/bin/python -c 'import matplotlib, yaml; print("PTAT replay environment ready")'
