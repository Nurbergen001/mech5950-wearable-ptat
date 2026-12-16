#!/usr/bin/env python3
"""Adapt the GR07 layout with a guarded two-segment sensing resistor."""

import argparse
from pathlib import Path
import re


BODY = "wearable_ptat_res_body"
PAIR = "wearable_ptat_res_pair"
TOP = "wearable_ptat_core"


def new_body(source, length):
    # The RES2 ppoly strips measure 7.36 µm after accounting for their
    # existing contacts. Move both lower contacts together, keeping pad pitch.
    shift = round((7.36 - length) / .005)
    if abs(7.36 - length - shift * .005) > 1e-6:
        raise ValueError("Resistor length is off the 5 nm layout grid")
    body = source.replace("magscale 1 1", "magscale 1 2")

    def rectangle(match):
        x1, y1, x2, y2 = [int(value) for value in match.groups()]
        yy1 = 2 * y1 + (shift if y1 <= 300 else 0)
        yy2 = 2 * y2 + (shift if y2 <= 300 else 0)
        return f"rect {2*x1} {yy1} {2*x2} {yy2}"

    body = re.sub(r"^rect (-?\d+) (-?\d+) (-?\d+) (-?\d+)$", rectangle, body, flags=re.M)

    def label(match):
        x1, y1, x2, y2 = [2 * int(value) for value in match.groups()[:4]]
        return f"flabel locali s {x1} {y1} {x2} {y2} {match[5]}"

    body = re.sub(r"^flabel locali s (-?\d+) (-?\d+) (-?\d+) (-?\d+) (.*)$", label, body, flags=re.M)
    return body.replace("FIXED_BBOX 0 0 324 1320", "FIXED_BBOX 0 0 648 2640")


def new_top(source):
    # Keep the established VINP contact at old x4/P and the bank emitter
    # contact at old x7/N. Remove the links whose only purpose was x4/N→x6/P
    # and x6/N→x7/P. Coordinates are in 5 nm units (magscale 1 2).
    obsolete = {
        "viali": {"364 -4280 604 -4040", "380 -7880 620 -7640", "3868 -7880 4108 -7640",
                  "5164 -7880 5404 -7640"},
        "metal1": {"180 -4040 620 -4020", "180 -4280 364 -4040", "604 -4280 620 -4040",
                   "180 -4300 620 -4280", "180 -7620 420 -4300", "180 -7640 640 -7620",
                   "180 -7880 380 -7640", "620 -7880 640 -7640", "180 -7900 640 -7880",
                   "3860 -7640 4120 -7620", "5140 -7640 5420 -7620", "3860 -7880 3868 -7640",
                   "4108 -7880 5164 -7640", "5404 -7880 5420 -7640", "3860 -7900 4120 -7880",
                   "5140 -7900 5420 -7880"},
    }
    route = {
        "viali": ["3436 -4256 3628 -4064"],
        "metal1": ["3408 -4300 3656 -4020", "3412 -7880 3652 -4300", "3652 -7880 8668 -7640"],
    }
    old_chain = r"^use JNWTR_RPPO16  (x4|x6|x7)\b[^\n]*\n(?:timestamp [^\n]*\n)?transform [^\n]*\nbox [^\n]*\n"
    source, removed = re.subn(old_chain, "", source, flags=re.M)
    if removed != 3:
        raise ValueError("Expected the three revision-2 resistor blocks")
    output = []
    layer = ""
    for line in source.splitlines():
        if line.startswith("<< "):
            layer = line[3:-3]
            if layer == "labels":
                output.extend([f"use {PAIR}  ptat_res_pair", "transform 1 0 3024 0 1 -7200",
                               "box 0 0 1448 3440"])
            output.append(line)
            output.extend(f"rect {coords}" for coords in route.get(layer, ()))
        elif not line.startswith("rect ") or line[5:] not in obsolete.get(layer, ()):
            output.append(line)
    return "\n".join(output) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("resistor_library", type=Path)
    parser.add_argument("--length", type=float, required=True)
    args = parser.parse_args()
    old_body = (args.resistor_library / "JNWTR_RES2.mag").read_text()
    old_pair = (args.resistor_library / "JNWTR_RPPO2.mag").read_text()
    old_top = (args.design / "temp_to_current_rev2.mag").read_text()
    edits = {BODY: new_body(old_body, args.length),
             PAIR: old_pair.replace("use JNWTR_RES2 XA1", f"use {BODY} XA1"),
             TOP: new_top(old_top)}
    for cell, source in edits.items():
        target = args.design / f"{cell}.mag"
        with target.open("x") as file:
            file.write(source)


if __name__ == "__main__":
    main()
