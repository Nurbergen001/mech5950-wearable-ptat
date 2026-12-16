#!/usr/bin/env python3
"""Screen physical SKY130 resistors and replay the generated schematic or PEX."""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
import math
import os
from pathlib import Path
import re
import subprocess
import sys

FINAL = Path(__file__).resolve().parent
sys.path.insert(0, str(FINAL / "reference"))
from gr07_power_sweep import TEMPERATURES, analyze, compare_baseline, plt

PDK = Path(os.environ["PDKPATH"])
LIBRARY = PDK / "libs.tech/ngspice/sky130.lib.spice"
MODEL = "sky130_fd_pr__res_high_po"
GRID = {4: (10, 11, 12, 13.3), 8: (13.5, 14, 15, 16.5, 18, 20), 16: (20, 22, 24, 26.7)}
CORNERS = {"tt": 1.8, "ss": 1.7, "ff": 1.9}
IDEAL = "temperature_to_current_tord"
REV2 = "temp_to_current_rev2"
TOP = "wearable_ptat_core"
OUTPUT_COLUMNS = ("case", "corner", "temp_C", "I_out_uA", "V_readout_mV", "VDD_V",
                  "IDD_uA", "P_core_uW", "error_C", "settling_delta_nA")
SUMMARY_COLUMNS = ("case", "kind", "corner", "N", "target_R_kohm", "R27_kohm", "L_um",
                   "points", "monotonic", "min_slope_mV_per_C", "max_error_C", "peak_power_uW",
                   "I_27C_uA", "max_settling_delta_nA", "targets_met")
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?"


@dataclass(frozen=True)
class Case:
    name: str
    kind: str
    cell: str
    netlist: Path
    corner: str = "tt"
    ratio: int = 8
    target: float | None = None
    length: float | None = None
    resistance: float | None = None


def write_csv(path, columns, rows):
    with path.open("w", newline="") as file:
        csv.writer(file).writerows([columns, *rows])


def simulate(path, deck):
    path.with_suffix(".spi").write_text(deck)
    with path.with_suffix(".log").open("w") as log:
        subprocess.run(["ngspice", "-b", str(path.with_suffix(".spi"))],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=240)
    text = path.with_suffix(".log").read_text(errors="replace")
    if re.search(r"(^\s*(Error|Fatal):|simulation\(s\) aborted)", text, re.I | re.M):
        raise RuntimeError(f"Simulator error in {path.with_suffix('.log')}")
    return {key.lower(): float(value) for key, value in
            re.findall(rf"^\s*(\w+)\s*=\s*({NUMBER})(?=\s|$)", text, re.M | re.I)}


def resistors(first, last, bulk, length, mid="PTAT_TAP"):
    dimensions = f"{bulk} {MODEL} W=0.36 L={length:.3f} mult=1 m=1"
    return f"XRPTAT1 {first} {mid} {dimensions}\nXRPTAT2 {mid} {last} {dimensions}\n"


def measure_resistors(out, label, lengths):
    deck = ["GR07 two-segment resistor characterization", f'.lib "{LIBRARY}" tt', ".temp 27"]
    for index, length in enumerate(lengths):
        deck += [f"Vprobe{index} p{index} 0 0.05",
                 resistors(f"p{index}", "0", "0", length, f"mid{index}").replace("XRPTAT", f"XR{index}_")]
    deck += [".control", "set numdgt=12", "op"]
    deck += [f"let r{index} = -0.05/i(vprobe{index})\nprint r{index}" for index in range(len(lengths))]
    deck += ["quit", ".endc", ".end"]
    raw = simulate(out / label, "\n".join(deck) + "\n")
    return [raw[f"r{index}"] / 1000 for index in range(len(lengths))]


def screen_sizes(out):
    probes = [5.0, 10.0]
    low, high = measure_resistors(out, "resistor_fit", probes)
    targets = sorted({value for values in GRID.values() for value in values})
    lengths = [round((5 + 5 * (target - low) / (high - low)) / .005) * .005 for target in targets]
    actual = measure_resistors(out, "resistor_grid", [*lengths, 7.36])
    records = dict(zip(targets, zip(lengths, actual)))
    write_csv(out / "resistors_27C.csv", ("target_kohm", "length_um", "measured_kohm"),
              [*[(target, *values) for target, values in records.items()], ("original X6", 7.36, actual[-1])])
    if any(abs(records[target][1] - target) > .02 for target in targets):
        raise RuntimeError("Measured resistor sizing missed a target by more than 20 ohms")
    return records, actual[-1]


