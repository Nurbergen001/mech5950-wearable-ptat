#!/usr/bin/env python3
"""Build the MECH5950 evidence reports from completed runs."""

import argparse
import csv
import hashlib
import math
from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
DESIGN = "../jnw_gr07_wearable/design/JNW_GR07_SKY130A"
NOTE = "https://docs.google.com/document/d/1BMI92mqbiu4ZmEMDtR4Mes78wge-0H489iDQqijUFC4/edit?usp=drivesdk"


def load(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def write_table(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def number(case, key):
    return float(case[key])


def charts(data, scores, names):
    plot = ROOT / "plots"
    plot.mkdir(exist_ok=True)
    colors = ("#6b7280", "#007883", "#b34717", "#593db0", "#296d38", "#933745")
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), layout="constrained")
    for (name, label), color in zip(names.items(), colors):
        rows = [row for row in data if row["case"] == name]
        temp = [number(row, "temp_C") for row in rows]
        axes[0].plot(temp, [number(row, "I_out_uA") for row in rows], ".-", color=color, label=label)
        axes[1].plot(temp, [number(row, "error_C") for row in rows], ".-", color=color)
    axes[0].set_ylabel("Output current (µA)")
    axes[1].set_ylabel("Calibrated temperature error (°C)")
    axes[1].axhline(0, linewidth=.7, color="0.5")
    for axis in axes:
        axis.set(xlabel="Die temperature (°C)", xticks=range(25, 41, 3))
        axis.grid(alpha=.2)
    axes[0].legend(fontsize=8)
    fig.savefig(plot / "current-calibration.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.1, 5), layout="constrained")
    for kind, marker, color in (("ideal OTA", "o", "#526479"), ("transistor OTA", "s", "#007883"),
                                ("transistor OTA, ideal resistor", "D", "#b34717")):
        subset = [row for row in scores if row["kind"] == kind and row["corner"] == "tt"
                  and not row["case"].startswith(("schematic_", "pex_"))]
        ax.scatter([number(row, "peak_power_uW") for row in subset],
                   [number(row, "min_slope_mV_per_C") for row in subset], marker=marker, label=kind,
                   facecolors="none", edgecolors=color, s=50)
    selected = next(row for row in scores if row["case"] == "schematic_tt")
    ax.scatter(number(selected, "peak_power_uW"), number(selected, "min_slope_mV_per_C"),
               marker="*", color="#b34717", s=150, label="Selected schematic")
    ax.axhline(1, color="0.35", linestyle="--", linewidth=.9, label="Sensitivity target")
    ax.set(xlabel="Peak modeled core power (µW)", ylabel="Minimum readout slope (mV/°C)")
    ax.grid(alpha=.2)
    ax.legend(fontsize=8)
    fig.savefig(plot / "sensitivity-power.png", dpi=180)
    plt.close(fig)


def comparison_line(row, label):
    return (f"| {label} | {row['corner'].upper()} | {number(row, 'min_slope_mV_per_C'):.4f} | "
            f"{number(row, 'max_error_C'):.4f} | {number(row, 'peak_power_uW'):.3f} | "
            f"{number(row, 'I_27C_uA'):.4f} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen")
    parser.add_argument("schematic")
    parser.add_argument("selected_case")
    parser.add_argument("--layout", help="Physical evidence Markdown relative to the report")
    parser.add_argument("--pex")
    args = parser.parse_args()
    runs = [args.screen, args.schematic] + ([args.pex] if args.pex else [])
    data = [row for run in runs for row in load(ROOT / run / "sweep.csv")]
    scores = [row for run in runs for row in load(ROOT / run / "summary.csv")]
    lookup = {row["case"]: row for row in scores}
    ports = ROOT / "sources" / args.schematic / "wearable_ptat_core.spice"
    netlist = ports.read_text()
    top = re.search(r"^\.subckt wearable_ptat_core (.*)", netlist, re.M)[1]
    devices = re.findall(r"^XRPTAT[12]\s.*$", netlist, re.M | re.I)
    selected = lookup["schematic_tt"]
    target = number(selected, "target_R_kohm")
    size = number(selected, "L_um")
    ratio = int(selected["N"])
    measured = number(selected, "R27_kohm")
    candidate = lookup[args.selected_case]
    if len(devices) != 2 or set(top.split()) != {"VDD", "VSS", "I_OUT"}:
        raise ValueError("Invalid regenerated schematic sensing chain or ports")
    match = re.search(r"^XQ2\s.*\bm=(\d+)\s+mult=(\d+)\s*$", netlist, re.M)
    if not match or set(match.groups()) != {str(ratio)}:
        raise ValueError("Unexpected regenerated PNP area ratio")
    drift = abs(number(selected, "min_slope_mV_per_C") - number(candidate, "min_slope_mV_per_C"))
    power_drift = abs(number(selected, "peak_power_uW") - number(candidate, "peak_power_uW"))
    if drift > .005 or power_drift > .05:
        raise ValueError("The schematic replay disagrees with the selected screening deck")
    write_table(ROOT / "sweep.csv", data)
    write_table(ROOT / "summary.csv", scores)
    names = {"ideal_original_x6": "Original X6 · ideal OTA", "schematic_tt": "Selected TT · 1.8 V",
             "schematic_ss": "Selected SS · 1.7 V", "schematic_ff": "Selected FF · 1.9 V"}
    if args.pex and "pex_tt" in lookup:
        names["pex_tt"] = "Extracted TT · 1.8 V"
    charts(data, scores, names)

    raw = {int(row["temp_C"]): row for row in data if row["case"] == "schematic_tt"}
    low, mid, high = [number(raw[temp], "I_out_uA") for temp in (25, 33, 40)]
    error = 25 + 15 * (mid - low) / (high - low) - 33
    recorded = number(raw[33], "error_C")
    if abs(error - recorded) > 1e-8:
        raise ValueError("Independent calibration check disagrees with analyzer")
    delta_vbe = 1.380649e-23 / 1.602176634e-19 * 300.15 * math.log(ratio) * 1000
    baseline = lookup["rev2_ideal_10k"]
    power_saving = 100 * (1 - number(selected, "peak_power_uW") / number(baseline, "peak_power_uW"))
    original = lookup["rev2_original"]
    recommendation = "decreased" if power_saving >= 0 else "increased"
    tt = number(selected, "min_slope_mV_per_C")
    tt_status = "passed" if selected["targets_met"] == "True" else "failed"
    corner_status = ", ".join(f"{name.upper()} {'passed' if lookup[f'schematic_{name}']['targets_met'] == 'True' else 'failed'}"
                              for name in ("tt", "ss", "ff") if f"schematic_{name}" in lookup)
    comparison_names = {"ideal_original_x6": "Standalone original X6 · ideal OTA",
                        "rev2_original": "Unmodified revision 2 · transistor OTA",
                        "rev2_ideal_10k": "Revision 2 with ideal 10 kΩ · transistor OTA",
                        **{f"schematic_{corner}": f"Selected schematic at {volts} V"
                           for corner, volts in (("tt", 1.8), ("ss", 1.7), ("ff", 1.9))},
                        "pex_tt": "Selected extracted RC at 1.8 V"}
    comparisons = "\n".join(comparison_line(lookup[name], label)
                            for name, label in comparison_names.items() if name in lookup)
    old_run = load(ROOT / "reference/summary.csv")
    old_15 = next(row for row in old_run if row["variant"] == "15k")
    old_10 = next(row for row in old_run if row["variant"] == "10k")
    ranked = sorted((row for row in scores if row["targets_met"] == "True" and "_n" in row["case"]),
                    key=lambda row: (row["kind"], number(row, "peak_power_uW")))
    ranked_rows = "\n".join(comparison_line(row, row["case"]) for row in ranked)
    physical = ((ROOT / args.layout).read_text() if args.layout else
                "| 4 | Pending | The schematic checkpoint precedes layout changes. |\n"
                "| 5 | Pending | Magic DRC follows the layout edit. |\n"
                "| 6 | Pending | Netgen comparison follows extraction for LVS. |\n"
                "| 7 | Pending | Extracted RC replay follows layout. |\n"
                "| 8 | Pending | GDSII export and readback follow layout. |\n")
    pex_shift = ""
    if args.pex and "pex_tt" in lookup:
        pex = lookup["pex_tt"]
        extracted_rows = [row for row in data if row["case"] == "pex_tt"]
        shifted = [(int(row["temp_C"]), 25 + 15 * (number(row, "I_out_uA") - low) / (high - low)
                    - number(row, "temp_C")) for row in extracted_rows]
        write_table(ROOT / "pex_schematic_calibration.csv", [dict(temp_C=temp, error_C=err) for temp, err in shifted])
        pex_shift = (f"\nThe extracted RC deck changed TT minimum slope by "
                     f"{number(pex, 'min_slope_mV_per_C') - tt:+.5f} mV/°C and peak power by "
                     f"{number(pex, 'peak_power_uW') - number(selected, 'peak_power_uW'):+.4f} µW. "
                     f"Keeping the schematic calibration gave a maximum absolute error of "
                     f"{max(abs(err) for _, err in shifted):.4f} °C over 25–40 °C. "
                     "[Raw cross-calibration residuals](pex_schematic_calibration.csv)\n")

    (ROOT / "RESULTS.md").write_text(f"""# MECH5950 wearable PTAT results

The selected `wearable_ptat_core` uses an **N = {ratio}** PNP bank and two SKY130 high-poly segments in series. Each segment is **0.36 µm × {size:.3f} µm** (W × L). The measured pair resistance is **{measured:.4f} kΩ at 27 °C** with 50 mV across the pair. The generated transistor-level schematic replay {tt_status} the nominal electrical targets with **{tt:.4f} mV/°C** minimum slope, **{number(selected, 'max_error_C'):.4f} °C** maximum calibrated error and **{number(selected, 'peak_power_uW'):.3f} µW** peak core power. [Editable schematic]({DESIGN}/wearable_ptat_core.sch) · [Generated SPICE](sources/{args.schematic}/wearable_ptat_core.spice)

## Electrical comparison

| Case | Process | Minimum slope (mV/°C) | Max. error (°C) | Peak core power (µW) | I at 27 °C (µA) |
|---|---|---:|---:|---:|---:|
| Target | | ≥1.000 | ≤1.000 | ≤500 | |
{comparisons}

The comparison uses 25–40 °C at 1 °C increments, a 0.5 V output clamp and an ideal 100 kΩ conversion in post-processing. Power is measured VDD × supply current. The standalone deck includes the physical mirror, PNP and resistor branches plus the additional V_REF branch and an ideal OTA with no transistor-level quiescent draw. Revision 2 and the adapted core include all transistor-level OTA bias and compensation circuitry in VDD current. The ideal readout and clamp are external to both power measurements. The nominal replay differed from its screening deck by {drift:.6f} mV/°C and {power_drift:.6f} µW.

The original standalone physical-X6 replay agrees with the saved YAML at the overlapping temperatures, 30 and 40 °C. The earlier standalone runs with ideal 10 and 15 kΩ gave {float(old_10['min_readout_slope_mV_per_C']):.4f} and {float(old_15['min_readout_slope_mV_per_C']):.4f} mV/°C, respectively. The new grid measures real high-poly geometry and uses its temperature-dependent model. In the like-for-like revision-2 comparison with the ideal 10 kΩ sensing resistor, peak power {recommendation} by {abs(power_saving):.1f}%. The unmodified physical revision-2 chain draws {number(original, 'peak_power_uW'):.3f} µW and falls below the sensitivity target. [Historical data](reference/summary.csv) · [Resistance sizing]({args.screen}/resistors_27C.csv)

Calibration uses only 25 and 40 °C for each curve. Error is the maximum absolute residual over 26–39 °C. The minimum slope comes from adjacent 1 °C intervals. The simulator measured output and supply currents at two late times. The selected TT run differed by at most {number(selected, 'max_settling_delta_nA'):.4g} nA across the two samples. Corner verdicts are {corner_status}. TT, SS and FF use the local `tt`, `ss` and `ff` process sections, all with the typical R/C section. Each deck measures the applied VDD. The temperature is uniform across the die in these runs. [Toolchain and PDK](toolchain.txt) · [Project progress note]({NOTE})
{pex_shift}
![Current and signed calibration residuals](plots/current-calibration.png)

![Sensitivity and modeled core power](plots/sensitivity-power.png)

### Screening cases meeting the electrical targets

| Case | Process | Minimum slope (mV/°C) | Max. error (°C) | Peak core power (µW) | I at 27 °C (µA) |
|---|---|---:|---:|---:|---:|
{ranked_rows}

The selected {target:g} kΩ, N = {ratio} candidate reuses the revision-2 PNP placement. The 13.5 kΩ alternative gives more TT margin at higher power. N = 4 at 11 kΩ and N = 16 at 22 kΩ draw less TT power, and both require a different physical PNP bank. The TT results cover all 14 standalone candidates and eight transistor-level physical candidates. [Scores and geometry](summary.csv) · [Temperature points](sweep.csv) · [Screening runs]({args.screen}/) · [Generated-schematic runs]({args.schematic}/)

## Verification status

| Step | Status | Evidence |
|---|---|---|
| 2 · Editable schematic | Passed | [Schematic]({DESIGN}/wearable_ptat_core.sch), [regenerated SPICE](sources/{args.schematic}/wearable_ptat_core.spice), port order `{top}`. |
| 3 · Electrical sweep | {'Passed' if tt_status == 'passed' else 'Failed'} | [TT, SS and FF replay]({args.schematic}/summary.csv), [screening]({args.screen}/summary.csv), [independent checks](AI_VERIFICATION_LOG.md). {corner_status}. |
{physical}

The progress note's 30→35 °C contact-surface step is a thermal model. It requires contact-stack properties and boundary conditions outside these isothermal electrical runs.
""")
    (ROOT / "AI_VERIFICATION_LOG.md").write_text(f"""# AI verification log

| Engineering suggestion | Independent check | Observed outcome |
|---|---|---|
| Size real high-poly resistors from geometry | Bias the isolated series pair by 50 mV at 27 °C and compute voltage divided by measured current. | {measured:.5f} kΩ using W = 0.36 µm and L = {size:.3f} µm per segment. [Characterization]({args.screen}/resistors_27C.csv) |
| Scale N and R according to ln(N)/R | Use Boltzmann’s constant and elementary charge to compute ΔVBE at 300.15 K. Inspect generated PNP multiplicities. | ΔVBE = {delta_vbe:.5f} mV for N = {ratio}. Dividing by the simulated pair resistance predicts {delta_vbe/measured:.5f} µA. The transistor-level output is {number(selected, 'I_27C_uA'):.5f} µA at 27 °C. Finite amplifier gain and unequal mirror drain voltages can shift the actual current. [Netlist](sources/{args.schematic}/wearable_ptat_core.spice) |
| Check the two-point fit directly | Read the unrounded TT current columns for 25, 33 and 40 °C. Evaluate `25 + 15 × (I33 − I25)/(I40 − I25) − 33`. | {low:.9g}, {mid:.9g}, {high:.9g} µA give {error:+.8f} °C at 33 °C. The stored residual is {recorded:+.8f} °C. [Rows]({args.schematic}/sweep.csv) |
| Keep the amplifier in the modeled supply boundary | Compare the generated topology and measure VDD current at the actual supply for each corner. | The selected schematic replays the screening result and models the transistor-level amplifier current. [Corner log]({args.schematic}/schematic_tt.log) |
| Check the historic baseline independently | Re-simulate the original X6 and compare the overlapping YAML samples. | Replay matches the 30 and 40 °C samples within the existing analyzer's 0.6% tolerance. [YAML](reference/tran_SchGtKttTtVt.yaml) · [Raw simulation]({args.screen}/ideal_original_x6.log) |

Electrical sampling checks the steady-state output in SPICE. The progress-note thermal t90 refers to heat transfer from the contact surface to the die and requires a thermal-stack model. [Project progress note]({NOTE})
""")
    (ROOT / "README.md").write_text(f"""# GR07 wearable PTAT workspace

Start with [RESULTS.md](RESULTS.md). The wearable design in `../jnw_gr07_wearable` uses upstream revision `3e51957e43f1c15b002705a20bd43e0b349a7075`. The Docker helper mounts the repository at `/work` in `wulffern/aicex:24.04_0.1.6`. Xschem 3.4.6, ngspice 43+ and Magic 8.3.505 were observed in that image. [Toolchain and PDK identity](toolchain.txt)

## Reproduce from Linux or WSL

Run `bash setup.sh` as described in the [main README](../README.md#load-and-rerun), then continue from the repository root.

```sh
cd gr07-final
./run-in-docker.sh bash -c 'cd /work/jnw_gr07_wearable/work && make xsch CELL=wearable_ptat_core'
./run-in-docker.sh /work/.gr07-venv/bin/python /work/gr07-final/sweep_ptat.py screen /work/gr07-final/screen-replay
./run-in-docker.sh /work/.gr07-venv/bin/python /work/gr07-final/sweep_ptat.py schematic /work/gr07-final/schematic-replay \\
  --netlist /work/jnw_gr07_wearable/work/xsch/wearable_ptat_core.spice --ratio {ratio} --target {target:g} --length {size:.3f}
```

Use fresh run directory names. The Docker helper uses your Linux UID and mounts the upstream checkout and dependency directories read-only. `sweep_ptat.py` imports the legacy YAML and calibration analyzer preserved in `reference/`.

- [Editable schematic]({DESIGN}/wearable_ptat_core.sch), [symbol]({DESIGN}/wearable_ptat_core.sym), [Xschem netlist](sources/{args.schematic}/wearable_ptat_core.spice)
- [Full sweep](sweep.csv), [score table](summary.csv), [screening decks and ngspice logs]({args.screen}/), [schematic replay decks and ngspice logs]({args.schematic}/)
- [Plot and report source](report_ptat.py) and [file inventory](FILES.txt)

## Live demonstration

1. Show the physical SKY130 resistor pair, Q1 and Q2, the compensation capacitor and transistor-level amplifier in the schematic.
2. Open the current and signed residual curves in `RESULTS.md`. Explain the external 0.5 V clamp, ideal 100 kΩ readout and core-supply power boundary.
3. Use the 25, 33 and 40 °C raw readings to independently recalculate one calibration residual, then show the process-corner and physical verification evidence.
""")
    inventory = sorted(file for file in ROOT.rglob("*") if file.is_file() and file.name != "FILES.txt")
    (ROOT / "FILES.txt").write_text("".join(f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.relative_to(ROOT)}\n"
                                             for file in inventory))


if __name__ == "__main__":
    main()
