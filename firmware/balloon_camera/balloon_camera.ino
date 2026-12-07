// Balloon Tracking Camera - Arduino Uno firmware
// ------------------------------------------------
// Receives pan/tilt angles from the Mac over USB and drives two hobby servos.
// Upload this with the Arduino IDE (Tools > Board > Arduino Uno).
//
// Wiring (see docs/wiring.md for the full diagram):
//   D9   -> pan servo signal  (orange/yellow wire)
//   D10  -> tilt servo signal (orange/yellow wire)
//   A0   -> middle of the two 10k resistors that measure servo power (optional)
//   GND  -> servo power supply ground (MUST be connected)
//   Servo red wires go to the separate 5-6 V supply, NEVER to the Arduino's 5V pin.

#include <Servo.h>
#include "camera_logic.h"

// ---------- Settings you might change ----------
const uint8_t PAN_PIN = 9;
const uint8_t TILT_PIN = 10;
const uint8_t POWER_SENSE_PIN = A0;

// Set to false if you did NOT wire the two 10k resistors to A0.
const bool USE_POWER_SENSE = true;

// Pulse widths for 0 and 180 degrees. 500-2500 suits MG996R/MG90S servos.
// If your servo buzzes at the ends of its travel, try 600 and 2400.
const int16_t SERVO_MIN_US = 500;
const int16_t SERVO_MAX_US = 2500;

// Limits and center in TENTHS of a degree. Keep these the same as the
// servos: section of config.yaml (pan 10-170, tilt 50-140 by default).
const bc::Config CONFIG = {
  {100, 1700, 500, 1400},  // panMin, panMax, tiltMin, tiltMax
  900,                     // panCenter
  950,                     // tiltCenter
  500,                     // commandTimeoutMs: hold still if the Mac goes quiet this long
  40,                      // maxStepPerTick: 4.0 degrees per 20 ms = 200 degrees/second
  4000,                    // powerMinMv: below 4.0 V counts as "servo power off"
  USE_POWER_SENSE
};
// -----------------------------------------------

const uint16_t TICK_MS = 20;
const uint16_t STATUS_MS = 100;
const uint16_t DIVIDER_X100 = 200;  // two equal resistors halve the voltage

Servo panServo;
Servo tiltServo;
bc::CameraLogic logic(CONFIG);
bc::LineReader reader;
uint32_t lastTickMs = 0;
uint32_t lastStatusMs = 0;

void printReady() {
  Serial.println(F("READY balloon_camera v1"));
}

void writeServos() {
  panServo.writeMicroseconds(bc::angleToMicros(logic.pan(), SERVO_MIN_US, SERVO_MAX_US));
  tiltServo.writeMicroseconds(bc::angleToMicros(logic.tilt(), SERVO_MIN_US, SERVO_MAX_US));
}

uint16_t readServoMillivolts() {
  if (!USE_POWER_SENSE) return 0;
  return bc::adcToMillivolts((uint16_t)analogRead(POWER_SENSE_PIN), DIVIDER_X100);
}

void handleLine(const char* line, bool overflowed) {
  if (overflowed) {
    Serial.println(F("E line too long"));
    return;
  }
  bc::Command cmd = bc::parseCommand(line);
  switch (cmd.type) {
    case bc::CMD_MOVE:
      logic.onMove(cmd.pan, cmd.tilt, millis());
      break;
    case bc::CMD_INFO:
      printReady();
      break;
    case bc::CMD_BAD:
      Serial.println(F("E bad command"));
      break;
    case bc::CMD_NONE:
      break;
  }
}

void updateLed(uint32_t now) {
  // Solid = following commands. Slow blink = waiting for the Mac. Fast blink = servo power off.
  bool on;
  if (!logic.powerOn()) {
    on = (now / 60) % 2;
  } else if (logic.timedOut()) {
    on = (now / 500) % 2;
  } else {
    on = true;
  }
  digitalWrite(LED_BUILTIN, on ? HIGH : LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
  writeServos();  // set the center position BEFORE attaching, so the servos don't jump
  // Passing the pulse range matters: without it the Servo library limits pulses to 544-2400 us.
  panServo.attach(PAN_PIN, SERVO_MIN_US, SERVO_MAX_US);
  tiltServo.attach(TILT_PIN, SERVO_MIN_US, SERVO_MAX_US);
  writeServos();
  lastTickMs = millis();
  lastStatusMs = lastTickMs;
  printReady();
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (reader.feed(c)) handleLine(reader.line(), reader.overflowed());
  }

  uint32_t now = millis();
  if ((uint32_t)(now - lastTickMs) >= TICK_MS) {
    lastTickMs = now;
    logic.tick(now, readServoMillivolts());
    writeServos();
    updateLed(now);
  }
  if ((uint32_t)(now - lastStatusMs) >= STATUS_MS) {
    lastStatusMs = now;
    char status[32];
    logic.formatStatus(status, sizeof(status));
    Serial.println(status);
  }
}
