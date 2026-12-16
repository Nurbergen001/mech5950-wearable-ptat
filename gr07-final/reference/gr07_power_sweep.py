#!/usr/bin/env python3
"""Compare GR07 and wearable PTAT resistor variants from 25 to 40 °C."""

import argparse
import csv
import math
import os
from pathlib import Path
import re
import subprocess

import matplotlib
import yaml

matplotlib.use("Agg")
import matplotlib.pyplot as plt


RUN_NAME = "tran_SchGtKttTtVt"
CELL_NAME = "temperature_to_current_tord"
# X6 is a two-section resistor cell. Adding one or two copies of its
# individual section gives 1.5x or 2x the original series resistance.
RELATIVE_VARIANTS = {"1x": 0, "1p5x": 1, "2x": 2}
IDEAL_RESISTORS = {"10k": 10_000, "15k": 15_000, "20k": 20_000, "25k": 25_000}
TEMPERATURES = tuple(range(25, 41))
COMPARISON_TEMPERATURE = 27
SUPPLY_V = 1.8
READOUT_OHM = 100_000
PNP_AREA_RATIO = 8
BOLTZMANN_OVER_CHARGE = 1.380649e-23 / 1.602176634e-19  # V/K
PTAT_VOLTS_PER_KELVIN = BOLTZMANN_OVER_CHARGE * math.log(PNP_AREA_RATIO)
# Nominal low-field estimate from the SKY130 high-poly model: two identical
# sections, each W=0.36 µm and L=7.36 µm, with process/mismatch offsets zero.
# The simulated GR07 case keeps the original temperature-dependent PDK cell.
GR07_X6_NOMINAL_OHM = 15_740.155
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?"
MEASUREMENT = re.compile(
    rf"^\s*(ptat|supply|vref)_(\d+)\s*=\s*({NUMBER})",
    re.IGNORECASE | re.MULTILINE,
)


