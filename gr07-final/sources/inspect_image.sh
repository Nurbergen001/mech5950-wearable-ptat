#!/usr/bin/env bash
set -eu
out=/work/gr07-final
{
    for tool in xschem ngspice magic netgen klayout; do command -v "$tool" || true; done
    xschem --version
    ngspice --version
    printf 'puts [magic::version]\nquit -noprompt\n' | magic -dnull -noconsole -rcfile /dev/null | head -35
    if command -v klayout >/dev/null; then klayout -v; fi
    python3 --version
    ls -ld "$PDKPATH"; readlink -f "$PDKPATH"
    head -30 "$PDKPATH/.config/nodeinfo.json" 2>/dev/null || true
    grep -n -E '^\.lib|^\.include' "$PDKPATH/libs.tech/ngspice/sky130.lib.spice" | head -60 || true
    cat /work/tech_sky130A/xschem/xschemrc
    cat /work/.gr07-ngspice/.spiceinit
    find "$PDKPATH/libs.tech/xschem" -name '*res_high_po*.sym' -print -exec head -80 {} \;
} > "$out/toolchain.txt" 2>&1
cd /work/jnw_gr07_wearable/work
make xsch CELL=temp_to_current_rev2 > "$out/reference/xschem_rev2.log" 2>&1
cp xsch/temp_to_current_rev2.spice "$out/sources/"
