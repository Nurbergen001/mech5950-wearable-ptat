# Arduino Mega 2560 thermistor benchmark

[Sketch](Arduino_Thermistor_Benchmark/Arduino_Thermistor_Benchmark.ino) · [Measurements](Thermistor_Benchmark_Measurements.csv) · [Plot script](plot_benchmark.py)

The bench circuit measures an NTC thermistor over the same 25–40 °C interval used for the SKY130 simulations. Resistance decreases as the thermistor warms, raising the voltage across the fixed resistor. The Mega reads this voltage at A0 and lights an LED outside the calibrated count range.

## Wiring and acquisition

```text
 5 V ─── NTC thermistor ───┬─── 10 kΩ ─── GND
                           A0

 D52 ─── 330 Ω ─── LED anode (+) → cathode (−) ─── GND
```

1. With power disconnected, wire the divider and LED as shown. Use the Mega 2560's default 10-bit ADC reference and 5 V supply.
2. In Arduino IDE, open `Arduino_Thermistor_Benchmark/Arduino_Thermistor_Benchmark.ino` and select **Arduino Mega or Mega 2560** and the board's port. The sketch uses the standard Arduino AVR core.
3. Set `TARGET_C` to the plate setpoint before uploading each run. The supplied sketch labels rows as 40 °C by default. Use `NAN` for an unknown setpoint. This field labels the data manually.
4. Open Serial Monitor at **115200 baud**. Allow the reading to stabilize at each setpoint and save the CSV output. Each row uses 16 consecutive ADC samples rounded to one mean count. The loop waits 100 ms between batches.
5. For a new setup, check the endpoint counts at 25 and 40 °C before using the indicator. The supplied thresholds turn D52 on below 55 or above 81 counts. Both endpoints are inside the range. The LED indicates a calibration-range excursion.

## Recorded sweep

![ADC count and signed temperature residual versus plate setpoint](benchmark.png)

| Plate setpoint | Mean count | A0 voltage | NTC resistance | Divider power | NTC power |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 25 °C | 55 | 268.817 mV | 176.00 kΩ | 134.409 µW | 127.182 µW |
| 30 °C | 64 | 312.805 mV | 149.84 kΩ | 156.403 µW | 146.618 µW |
| 35 °C | 72 | 351.906 mV | 132.08 kΩ | 175.953 µW | 163.569 µW |
| 40 °C | 81 | 395.894 mV | 116.30 kΩ | 197.947 µW | 182.274 µW |

For a rounded count $C$, the sketch uses $V = 5C/1023$ volts and $I = V/10000$ amperes. It derives thermistor resistance as $(5-V)/I$, total divider power as $5I$, and thermistor power as $(5-V)I$. These estimates assume nominal component and supply values. The divider power includes the thermistor and fixed resistor and excludes the Mega and indicator LED.

### Two-point calibration

The plot script converts counts to temperature offline using the two recorded endpoints.

$$
\hat T(C) = 25 + 15\frac{C-55}{81-55}
$$

The endpoint voltage slope is **8.472 mV/°C**. One integer count corresponds to **0.577 °C** along this line. The largest absolute residual across the 14 interior points is **0.269 °C**, at 27 °C and 38 °C. The two endpoint residuals are zero by construction.

The CSV contains one rounded count per setpoint. An independent contact-temperature reference and repeated readings would be needed to estimate absolute accuracy and repeatability. The [PTAT results](../gr07-final/RESULTS.md) use simulated die temperature and an ideal readout. Comparing the two curves illustrates the same calibration method under different test conditions.

## Reproduce the figure

From the repository root, use Python 3 with Matplotlib (tested with 3.10.8).

```sh
python3 -m pip install matplotlib==3.10.8
python3 arduino/plot_benchmark.py
```

The script checks the electrical columns against the rounded ADC counts, prints the endpoint slope and maximum interior residual, and writes `arduino/benchmark.png`.
