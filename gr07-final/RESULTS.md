# MECH5950 wearable PTAT results

The selected `wearable_ptat_core` uses an **N = 8** PNP bank and two SKY130 high-poly segments in series. Each segment is **0.36 µm × 6.975 µm** (W × L). The measured pair resistance is **14.9957 kΩ at 27 °C** with 50 mV across the pair. The generated transistor-level schematic replay passed the nominal electrical targets with **1.2025 mV/°C** minimum slope, **0.0586 °C** maximum calibrated error and **28.067 µW** peak core power. [Editable schematic](../jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.sch) · [Generated SPICE](sources/schematic-20261216-120140/wearable_ptat_core.spice)

## Electrical comparison

| Case | Process | Minimum slope (mV/°C) | Max. error (°C) | Peak core power (µW) | I at 27 °C (µA) |
|---|---|---:|---:|---:|---:|
| Target | | ≥1.000 | ≤1.000 | ≤500 | |
| Standalone original X6 · ideal OTA | TT | 0.9882 | 0.0670 | 25.711 | 3.4715 |
| Unmodified revision 2 · transistor OTA | TT | 0.0494 | 0.0559 | 7.579 | 0.1585 |
| Revision 2 with ideal 10 kΩ · transistor OTA | TT | 2.0731 | 0.0053 | 38.689 | 5.6772 |
| Selected schematic at 1.8 V | TT | 1.2025 | 0.0586 | 28.067 | 3.8141 |
| Selected schematic at 1.7 V | SS | 1.1798 | 0.0375 | 24.888 | 3.6821 |
| Selected schematic at 1.9 V | FF | 1.2376 | 0.0523 | 31.453 | 3.9467 |
| Selected extracted RC at 1.8 V | TT | 1.1775 | 0.0572 | 27.400 | 3.7215 |

The comparison uses 25–40 °C at 1 °C increments, a 0.5 V output clamp and an ideal 100 kΩ conversion in post-processing. Power is measured VDD × supply current. The standalone deck includes the physical mirror, PNP and resistor branches plus the additional V_REF branch and an ideal OTA with no transistor-level quiescent draw. Revision 2 and the adapted core include all transistor-level OTA bias and compensation circuitry in VDD current. The ideal readout and clamp are external to both power measurements. The nominal replay differed from its screening deck by 0.000000 mV/°C and 0.000000 µW.

The original standalone physical-X6 replay agrees with the saved YAML at the overlapping temperatures, 30 and 40 °C. The earlier standalone runs with ideal 10 and 15 kΩ gave 1.8397 and 1.2192 mV/°C, respectively. The new grid measures real high-poly geometry and uses its temperature-dependent model. In the like-for-like revision-2 comparison with the ideal 10 kΩ sensing resistor, peak power decreased by 27.5%. The unmodified physical revision-2 chain draws 7.579 µW and falls below the sensitivity target. [Historical data](reference/summary.csv) · [Resistance sizing](screen-20261216-115757/resistors_27C.csv)

Calibration uses only 25 and 40 °C for each curve. Error is the maximum absolute residual over 26–39 °C. The minimum slope comes from adjacent 1 °C intervals. The simulator measured output and supply currents at two late times. The selected TT run differed by at most 0.001 nA across the two samples. Corner verdicts are TT passed, SS passed, FF passed. TT, SS and FF use the local `tt`, `ss` and `ff` process sections, all with the typical R/C section. Each deck measures the applied VDD. The temperature is uniform across the die in these runs. [Toolchain and PDK](toolchain.txt)

The extracted RC deck changed TT minimum slope by -0.02500 mV/°C and peak power by -0.6673 µW. Keeping the schematic calibration gave a maximum absolute error of 7.8622 °C over 25–40 °C. [Raw cross-calibration residuals](pex_schematic_calibration.csv)

![Current and signed calibration residuals](plots/current-calibration.png)

![Sensitivity and modeled core power](plots/sensitivity-power.png)

### Screening cases meeting the electrical targets