def modify_netlist(source, case, target):
    text = source.read_text()
    if case.length is None:
        if case.name != "rev2_ideal_10k":
            return source
        text, count = re.subn(r"^x4\s.*\n^x6\s.*\n^x7\s.*\n", "RPTAT VINP V_diode 10000\n", text, flags=re.M)
    elif case.cell == IDEAL:
        pattern = r"^XQ2<7>\s+([^\n]+)\n(?:^XQ2<\d+>[^\n]*\n){7}"
        text, bank = re.subn(pattern, lambda match: "".join(
            f"XQ2<{index}> {match[1]}\n" for index in range(case.ratio)), text, flags=re.M)
        text, count = re.subn(r"^x6 (\w+) (\w+) (\w+) JNWTR_RPPO2\s*$",
                              lambda match: resistors(*match.groups(), case.length).rstrip(), text, flags=re.M)
        if bank != 1:
            raise RuntimeError("Cannot locate the standalone PNP array")
    else:
        text, count = re.subn(r"^x4\s.*\n^x6\s.*\n^x7\s.*\n",
                              resistors("VINP", "V_diode", "VSS", case.length), text, flags=re.M)
        text, bank = re.subn(r"^(XQ2 .*?)m=8 mult=8$",
                             rf"\g<1>m={case.ratio} mult={case.ratio}", text, flags=re.M)
        if bank != 1:
            raise RuntimeError("Cannot locate the revision-2 PNP multiplicity")
    if count != 1:
        raise RuntimeError(f"Cannot locate the sensing resistor in {source}")
    target.write_text(text)
    return target


def circuit_deck(case):
    ideal = case.cell == IDEAL
    vdd = CORNERS[case.corner]
    ports = re.search(rf"^\.subckt\s+{case.cell}\s+([^\n]+)", case.netlist.read_text(), re.I | re.M)
    if ports is None:
        raise ValueError(f"Missing {case.cell} in {case.netlist}")
    nodes = {"VDD": "vdd", "VDD_1V8": "vdd", "VSS": "0", "I_OUT": "out",
             "I_PTAT": "out", "V_REF": "ref"}
    pins = [nodes[port.upper()] for port in ports[1].split()]
    if sorted(pins) != sorted(["vdd", "out", "0", "ref"] if ideal else ["vdd", "out", "0"]):
        raise ValueError(f"Unexpected DUT ports {pins}")
    if ideal:
        original = (FINAL / "reference/r_1x.spi").read_text()
        model_lines = [line for line in original.splitlines() if line.startswith('.include "/opt/pdk/')]
        model_lines += ['.param mc_mm_switch=0 mc_pr_switch=0',
                        '.include "/work/cpdk/ngspice/ideal_circuits.spi"']
    else:
        model_lines = [f'.lib "{LIBRARY}" {case.corner}']
    stop, early, late, step = ("10u", "8u", "9.9u", "1n") if ideal else ("40u", "30u", "39.9u", "20n")
    deck = [f"Wearable PTAT {case.name}", *model_lines,
            f'.include "{case.netlist}"', '.option TNOM=27 GMIN=1e-15 reltol=1e-4',
            f"VDD vdd 0 {vdd}", "VCLAMP out 0 0.5", f"XDUT {' '.join(pins)} {case.cell}",
            ".save i(vclamp) i(vdd) v(vdd)", ".control", "set noaskquit", "set measdgt=10",
            "set num_threads=1", "optran 0 0 0 1n 1u 0"]
    for temp in TEMPERATURES:
        deck += [f"option temp={temp}", f"tran {step} {stop} 0 {step}",
                 f"meas tran ptat_{temp} find i(vclamp) at={late}",
                 f"meas tran supply_{temp} find i(vdd) at={late}",
                 f"meas tran volts_{temp} find v(vdd) at={late}",
                 f"meas tran early_{temp} find i(vclamp) at={early}",
                 f"meas tran earlys_{temp} find i(vdd) at={early}", "destroy $curplot"]
    return "\n".join([*deck, "quit", ".endc", ".end", ""])


