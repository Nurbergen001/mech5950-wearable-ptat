"""Rebuild the Arduino benchmark figure from the recorded, rounded ADC counts."""
import csv
from math import isclose
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
with (HERE / "Thermistor_Benchmark_Measurements.csv").open(newline="") as source:
    rows = list(csv.DictReader(source))

targets = [float(row["target_C"]) for row in rows]
counts = [int(row["mean_adc_count"]) for row in rows]
if targets != list(range(25, 41)) or (counts[0], counts[-1]) != (55, 81):
    raise ValueError("Expected the 25–40 °C sweep with sketch endpoints 55 and 81.")

# Recompute the electrical columns using the nominal supply and fixed resistor.
for row, count in zip(rows, counts):
    voltage = 5 * count / 1023
    current = voltage / 10000
    expected = {
        "mean_v_out_mV": voltage * 1000,
        "mean_r_ntc_ohm": (5 - voltage) / current,
        "mean_p_div_uW": 5 * current * 1e6,
        "mean_p_ntc_uW": (5 - voltage) * current * 1e6,
    }
    for key, value in expected.items():
        tolerance = 0.005 if key == "mean_r_ntc_ohm" else 0.0005
        if not isclose(float(row[key]), value, abs_tol=tolerance):
            raise ValueError(f"Check {key} at {row['target_C']} °C")

degrees_per_count = (targets[-1] - targets[0]) / (counts[-1] - counts[0])
estimates = [targets[0] + (count - counts[0]) * degrees_per_count for count in counts]
residuals = [estimate - target for estimate, target in zip(estimates, targets)]
print(f"Maximum interior residual: {max(map(abs, residuals[1:-1])):.4f} °C")
print(f"Endpoint sensitivity: {5000 / 1023 / degrees_per_count:.4f} mV/°C")

ink, teal, rust = "#19354C", "#007970", "#B44622"
fig, (response, error) = plt.subplots(1, 2, figsize=(11, 4.15), layout="constrained")
for ax in (response, error):
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.grid(axis="y", color="#DCE4E8")
    ax.tick_params(length=0, colors=ink, pad=6)
    ax.set_xticks([25, 28, 31, 34, 37, 40])
    ax.set_xlim(24.3, 40.7)
    ax.set_xlabel("Plate setpoint (°C)", labelpad=8, color=ink)
response.set_title("A0 reading after 16 samples", loc="left", weight="bold", color=ink, pad=14)
response.set_ylabel("Rounded ADC count", color=ink)
response.plot(targets, counts, "o-", color=teal, linewidth=2, markersize=5)
response.set_ylim(51, 85)
response.set_yticks([55, 60, 65, 70, 75, 80])
error.set_title("Two-point calibration residual", loc="left", weight="bold", color=ink, pad=14)
error.set_ylabel("Estimate − setpoint (°C)", color=ink)
error.axhline(0, color=ink, linewidth=1)
error.bar(targets[1:-1], residuals[1:-1], width=0.64, color=rust)
error.scatter([25, 40], [0, 0], color=teal, zorder=3, label="Calibration endpoints")
error.set_ylim(-0.35, 0.35)
error.set_yticks([-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3])
for x, y in zip(targets, residuals):
    if abs(y) > 0.26:
        error.text(x, y + (0.028 if y > 0 else -0.028), f"{y:+.3f}",
                   ha="center", va="center", color=ink, fontsize=9)
error.legend(loc="upper left", frameon=False, fontsize=9)
fig.savefig(HERE / "benchmark.png", dpi=180, facecolor="white")
