# MECH5950 wearable PTAT temperature sensor

This project adapts the SKY130 GR07 current-output core for a wearable die-temperature study. The selected core uses an 8:1 PNP area ratio and a simulated 14.996 kΩ high-poly resistor pair. At 1.8 V, the extracted design achieved 1.178 mV/°C minimum sensitivity and 27.40 µW peak core power from 25–40 °C. Its 0.057 °C error uses a two-point calibration of the extracted response.

## Browse the results

- [Final presentation (PDF)](deliverables/MECH5950_FinalSlides_Wearable_PTAT.pdf)
- [Full results and verification](gr07-final/RESULTS.md)
- [Schematic figure](gr07-final/plots/wearable_ptat_core.svg) and [editable Xschem source](jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.sch)
- [Sweep CSV](gr07-final/sweep.csv), [score table](gr07-final/summary.csv), and [calibration check](gr07-final/AI_VERIFICATION_LOG.md)
- [Editable Magic layout](jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.mag), [GDSII](gr07-final/physical/verify-20261216-120450/gds/wearable_ptat_core.gds), and [physical verification notes](gr07-final/physical/verify-20261216-120450/VERIFICATION.md)

## Load and rerun

To load the editable design and run the same EDA flow, use Linux or WSL Ubuntu with Git, Python 3 and a working Docker Linux engine.

```sh
git clone --branch mech5950-submission https://github.com/Nurbergen001/mech5950-wearable-ptat.git
cd mech5950-wearable-ptat
bash setup.sh
```

`setup.sh` retrieves the recorded upstream revisions and Docker image, restores the original supporting cells alongside the wearable adaptation, and sets up the Python environment. From the repository root, follow the [replay commands](gr07-final/README.md#reproduce-from-linux-or-wsl). The tool flow was verified on WSL Ubuntu 24.04.

Upstream design credit goes to Reidar Arne Eidsvik Nerheim, Pol Batalle Largo and Tord Olsen Sætermo and the GR07 team at NTNU. [Upstream GR07 repository](https://github.com/analogicus/jnw_gr07_sky130a)
