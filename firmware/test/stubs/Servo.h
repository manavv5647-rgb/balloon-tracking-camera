// Stand-in for the Arduino Servo library: remembers the last pulse width written.
#ifndef FAKE_SERVO_H
#define FAKE_SERVO_H

class Servo {
 public:
  // Like the real library: pulses are clamped to 544-2400 us unless attach() is given a range.
  int pin = -1;
  int micros = 1500;
  int minUs = 544;
  int maxUs = 2400;
  bool attached = false;
  bool wroteBeforeAttach = false;
  void attach(int p) { attach(p, 544, 2400); }
  void attach(int p, int lo, int hi) {
    pin = p;
    minUs = lo;
    maxUs = hi;
    attached = true;
  }
  void writeMicroseconds(int us) {
    if (!attached) wroteBeforeAttach = true;
    micros = us < minUs ? minUs : (us > maxUs ? maxUs : us);
  }
};

#endif
