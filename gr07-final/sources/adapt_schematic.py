#!/usr/bin/env python3
"""Adapt the revision-2 Xschem current core to two discrete high-poly segments."""

import argparse
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("--length", type=float, required=True)
    parser.add_argument("--ratio", type=int, required=True)
    args = parser.parse_args()
    source = (args.design / "temp_to_current_rev2.sch").read_text()
    obsolete = {
        "110 160 140 160", "220 160 240 160", "320 160 340 160", "420 160 420 250",
        "320 250 340 250", "220 250 240 250", "110 250 140 250", "270 370 470 370",
        "470 200 470 370", "380 200 470 200", "280 200 380 200", "180 200 280 200",
        "140 250 220 250", "180 180 180 200", "340 250 420 250", "240 250 320 250",
        "280 180 280 200", "380 180 380 200", "110 370 270 370",
    }
    result = []
    for line in source.splitlines():
        if line.startswith("N ") and line.split(" {", 1)[0][2:] in obsolete:
            continue
        if line.startswith("C {JNW_TR_SKY130A/JNWTR_RPPO16.sym}"):
            continue
        if line.startswith("C {devices/res_ac.sym}"):
            result += [
                "N 110 160 145 160 {lab=VINP}", "N 145 60 145 160 {lab=VINP}",
                "N 110 60 145 60 {lab=VINP}", "N 145 60 240 60 {lab=VINP}",
                "N 240 60 240 100 {lab=VINP}", "N 240 160 240 180 {lab=PTAT_TAP}",
                "N 240 240 240 250 {lab=V_diode}", "N 110 250 240 250 {lab=V_diode}",
                "N 205 130 220 130 {lab=VSS}", "N 205 210 220 210 {lab=VSS}",
                "N 110 370 140 370 {lab=VSS}",
            ]
        result.append(line)
    for index, position in enumerate((130, 210), 1):
        result += [f"C {{sky130_fd_pr/res_high_po.sym}} 240 {position} 0 0 {{name=RPTAT{index}",
                   f"W=0.36\nL={args.length:.3f}\nmodel=res_high_po\nspiceprefix=X\nmult=1\n}}",
                   f"C {{devices/lab_wire.sym}} 205 {position} 0 1 {{name=pbulk{index} sig_type=std_logic lab=VSS}}"]
    edited, count = re.subn(r"(name=Q2\nmodel=pnp_05v5_W3p40L3p40\nm=)8\n",
                            rf"\g<1>{args.ratio}\n", "\n".join(result) + "\n")
    if count != 1:
        raise RuntimeError("Cannot locate the Q2 area ratio")
    with (args.design / "wearable_ptat_core.sch").open("x") as output:
        output.write(edited)
    symbol = (args.design / "temp_to_current_rev2.sym").read_text()
    (args.design / "wearable_ptat_core.sym").write_text(symbol.replace("temp_to_current_rev2", "wearable_ptat_core"))


if __name__ == "__main__":
    main()
