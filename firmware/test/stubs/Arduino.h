// Minimal stand-in for the Arduino core, so the firmware compiles and runs on a computer for testing.
#ifndef FAKE_ARDUINO_H
#define FAKE_ARDUINO_H

#include <stdint.h>
#include <stdio.h>
#include <string>

#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT 0
#define A0 14
#define LED_BUILTIN 13
#define F(text) (text)

namespace fake {
extern uint32_t now_ms;
extern int analog_value;
extern int led_state;
}  // namespace fake

inline uint32_t millis() { return fake::now_ms; }
inline void pinMode(uint8_t, uint8_t) {}
inline void digitalWrite(uint8_t pin, uint8_t value) {
  if (pin == LED_BUILTIN) fake::led_state = value;
}
inline int analogRead(uint8_t) { return fake::analog_value; }

class FakeSerial {
 public:
  std::string input;
  std::string output;
  void begin(long) {}
  int available() { return (int)input.size(); }
  int read() {
    if (input.empty()) return -1;
    char c = input[0];
    input.erase(0, 1);
    return (unsigned char)c;
  }
  void println(const char* s) {
    output += s;
    output += "\r\n";
  }
};

extern FakeSerial Serial;

#endif
