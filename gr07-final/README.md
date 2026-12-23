# GR07 wearable PTAT workspace

Start with [RESULTS.md](RESULTS.md). The isolated design lives in `../jnw_gr07_wearable` on branch `wearable-ptat`, based on `3e51957e43f1c15b002705a20bd43e0b349a7075`. The original detached checkout had two locally edited plot files. The cached `wulffern/aicex:24.04_0.1.6` Docker image serves the existing `/work` mount. Xschem 3.4.6, ngspice 43+ and Magic 8.3.505 were observed in that image. [Toolchain and PDK identity](toolchain.txt)

## Reproduce from Linux or WSL

Run `bash setup.sh` as described in the [main README](../README.md#load-and-rerun), then continue from the repository root.

```sh
cd gr07-final
./run-in-docker.sh bash -c 'cd /work/jnw_gr07_wearable/work && make xsch CELL=wearable_ptat_core'
./run-in-docker.sh /work/.gr07-venv/bin/python /work/gr07-final/sweep_ptat.py screen /work/gr07-final/screen-replay
./run-in-docker.sh /work/.gr07-venv/bin/python /work/gr07-final/sweep_ptat.py schematic /work/gr07-final/schematic-replay \
  --netlist /work/jnw_gr07_wearable/work/xsch/wearable_ptat_core.spice --ratio 8 --target 15 --length 6.975
```

Use fresh run directory names. The Docker helper uses your Linux UID and mounts the upstream checkout and dependency directories read-only. `sweep_ptat.py` imports the legacy YAML and calibration analyzer preserved in `reference/`.

- [Editable schematic](../jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.sch), [symbol](../jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.sym), [Xschem netlist](sources/schematic-20261216-120140/wearable_ptat_core.spice)
- [Full sweep](sweep.csv), [score table](summary.csv), [screening decks and ngspice logs](screen-20261216-115757/), [schematic replay decks and ngspice logs](schematic-20261216-120140/)
- [Plot and report source](report_ptat.py) and [file inventory](FILES.txt)

## Live demonstration

1. Show the physical SKY130 resistor pair, Q1 and Q2, the compensation capacitor and transistor-level amplifier in the schematic.
2. Open the current and signed residual curves in `RESULTS.md`. Explain the external 0.5 V clamp, ideal 100 kΩ readout and core-supply power boundary.
3. Use the 25, 33 and 40 °C raw readings to independently recalculate one calibration residual, then show the process-corner and physical verification evidence.

## Re-run physical verification

Run the project targets from the adaptation work directory through the local image. Use a separate adaptation copy if preserving prior Makefile outputs.

```sh
./run-in-docker.sh bash -c 'cd /work/jnw_gr07_wearable/work && make drc cdl lvs lpe CELL=wearable_ptat_core'
./run-in-docker.sh bash -c 'cd /work/jnw_gr07_wearable/work && make lper CELL=wearable_ptat_core'
./run-in-docker.sh bash -c 'cd /work/jnw_gr07_wearable/work && make gds CELL=wearable_ptat_core'
./run-in-docker.sh /work/.gr07-venv/bin/python /work/gr07-final/sweep_ptat.py pex /work/gr07-final/pex-replay \
  --netlist /work/gr07-final/physical/verify-20261216-120450/lpe/wearable_ptat_core_lper_ngspice.spi --ratio 8 --target 15 --length 6.975
```

The stock RC check exits with an LVS failure. See the physical verification note for the diagnostic, unchanged extraction, name-only simulator normalization and GDS readback. [Physical verification](physical/verify-20261216-120450/VERIFICATION.md) · [PDK metadata](PDK_NODEINFO.json)
