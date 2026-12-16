# AI verification log

| Engineering suggestion | Independent check | Observed outcome |
|---|---|---|
| Size real high-poly resistors from geometry | Bias the isolated series pair by 50 mV at 27 °C and compute voltage divided by measured current. | 14.99571 kΩ using W = 0.36 µm and L = 6.975 µm per segment. [Characterization](../screen-20261216-115757/resistors_27C.csv) |
| Scale N and R according to ln(N)/R | Use Boltzmann’s constant and elementary charge to compute ΔVBE at 300.15 K. Inspect generated PNP multiplicities. | ΔVBE = 53.78460 mV for N = 8. Dividing by the simulated pair resistance predicts 3.58667 µA. The transistor-level output is 3.81409 µA at 27 °C. Finite amplifier gain and unequal mirror drain voltages can shift the actual current. [Netlist](../sources/schematic-20261216-120140/wearable_ptat_core.spice) |
| Check the two-point fit directly | Read the unrounded TT current columns for 25, 33 and 40 °C. Evaluate `25 + 15 × (I33 − I25)/(I40 − I25) − 33`. | 3.789353, 3.887723, 3.972456 µA give +0.05857905 °C at 33 °C. The stored residual is +0.05857905 °C. [Rows](../schematic-20261216-120140/sweep.csv) |
| Keep the amplifier in the modeled supply boundary | Compare the generated topology and measure VDD current at the actual supply for each corner. | The selected schematic replays the screening result and models the transistor-level amplifier current. [Corner log](../schematic-20261216-120140/schematic_tt.log) |
| Check the historic baseline independently | Re-simulate the original X6 and compare the overlapping YAML samples. | Replay matches the 30 and 40 °C samples within the existing analyzer's 0.6% tolerance. [YAML](../reference/tran_SchGtKttTtVt.yaml) · [Raw simulation](../screen-20261216-115757/ideal_original_x6.log) |

Electrical sampling checks the steady-state output in SPICE. The progress-note thermal t90 refers to heat transfer from the contact surface to the die and requires a thermal-stack model.
