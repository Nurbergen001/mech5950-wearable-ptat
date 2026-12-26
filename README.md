# SKY130 wearable PTAT temperature sensor

**HKUST MAE · MECH5950 · Fall 2026 · Wearable PTAT team**

[Final report (PDF)](deliverables/MECH5950_FinalReport_Wearable_PTAT.pdf) · [Final presentation (PDF)](deliverables/MECH5950_FinalSlides_Wearable_PTAT.pdf) · [Arduino benchmark](#arduino-benchmark) · [Detailed results](gr07-final/RESULTS.md) · [Physical verification](gr07-final/physical/verify-20261216-120450/VERIFICATION.md) · [Load and rerun](#load-and-rerun)

How much power can a temperature-sensing core save while maintaining at least 1 mV/°C of sensitivity across 25–40 °C? We adapted NTNU’s JNW_GR07 current-output circuit for a wearable that tracks local skin-temperature trends. We compared candidate designs in ngspice, laid out the selected core in Magic, then repeated the temperature sweep with the extracted wiring resistance and capacitance.

**The post-layout simulation reached 1.178 mV/°C at 27.40 µW.** The core met the sensitivity requirement and stayed below the 500 µW ceiling, but drew about twice our 13 µW design goal. The simulations assume a uniform die temperature. Skin contact, packaging and ambient heat loss introduce additional uncertainty in a wearable.

We also built an [Arduino Mega 2560 thermistor benchmark](arduino/) to compare the two-point calibration method with physical readings across the same temperature range.

## Performance at a glance

Typical process corner (TT), 1.8 V supply, 16 temperature points spaced 1 °C apart.

| Metric | Target | Schematic | Post-layout |
| --- | --- | ---: | ---: |
| Monotonic response | 25–40 °C | Yes, 16 points | Yes, 16 points |
| Minimum sensitivity | ≥ 1 mV/°C | 1.203 mV/°C | 1.178 mV/°C |
| Maximum calibrated residual | ≤ 1 °C | 0.059 °C | 0.057 °C |
| Peak core power | 13 µW goal, 500 µW ceiling | 28.07 µW | 27.40 µW |

Each curve uses its own 25 °C and 40 °C calibration. We evaluated the residual at the 14 intermediate temperatures. The power calculation includes the transistor-level amplifier and bias circuit. The external 0.5 V clamp and ideal 100 kΩ readout are excluded.

[Compare all designs and corners](gr07-final/summary.csv) · [Inspect individual temperature points](gr07-final/sweep.csv)

## Circuit and design choices

The circuit biases two PNP junctions at equal currents through different emitter areas. Their base-emitter voltage difference increases in proportion to absolute temperature (PTAT). In the ideal model,

$$
|\Delta V_{BE}| = \frac{kT}{q}\ln N, \qquad I_{\mathrm{PTAT}} = \frac{|\Delta V_{BE}|}{R}, \qquad S = \frac{Gk}{qR}\ln N.
$$

Here $T$ is the die temperature in kelvin, $N$ is the emitter-area ratio, $R$ sets the current and $G$ converts current to voltage. The ratio $k/q$ is Boltzmann’s constant divided by the elementary charge. Increasing $R$ reduces both current and sensitivity.

We retained the GR07 amplifier, compensation capacitor and nine-PNP bank. We screened area ratios of 4, 8 and 16, selected an 8:1 ratio, and implemented a guarded pair of high-poly resistors. Each segment measures 0.36 µm × 6.975 µm in the layout. Together they simulate to 14.996 kΩ at 27 °C.

![Xschem schematic of the wearable PTAT core with the PNP bank, amplifier and sensing resistor pair](gr07-final/plots/wearable_ptat_core.svg)

[Editable Xschem schematic](jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.sch) · [Generated SPICE netlist](gr07-final/sources/schematic-20261216-120140/wearable_ptat_core.spice) · [Resistor sizing data](gr07-final/screen-20261216-115757/resistors_27C.csv)

### Power and sensitivity

The revision-2 circuit with an ideal 10 kΩ resistor drew 38.69 µW at peak. The selected schematic reduced peak power by **27.5%** while keeping the minimum slope above 1 mV/°C. The schematic also met the slope requirement at the slow corner (SS, 1.7 V) and fast corner (FF, 1.9 V). The post-layout sweep covers TT at 1.8 V.

![Minimum readout sensitivity versus peak core power for the design sweep](gr07-final/plots/sensitivity-power.png)

### Why calibration after layout matters

Applying the schematic calibration directly to the extracted circuit produced up to **7.86 °C** of error. Recalibrating the extracted curve at its own endpoints reduced the maximum intermediate residual to **0.057 °C**. This measures simulated curvature. Establishing wearable accuracy would also require measurements against a reference thermometer.

![Simulated output current and signed temperature residuals after two-point calibration](gr07-final/plots/current-calibration.png)

[Cross-calibration data](gr07-final/pex_schematic_calibration.csv) · [Independent calibration check](gr07-final/AI_VERIFICATION_LOG.md)

## Physical verification

| Check | Outcome |
| --- | --- |
| Magic design rule check (DRC) | Zero violations |
| Netgen layout versus schematic (LVS) | Unique schematic match |
| RC extraction | The stock follow-up LVS failed while processing routing records. A separate connectivity check matched after contracting the routing resistors. |
| Post-layout simulation | The replay retained all 4,491 parasitic elements and renamed 65 duplicate instance identifiers. |
| GDSII export | Magic reopened the stream and confirmed the hierarchy. |

[Editable layout](jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.mag) · [GDSII](gr07-final/physical/verify-20261216-120450/gds/wearable_ptat_core.gds) · [Verification logs and RC diagnostic](gr07-final/physical/verify-20261216-120450/VERIFICATION.md)

## Arduino benchmark

A 5 V NTC thermistor divider feeds the Mega 2560’s A0 input. The sketch averages 16 readings and drives an LED on D52 when the rounded count leaves the 55–81 interval. Across 16 plate setpoints, the reading rose from 55 counts at 25 °C to 81 at 40 °C.

![Thermistor response and residuals relative to the plate setpoints](arduino/benchmark.png)

With the same endpoint calibration method used for the simulated PTAT core, the largest interior difference from the plate setpoint was **0.269 °C**. The nominal divider power ranged from **134.4 to 197.9 µW**, excluding the board and LED. This experiment characterizes the thermistor circuit. The SKY130 results above describe simulated die temperature, so the residuals alone cannot establish which sensor is more accurate.

[Wiring and measurement procedure](arduino/README.md) · [Arduino sketch](arduino/Arduino_Thermistor_Benchmark/Arduino_Thermistor_Benchmark.ino) · [Measurement CSV](arduino/Thermistor_Benchmark_Measurements.csv) · [Rebuild the graph](arduino/plot_benchmark.py)

## Load and rerun

The saved plots, CSVs and verification logs are browsable directly on GitHub. To run the simulations, use Linux or WSL Ubuntu with Git, Python 3 and a running Docker Linux engine. The recorded environment used Ubuntu 24.04, SKY130A, Xschem 3.4.6, ngspice 43+, Magic 8.3.505 and Netgen 1.5.287.

```sh
git clone --branch mech5950-submission https://github.com/Nurbergen001/mech5950-wearable-ptat.git
cd mech5950-wearable-ptat
bash setup.sh
```

The [setup script](setup.sh) fetches pinned upstream revisions, restores supporting cells, pulls `wulffern/aicex:24.04_0.1.6` and installs the Python dependencies. Allow space for Docker to unpack the image. Setup finishes with `PTAT replay environment ready`.

### Replay the extracted core

Run the following from the repository root after setup. This uses the archived extracted netlist so you can check the final result without rebuilding the layout.

```sh
cd gr07-final
./run-in-docker.sh /work/.gr07-venv/bin/python /work/gr07-final/sweep_ptat.py pex /work/gr07-final/pex-replay \
  --netlist /work/gr07-final/physical/verify-20261216-120450/lpe/wearable_ptat_core_lper_ngspice.spi \
  --ratio 8 --target 15 --length 6.975
cat pex-replay/summary.csv
```

Compare the output with the [archived summary](gr07-final/pex-20261216-120855/summary.csv) and [16-point sweep](gr07-final/pex-20261216-120855/sweep.csv). Choose a fresh output directory for each run.

[Full schematic and layout replay instructions](gr07-final/README.md) · [Toolchain and PDK versions](gr07-final/toolchain.txt)

## Repository guide

| Directory | Contents |
| --- | --- |
| [arduino](arduino/) | Mega 2560 sketch, NTC measurements and calibration graph |
| [deliverables](deliverables/) | Final report and presentation |
| [jnw_gr07_wearable](jnw_gr07_wearable/design/JNW_GR07_SKY130A/) | Editable design cells for Xschem and Magic |
| [gr07-final](gr07-final/) | Simulation scripts, final data, plots and verification evidence |
| [checkpoint-steps-2-3](gr07-final/checkpoint-steps-2-3/) | Earlier design checkpoint for comparison |

## Design credit

The original JNW_GR07 design is by Reidar Arne Eidsvik Nerheim, Pol Batalle Largo, Tord Olsen Sætermo and the GR07 team at NTNU. Our adaptation uses upstream revision `3e51957e43f1c15b002705a20bd43e0b349a7075`.

[Upstream GR07 repository](https://github.com/analogicus/jnw_gr07_sky130a) · [GR07 design documentation](https://analogicus.github.io/jnw_gr07_sky130a/) · [SKY130 device documentation](https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html)
