// Arduino Mega 2560, 10-bit ADC. NTC above the fixed resistor.
// Wiring: 5V -- NTC -- A0 -- fixed resistor -- GND.
// LED: pin 52 -- 330 ohm resistor -- LED anode; cathode to GND.
#include <Arduino.h>
#include <math.h>

const uint8_t SENSOR_PIN = A0;
const uint8_t LED_PIN = 52;
const uint8_t SAMPLE_COUNT = 16;
const float SUPPLY_V = 5.0f;
const float R_FIXED_OHM = 10000.0f;

// Enter the known plate setpoint for each run. Leave NAN if unknown.
// This is a test setting, not a temperature measured by the Arduino.
const float TARGET_C = 40;

// Rounded endpoint counts for the NTC calibration, 25 and 40 °C.
const int LOW_COUNT = 55;
const int HIGH_COUNT = 81;

void setup() {
  Serial.begin(115200);
  analogReference(DEFAULT);
  pinMode(SENSOR_PIN, INPUT);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  Serial.println(F("target_C,mean_adc_count,mean_v_out_mV,mean_r_ntc_ohm,mean_p_div_uW,mean_p_ntc_uW"));
}

void loop() {
  unsigned long sum = 0;
  for (uint8_t i = 0; i < SAMPLE_COUNT; ++i) {
    sum += analogRead(SENSOR_PIN);
  }
  // Round the mean to the nearest integer, as in the benchmark CSV.
  const int adc = (sum + SAMPLE_COUNT / 2) / SAMPLE_COUNT;
  const float ratio = adc / 1023.0f;
  const float vOut = SUPPLY_V * ratio;
  const float current = vOut / R_FIXED_OHM;  // Needed for power calculations.
  const float rNtc = (adc > 0 && adc < 1023)
      ? R_FIXED_OHM * (1.0f / ratio - 1.0f) : NAN;
  const float pDivider = SUPPLY_V * current;
  const float pNtc = (SUPPLY_V - vOut) * current;

  // LED on outside the calibrated interval, off inside (endpoints included).
  digitalWrite(LED_PIN, (adc < LOW_COUNT || adc > HIGH_COUNT) ? HIGH : LOW);

  if (isfinite(TARGET_C)) Serial.print(TARGET_C, 1);
  Serial.print(',');
  Serial.print(adc);
  Serial.print(',');
  Serial.print(vOut * 1000.0f, 3);
  Serial.print(',');
  if (isfinite(rNtc)) Serial.print(rNtc, 2);
  Serial.print(',');
  Serial.print(pDivider * 1.0e6f, 3);
  Serial.print(',');
  Serial.println(pNtc * 1.0e6f, 3);
  delay(100);
}