def change_resistor(netlist, variant):
    """Change the PTAT resistor X6 for the selected comparison."""
    if variant == "1x":
        return netlist

    cell = re.compile(
        rf"(^[ \t]*\.subckt[ \t]+{CELL_NAME}\b[^\n]*\n)"
        r"(.*?)"
        r"(^[ \t]*\.ends\b)",
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    match = cell.search(netlist)
    if match is None:
        raise ValueError(f"Missing .subckt {CELL_NAME} in the generated netlist")

    instance = re.compile(
        r"^[ \t]*(xx?6)[ \t]+(\S+)[ \t]+(\S+)[ \t]+(\S+)"
        r"[ \t]+jnwtr_rppo2[ \t]*$",
        re.IGNORECASE | re.MULTILINE,
    )
    original = instance.search(match[2])
    if original is None:
        raise ValueError("Cannot find the original X6 JNWTR_RPPO2 instance")
    name, positive, negative, bulk = original.groups()

    if variant in IDEAL_RESISTORS:
        # Keep all other devices and testbench conditions the same.
        resistor = f"Rgr07_x6 {positive} {negative} {IDEAL_RESISTORS[variant]}"
        start = match.start(2) + original.start()
        end = match.start(2) + original.end()
        return netlist[:start] + resistor + netlist[end:]

    if not re.search(r"^\s*\.subckt\s+jnwtr_res2\b", netlist, re.I | re.M):
        raise ValueError("Cannot find the two-section JNWTR_RES2 model")

    # Keep X6 and append either one poly section or one whole PDK cell.
    if RELATIVE_VARIANTS[variant] == 2:
        new_parts = (
            f"{name} {positive} gr07_r_tap {bulk} JNWTR_RPPO2\n"
            f"Xgr07_r_more gr07_r_tap {negative} {bulk} JNWTR_RPPO2"
        )
        library_addition = ""
    else:
        res2 = re.search(
            r"^[ \t]*\.subckt[ \t]+jnwtr_res2[ \t]+[^\n]*\n"
            r"(.*?)^[ \t]*\.ends\b[^\n]*",
            netlist,
            re.I | re.M | re.S,
        )
        if res2 is None:
            raise ValueError("Cannot read the body of the JNWTR_RES2 model")
        section = re.search(
            r"^[ \t]*x\S*[ \t]+\S+[ \t]+\S+[ \t]+\S+"
            r"[ \t]+(\S*res_high_po\S*[^\n]*(?:\n[ \t]*\+[^\n]*)*)",
            res2[1],
            re.I | re.M,
        )
        if section is None:
            raise ValueError("Cannot find the SKY130 poly section in JNWTR_RES2")
        new_parts = (
            f"{name} {positive} gr07_r_tap {bulk} JNWTR_RPPO2\n"
            f"Xgr07_r_more gr07_r_tap {negative} {bulk} gr07_poly_section"
        )
        library_addition = (
            "\n.subckt gr07_poly_section p n b\n"
            f"Xgr07_poly p n b {section[1]}\n"
            ".ends gr07_poly_section\n"
        )

    body = match[2][:original.start()] + new_parts + match[2][original.end():]
    return (
        netlist[:match.start()] + library_addition
        + netlist[match.start():match.start(2)] + body + netlist[match.end(2):]
    )


def make_deck(original, simulation_dir, netlist_path):
    """Reuse the original model and supply, measuring signed VDD current."""
    def absolute_input(match):
        directive, quoted, plain = match.groups()
        file_name = quoted or plain
        if Path(file_name).name.lower() == f"{CELL_NAME}.spice":
            return f'{directive}"{netlist_path}"'
        return f'{directive}"{(simulation_dir / os.path.expandvars(file_name)).resolve()}"'

    deck = re.sub(
        r'^([ \t]*\.(?:inc(?:lude)?|lib)[ \t]+)(?:"([^"]+)"|([^ \t\r\n]+))',
        absolute_input,
        original,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    if str(netlist_path) not in deck:
        raise ValueError("The original simulation deck does not include the GR07 netlist")

    save_line = re.compile(r"^\s*\.save\s+i\(v_ptat\)\s*$", re.I | re.M)
    deck, saved = save_line.subn("\n.save i(v_ptat) i(vdd)", deck)
    if saved != 1:
        raise ValueError("The original output-current probe was not found")

    control = [".control", "set noaskquit", "set num_threads=4", "optran 0 0 0 1n 1u 0"]
    for temp in TEMPERATURES:
        control += [
            f"option temp={temp}",
            "tran 1n 10u 10n",
            f"meas tran ptat_{temp} find i(v_ptat) at=9.9u",
            f"meas tran supply_{temp} find i(vdd) at=9.9u",
            f"meas tran vref_{temp} find v(v_ref) at=9.9u",
            "destroy $curplot",
        ]
    control += ["quit", ".endc"]

    deck, replaced = re.subn(
        r"^[ \t]*\.control\b.*?^[ \t]*\.endc\b",
        lambda _: "\n".join(control),
        deck,
        flags=re.I | re.M | re.S,
    )
    if replaced != 1:
        raise ValueError("Expected one control block in the original simulation deck")
    return deck


def run_variant(directory, name, deck, simulation_dir):
    deck_path = directory / f"r_{name}.spi"
    log_path = directory / f"r_{name}.log"
    deck_path.write_text(deck)
    print(f"Simulating {name} …", flush=True)
    with log_path.open("w") as log:
        result = subprocess.run(
            ["ngspice", "-b", str(deck_path)],
            stdout=log,
            stderr=subprocess.STDOUT,
            cwd=simulation_dir,
            check=False,
        )
    measurements = {
        (kind.lower(), int(temp)): float(value)
        for kind, temp, value in MEASUREMENT.findall(log_path.read_text(errors="replace"))
    }
    if result.returncode or len(measurements) != 3 * len(TEMPERATURES):
        raise RuntimeError(f"ngspice did not produce all measurements. See {log_path}")

    points = []
    for temp in TEMPERATURES:
        current = measurements["ptat", temp]
        supply = -measurements["supply", temp]
        vref = measurements["vref", temp]
        if not all(math.isfinite(value) for value in (current, supply, vref)):
            raise ValueError(f"Nonfinite measurement at {temp} °C. See {log_path}")
        if supply <= 0:
            raise ValueError(f"Unexpected supply-current sign at {temp} °C. See {log_path}")
        points.append((temp, current, SUPPLY_V * supply, vref))
    return points


def analyze(points):
    low_temp, low_current, _, _ = points[0]
    high_temp, high_current, _, _ = points[-1]
    sensitivity = (high_current - low_current) / (high_temp - low_temp)
    if sensitivity <= 0:
        raise ValueError("The current is not PTAT over the endpoint interval")
    rows = []
    for temp, current, power, vref in points:
        indicated_temp = low_temp + (current - low_current) / sensitivity
        rows.append(
            (temp, current * 1e6, power * 1e6, vref, indicated_temp - temp,
             current * READOUT_OHM * 1e3)
        )
    return sensitivity * 1e9, rows


def ideal_resistance(variant):
    """Return the fixed resistance used in the analytical comparison."""
    if variant in IDEAL_RESISTORS:
        return IDEAL_RESISTORS[variant]
    return GR07_X6_NOMINAL_OHM * (1 + RELATIVE_VARIANTS[variant] / 2)


def compare_baseline(points, original_yaml):
    """Require a close replay of the user's original typical-corner result."""
    reference = yaml.safe_load(original_yaml.read_text())
    checked = []
    for temp, current, _, _ in points:
        key = f"i_ptat_{temp}"
        # The original YAML samples temperatures at 10 °C intervals.
        if key not in reference:
            continue
        expected = float(reference[key])
        if not math.isclose(current, expected, rel_tol=0.006, abs_tol=1e-10):
            raise ValueError(
                f"Baseline replay at {temp} °C gave {current * 1e6:.6f} µA; "
                f"original YAML gives {expected * 1e6:.6f} µA. Check r_1x.log."
            )
        checked.append(temp)
    if not checked:
        raise ValueError("No overlapping temperatures in the original baseline YAML")
    print(f"GR07 baseline agrees with original YAML at {', '.join(map(str, checked))} °C.")


def write_results(output, results, power_reference):
    figure, grid = plt.subplots(2, 2, figsize=(11.5, 7.5), layout="constrained")
    current_axis, readout_axis, power_axis, error_axis = grid.flat
    figure.suptitle("GR07 resistor sweep · 1.8 V, typical corner, ideal OTA")
    at_27 = TEMPERATURES.index(COMPARISON_TEMPERATURE)
    handles = []
    with (output / "sweep.csv").open("w", newline="") as data_file, (
        output / "summary.csv"
    ).open("w", newline="") as summary_file:
        data = csv.writer(data_file)
        summary = csv.writer(summary_file)
        data.writerow(
            ["variant", "temp_C", "I_PTAT_uA", "P_core_uW", "V_ref_V", "error_C",
             "V_readout_mV", "R_used_for_ideal_ohm", "I_PTAT_ideal_uA"]
        )
        summary.writerow(
            ["variant", "endpoint_sensitivity_nA_per_C", "min_readout_slope_mV_per_C",
             "I_at_27C_uA", "P_at_27C_uW", "P_max_uW", "power_reference",
             "peak_power_saving_pct", "max_abs_error_C", "I_ideal_at_27C_uA",
             "ideal_readout_slope_mV_per_C"]
        )
        reference_power = max(row[2] for row in results[power_reference][1])
        print("\nVariant      Min slope (mV/°C)    I@27 (µA)    Peak P (µW)    Max |error| (°C)")
        for name, (sensitivity, rows) in results.items():
            resistance = ideal_resistance(name)
            if name in IDEAL_RESISTORS:
                label = f"{resistance / 1000:g} kΩ"
            else:
                label = {"1x": "GR07 X6", "1p5x": "1.5× GR07 X6", "2x": "2× GR07 X6"}[name]
            ideal_amps_per_kelvin = PTAT_VOLTS_PER_KELVIN / resistance
            ideal_current = [
                ideal_amps_per_kelvin * (temp + 273.15) * 1e6
                for temp in TEMPERATURES
            ]
            current_27, power_27 = rows[at_27][1:3]
            max_power = max(row[2] for row in rows)
            max_error = max(abs(row[4]) for row in rows[1:-1])
            min_slope = min(
                (right[5] - left[5]) / (right[0] - left[0])
                for left, right in zip(rows, rows[1:])
            )
            savings = 100 * (1 - max_power / reference_power)
            summary.writerow(
                [name, sensitivity, min_slope, current_27, power_27, max_power,
                 power_reference, savings, max_error, ideal_current[at_27],
                 ideal_amps_per_kelvin * READOUT_OHM * 1e3]
            )
            data.writerows(
                (name, *row, resistance, ideal)
                for row, ideal in zip(rows, ideal_current)
            )
            print(
                f"{label:<13} {min_slope:16.3f} {current_27:13.3f}"
                f" {max_power:14.3f} {max_error:18.3f}"
            )
            line, = current_axis.plot(
                TEMPERATURES, [row[1] for row in rows], ".-", label=label
            )
            handles.append(line)
            current_axis.plot(TEMPERATURES, ideal_current, "--", color=line.get_color())
            for axis, column in ((readout_axis, 5), (power_axis, 2), (error_axis, 4)):
                axis.plot(
                    TEMPERATURES, [row[column] for row in rows], ".-", color=line.get_color()
                )

    current_axis.set(
        ylabel="PTAT current (µA)",
        title="Solid = ngspice, dashed = analytical",
    )
    readout_axis.set(ylabel="Ideal readout (mV, 100 kΩ)")
    power_axis.set(ylabel="Core supply power (µW)\nExcludes OTA quiescent current and readout")
    error_axis.set(ylabel="Two-point calibration error (°C)")
    for axis in grid.flat:
        axis.set(xlabel="Temperature (°C)")
        axis.grid(alpha=0.25)
    error_axis.axhline(0, color="0.4", linewidth=0.7)
    readout_axis.legend(handles=handles)
    figure.savefig(output / "gr07-power-sweep.png", dpi=180)
    print(f"\nResults saved to {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path("/work"))
    parser.add_argument(
        "--relative", action="store_true",
        help="Compare 1×, 1.5×, and 2× of the original X6 instead of ideal 10 kΩ and 15 kΩ.",
    )
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    repo = workspace / "jnw_gr07_sky130a"
    simulation_dir = repo / "sim" / CELL_NAME / "output_tran"
    output = workspace / (
        "gr07-power-sweep-relative-25-40" if args.relative else "gr07-power-sweep-expanded-25-40"
    )
    netlist = (repo / "work" / "xsch" / f"{CELL_NAME}.spice").read_text()
    baseline_deck = (simulation_dir / f"{RUN_NAME}.spi").read_text()
    os.environ.setdefault("PDK_ROOT", "/opt/pdk/share/pdk")
    os.environ.setdefault("SPICE_USERINIT_DIR", str(workspace / ".gr07-ngspice"))
    output.mkdir(exist_ok=True)

    results = {}
    variants = tuple(RELATIVE_VARIANTS) if args.relative else ("1x", *IDEAL_RESISTORS)
    for name in variants:
        netlist_path = output / f"netlist_r_{name}.spice"
        netlist_path.write_text(change_resistor(netlist, name))
        deck = make_deck(baseline_deck, simulation_dir, netlist_path)
        points = run_variant(output, name, deck, simulation_dir)
        if name == "1x":
            compare_baseline(points, simulation_dir / f"{RUN_NAME}.yaml")
        results[name] = analyze(points)
    write_results(output, results, power_reference="1x" if args.relative else "10k")


if __name__ == "__main__":
    main()