def run_case(out, case):
    print(f"Running {case.name}", flush=True)
    raw = simulate(out / case.name, circuit_deck(case))
    points = []
    settling = []
    for temp in TEMPERATURES:
        current = raw[f"ptat_{temp}"]
        supply = -raw[f"supply_{temp}"]
        volts = raw[f"volts_{temp}"]
        if not all(map(math.isfinite, (current, supply, volts))) or supply <= 0:
            raise ValueError(f"Invalid measurement for {case.name} at {temp} C")
        if abs(volts - CORNERS[case.corner]) > 1e-6:
            raise ValueError(f"Wrong applied voltage for {case.name} at {temp} C")
        points.append((temp, current, supply * volts, 0.0))
        settling.append(1e9 * max(abs(current - raw[f"early_{temp}"]),
                                  abs(supply + raw[f"earlys_{temp}"])))
    if case.name == "ideal_original_x6":
        compare_baseline(points, FINAL / "reference/tran_SchGtKttTtVt.yaml")
    endpoint_slope, scored = analyze(points)
    slopes = [right[5] - left[5] for left, right in zip(scored, scored[1:])]
    peak = max(row[2] for row in scored)
    error = max(abs(row[4]) for row in scored[1:-1])
    minimum, delta = min(slopes), max(settling)
    monotonic = minimum > 0
    passed = minimum >= 1 and error <= 1 and peak <= 500 and delta <= .2
    summary = (case.name, case.kind, case.corner, case.ratio, case.target, case.resistance,
               case.length, len(points), monotonic, minimum, error, peak, scored[2][1], delta, passed)
    rows = [(case.name, case.corner, temp, current, readout, raw[f"volts_{temp}"],
             -raw[f"supply_{temp}"] * 1e6, power, err, settled)
            for (temp, current, power, _, err, readout), settled in zip(scored, settling)]
    print(f"  {minimum:.5f} mV/C, {error:.5f} C, {peak:.5f} uW, settle {delta:.4g} nA", flush=True)
    return summary, rows


def finish(out, cases):
    def capture(case):
        try:
            return run_case(out, case)
        except (ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
            return case.name, str(error)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(capture, cases))
    successes = [(summary, rows) for summary, rows in results if isinstance(summary, tuple)]
    errors = [(name, error) for name, error in results if isinstance(name, str)]
    write_csv(out / "sweep.csv", OUTPUT_COLUMNS, [row for _, rows in successes for row in rows])
    write_csv(out / "summary.csv", SUMMARY_COLUMNS, [summary for summary, _ in successes])
    write_csv(out / "failures.csv", ("case", "error"), errors)
    for name, error in errors:
        print(f"FAILED {name}: {error}", flush=True)
    if errors:
        raise SystemExit(1)


def screen(out):
    sizes, original = screen_sizes(out)
    ideal_source = FINAL / "sources/temperature_to_current_tord.spice"
    rev2_source = FINAL / "sources/temp_to_current_rev2.spice"
    cases = [Case("ideal_original_x6", "ideal OTA", IDEAL, ideal_source, length=7.36, resistance=original),
             Case("rev2_original", "transistor OTA", REV2, rev2_source, resistance=24 * original)]
    grids = [(IDEAL, "ideal OTA", GRID, ideal_source),
             (REV2, "transistor OTA", {4: (10, 11), 8: (13.5, 14, 15, 16.5), 16: (20, 22)}, rev2_source)]
    for cell, kind, grid, source in grids:
        for ratio, targets in grid.items():
            for target in targets:
                length, actual = sizes[target]
                name = f"{'ideal' if cell == IDEAL else 'rev2'}_n{ratio}_r{target:g}k".replace(".", "p")
                case = Case(name, kind, cell, source, ratio=ratio, target=target, length=length, resistance=actual)
                cases.append(replace(case, netlist=modify_netlist(source, case, out / f"{name}.spice")))
    case = Case("rev2_ideal_10k", "transistor OTA, ideal resistor", REV2, rev2_source, target=10, resistance=10)
    cases.insert(2, replace(case, netlist=modify_netlist(rev2_source, case, out / f"{case.name}.spice")))
    finish(out, cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("screen", "schematic", "pex", "compare"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--netlist", type=Path)
    parser.add_argument("--ratio", type=int, default=8)
    parser.add_argument("--length", type=float)
    parser.add_argument("--target", type=float)
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    if args.mode == "screen":
        screen(args.out)
        return
    if not args.netlist or args.length is None:
        parser.error("Provide --netlist and --length for replay")
    measured, = measure_resistors(args.out, "selected_resistor_27C", [args.length])
    corners = CORNERS if args.mode == "schematic" else ("tt",)
    cases = [Case(f"{args.mode}_{corner}", "transistor OTA", TOP, args.netlist.resolve(),
                  corner, args.ratio, args.target, args.length, measured) for corner in corners]
    finish(args.out, cases)


if __name__ == "__main__":
    main()
