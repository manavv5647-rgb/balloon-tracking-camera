// camera_logic.h - the decision-making part of the Arduino firmware.
//
// Kept separate from the hardware code (balloon_camera.ino) so it can be
// tested on a computer. Angles are in TENTHS of a degree (900 = 90.0 deg).
//
// Rules this logic enforces:
//   * angles are always kept inside the limits
//   * servos move at most maxStepPerTick per tick (smooth motion)
//   * if no command arrives for commandTimeoutMs, the servos hold still
//   * if servo power is off (stop button pressed), commands are ignored and
//     the servos hold still until power comes back

#ifndef BALLOON_CAMERA_LOGIC_H
#define BALLOON_CAMERA_LOGIC_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace bc {

struct Limits {
  int16_t panMin, panMax, tiltMin, tiltMax;
};

struct Config {
  Limits limits;
  int16_t panCenter, tiltCenter;
  uint16_t commandTimeoutMs;
  int16_t maxStepPerTick;
  uint16_t powerMinMv;
  bool usePowerSense;
};

enum CommandType { CMD_NONE, CMD_MOVE, CMD_INFO, CMD_BAD };

struct Command {
  CommandType type;
  int16_t pan;
  int16_t tilt;
};

inline int16_t clamp16(int16_t v, int16_t lo, int16_t hi) {
  return v < lo ? lo : (v > hi ? hi : v);
}

inline int16_t stepToward(int16_t current, int16_t target, int16_t maxStep) {
  int16_t diff = target - current;
  if (diff > maxStep) return current + maxStep;
  if (diff < -maxStep) return current - maxStep;
  return target;
}

// 0..1800 tenths of a degree -> servo pulse width in microseconds.
inline int16_t angleToMicros(int16_t tenths, int16_t minUs, int16_t maxUs) {
  return (int16_t)(minUs + (int32_t)tenths * (maxUs - minUs) / 1800);
}

// Analog reading (0..1023 at 5 V) through a voltage divider -> millivolts.
// dividerX100 = 200 for two equal resistors (the voltage is halved).
inline uint16_t adcToMillivolts(uint16_t adc, uint16_t dividerX100) {
  return (uint16_t)((uint32_t)adc * 5000UL * dividerX100 / (1023UL * 100UL));
}

// Collects characters until a newline. Overlong lines are flagged and discarded.
class LineReader {
 public:
  static const uint8_t kMax = 31;
  LineReader() : len_(0), overflow_(false), lastOverflowed_(false) { buf_[0] = '\0'; }

  // Returns true when a full line has ended; read it with line().
  bool feed(char c) {
    if (c == '\r') return false;
    if (c == '\n') {
      lastOverflowed_ = overflow_;
      buf_[overflow_ ? 0 : len_] = '\0';
      len_ = 0;
      overflow_ = false;
      return true;
    }
    if (len_ < kMax) {
      buf_[len_++] = c;
    } else {
      overflow_ = true;
    }
    return false;
  }

  const char* line() const { return buf_; }
  bool overflowed() const { return lastOverflowed_; }

 private:
  char buf_[kMax + 1];
  uint8_t len_;
  bool overflow_;
  bool lastOverflowed_;
};

inline bool parseNumber(const char*& p, long& out) {
  while (*p == ' ') ++p;
  char* end = 0;
  out = strtol(p, &end, 10);
  if (end == p) return false;
  p = end;
  return true;
}

// "M 900 955" -> move, "?" -> info, "" -> nothing, anything else -> bad.
inline Command parseCommand(const char* s) {
  Command cmd = {CMD_NONE, 0, 0};
  while (*s == ' ') ++s;
  if (*s == '\0') return cmd;
  if (s[0] == '?' && s[1] == '\0') {
    cmd.type = CMD_INFO;
    return cmd;
  }
  if (*s == 'M') {
    const char* p = s + 1;
    long a = 0, b = 0;
    if (parseNumber(p, a) && parseNumber(p, b)) {
      while (*p == ' ') ++p;
      if (*p == '\0' && a >= -30000 && a <= 30000 && b >= -30000 && b <= 30000) {
        cmd.type = CMD_MOVE;
        cmd.pan = (int16_t)a;
        cmd.tilt = (int16_t)b;
        return cmd;
      }
    }
  }
  cmd.type = CMD_BAD;
  return cmd;
}

class CameraLogic {
 public:
  explicit CameraLogic(const Config& cfg)
      : cfg_(cfg),
        pan_(cfg.panCenter), tilt_(cfg.tiltCenter),
        targetPan_(cfg.panCenter), targetTilt_(cfg.tiltCenter),
        lastCommandMs_(0), hasCommand_(false), timedOut_(true), powerOn_(true), servoMv_(0) {}

  void onMove(int16_t pan, int16_t tilt, uint32_t nowMs) {
    lastCommandMs_ = nowMs;
    hasCommand_ = true;
    // While servo power is off, tick() keeps resetting the target to the current
    // position, so commands sent during that time never cause a move.
    targetPan_ = clamp16(pan, cfg_.limits.panMin, cfg_.limits.panMax);
    targetTilt_ = clamp16(tilt, cfg_.limits.tiltMin, cfg_.limits.tiltMax);
  }

  // Call every tick (20 ms). servoMv is the measured servo supply voltage.
  void tick(uint32_t nowMs, uint16_t servoMv) {
    servoMv_ = servoMv;
    powerOn_ = !cfg_.usePowerSense || servoMv >= cfg_.powerMinMv;
    // Unsigned subtraction keeps working when millis() wraps around after 49 days.
    timedOut_ = !hasCommand_ || (uint32_t)(nowMs - lastCommandMs_) > cfg_.commandTimeoutMs;
    if (!powerOn_ || timedOut_) {
      targetPan_ = pan_;
      targetTilt_ = tilt_;
      return;
    }
    pan_ = stepToward(pan_, targetPan_, cfg_.maxStepPerTick);
    tilt_ = stepToward(tilt_, targetTilt_, cfg_.maxStepPerTick);
  }

  int16_t pan() const { return pan_; }
  int16_t tilt() const { return tilt_; }
  bool timedOut() const { return timedOut_; }
  bool powerOn() const { return powerOn_; }
  uint16_t servoMv() const { return servoMv_; }
  uint8_t flags() const { return (timedOut_ ? 1 : 0) | (powerOn_ ? 0 : 2); }

  // Writes "S <pan> <tilt> <mV> <flags>" into buf.
  void formatStatus(char* buf, size_t size) const {
    snprintf(buf, size, "S %d %d %u %u", (int)pan_, (int)tilt_, (unsigned)servoMv_, (unsigned)flags());
  }

 private:
  Config cfg_;
  int16_t pan_, tilt_, targetPan_, targetTilt_;
  uint32_t lastCommandMs_;
  bool hasCommand_, timedOut_, powerOn_;
  uint16_t servoMv_;
};

}  // namespace bc

#endif