| Case | Process | Minimum slope (mV/°C) | Max. error (°C) | Peak core power (µW) | I at 27 °C (µA) |
|---|---|---:|---:|---:|---:|
| ideal_n4_r10k | TT | 1.0592 | 0.0734 | 26.927 | 3.6338 |
| ideal_n16_r20k | TT | 1.0259 | 0.0645 | 26.942 | 3.6406 |
| ideal_n8_r15k | TT | 1.0378 | 0.0675 | 26.947 | 3.6396 |
| ideal_n8_r14k | TT | 1.1149 | 0.0683 | 28.855 | 3.8994 |
| ideal_n8_r13p5k | TT | 1.1578 | 0.0688 | 29.914 | 4.0438 |
| rev2_n16_r22k | TT | 1.0443 | 0.0572 | 25.911 | 3.4342 |
| rev2_n8_r16p5k | TT | 1.0915 | 0.0577 | 26.147 | 3.4718 |
| rev2_n4_r11k | TT | 1.1843 | 0.0589 | 26.627 | 3.5488 |
| rev2_n16_r20k | TT | 1.1498 | 0.0579 | 27.803 | 3.7720 |
| rev2_n8_r15k | TT | 1.2025 | 0.0586 | 28.067 | 3.8141 |
| rev2_n4_r10k | TT | 1.3044 | 0.0600 | 28.565 | 3.8932 |
| rev2_n8_r14k | TT | 1.2896 | 0.0593 | 29.564 | 4.0809 |
| rev2_n8_r13p5k | TT | 1.3380 | 0.0596 | 30.395 | 4.2289 |

The selected 15 kΩ, N = 8 candidate reuses the revision-2 PNP placement. The 13.5 kΩ alternative gives more TT margin at higher power. N = 4 at 11 kΩ and N = 16 at 22 kΩ draw less TT power, and both require a different physical PNP bank. The TT results cover all 14 standalone candidates and eight transistor-level physical candidates. [Scores and geometry](summary.csv) · [Temperature points](sweep.csv) · [Screening runs](screen-20261216-115757/) · [Generated-schematic runs](schematic-20261216-120140/)

## Verification status

| Step | Status | Evidence |
|---|---|---|
| 2 · Editable schematic | Passed | [Schematic](../jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.sch), [regenerated SPICE](sources/schematic-20261216-120140/wearable_ptat_core.spice), port order `VDD I_OUT VSS`. |
| 3 · Electrical sweep | Passed | [TT, SS and FF replay](schematic-20261216-120140/summary.csv), [screening](screen-20261216-115757/summary.csv), [independent checks](AI_VERIFICATION_LOG.md). TT passed, SS passed, FF passed. |
| 4 · Magic layout | Passed | [Layout](../jnw_gr07_wearable/design/JNW_GR07_SKY130A/wearable_ptat_core.mag), [guarded resistor pair](physical/verify-20261216-120450/wearable_ptat_res_pair.mag), [resistor geometry](physical/verify-20261216-120450/wearable_ptat_res_body.mag). Extraction confirms both W/L values and all three ports. |
| 5 · DRC | Passed | [Magic report](physical/verify-20261216-120450/drc/wearable_ptat_core_drc.log) records **0 violations**. |
| 6 · LVS | Passed | [Netgen schematic LVS](physical/verify-20261216-120450/lvs/wearable_ptat_core_lvs.log) reports a unique match. |
| 7 · Extraction and replay | Passed | [TT RC replay](pex-20261216-120855/summary.csv), [original RC extraction](physical/verify-20261216-120450/lpe/wearable_ptat_core_lper.spi), [ngspice-compatible deck](physical/verify-20261216-120450/lpe/wearable_ptat_core_lper_ngspice.spi). The stock RC follow-up LVS failed. The [routing-contracted Netgen comparison](physical/verify-20261216-120450/lpe/rc-diagnostic-netgen.log) matched uniquely. |
| 8 · GDSII | Passed | [GDSII](physical/verify-20261216-120450/gds/wearable_ptat_core.gds), [Magic readback](physical/verify-20261216-120450/gds/read-back.log), [hierarchy audit](physical/verify-20261216-120450/gds/gds-hierarchy.txt). |


The progress note's 30→35 °C contact-surface step is a thermal model. It requires contact-stack properties and boundary conditions outside these isothermal electrical runs.

[Xschem schematic figure](plots/wearable_ptat_core.svg)

[Physical verification notes](physical/verify-20261216-120450/VERIFICATION.md)
