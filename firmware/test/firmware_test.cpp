// Runs the real Arduino firmware on a computer against fake hardware.
// Build and run:  ./firmware/test/run_tests.sh

#include <cassert>
#include <cstdio>
#include <string>

#include "Arduino.h"
#include "Servo.h"

namespace fake {
uint32_t now_ms = 0;
int analog_value = 1023 * 5000 / 10000;  // 5.0 V servo supply through the 10k/10k divider
int led_state = 0;
}  // namespace fake
FakeSerial Serial;

#include "../balloon_camera/balloon_camera.ino"

static int failures = 0;
#define CHECK(cond)                                                    \
  do {                                                                 \
    if (!(cond)) {                                                     \
      std::printf("  FAILED line %d: %s\n", __LINE__, #cond);          \
      ++failures;                                                      \
    }                                                                  \
  } while (0)

static void run_for(uint32_t ms) {
  for (uint32_t i = 0; i < ms; ++i) {
    fake::now_ms += 1;
    loop();
  }
}

static std::string last_status() {
  const std::string& out = Serial.output;
  size_t pos = out.rfind("S ");
  if (pos == std::string::npos) return "";
  size_t end = out.find("\r\n", pos);
  return out.substr(pos, end - pos);
}

static void reset_firmware() {
  fake::now_ms = 1000;
  fake::analog_value = 512;
  Serial.input.clear();
  Serial.output.clear();
  logic = bc::CameraLogic(CONFIG);
  reader = bc::LineReader();
  panServo = Servo();
  tiltServo = Servo();
  setup();
}

static int pan_us(int tenths) { return bc::angleToMicros(tenths, SERVO_MIN_US, SERVO_MAX_US); }

static void test_logic_helpers() {
  std::printf("logic helpers\n");
  CHECK(bc::clamp16(50, 100, 200) == 100);
  CHECK(bc::clamp16(250, 100, 200) == 200);
  CHECK(bc::stepToward(900, 1000, 40) == 940);
  CHECK(bc::stepToward(900, 880, 40) == 880);
  CHECK(bc::stepToward(900, 800, 40) == 860);
  CHECK(bc::angleToMicros(0, 500, 2500) == 500);
  CHECK(bc::angleToMicros(900, 500, 2500) == 1500);
  CHECK(bc::angleToMicros(1800, 500, 2500) == 2500);
  CHECK(bc::adcToMillivolts(512, 200) == 5004);
  CHECK(bc::adcToMillivolts(0, 200) == 0);
}

static void test_parser() {
  std::printf("command parser\n");
  bc::Command c = bc::parseCommand("M 900 955");
  CHECK(c.type == bc::CMD_MOVE && c.pan == 900 && c.tilt == 955);
  c = bc::parseCommand("M1200 600");
  CHECK(c.type == bc::CMD_MOVE && c.pan == 1200 && c.tilt == 600);
  CHECK(bc::parseCommand("").type == bc::CMD_NONE);
  CHECK(bc::parseCommand("?").type == bc::CMD_INFO);
  CHECK(bc::parseCommand("M 900").type == bc::CMD_BAD);
  CHECK(bc::parseCommand("M 900 955 7").type == bc::CMD_BAD);
  CHECK(bc::parseCommand("M abc def").type == bc::CMD_BAD);
  CHECK(bc::parseCommand("X 1 2").type == bc::CMD_BAD);
  CHECK(bc::parseCommand("M 99999 1").type == bc::CMD_BAD);

  bc::LineReader r;
  const char* text = "M 1 2\r\n";
  bool done = false;
  for (const char* p = text; *p; ++p) done = r.feed(*p);
  CHECK(done && std::string(r.line()) == "M 1 2" && !r.overflowed());
  std::string longline(60, '9');
  longline += "\n";
  for (char ch : longline) done = r.feed(ch);
  CHECK(done && r.overflowed() && std::string(r.line()).empty());
}

static void test_boot_says_ready_and_centers_without_jumping() {
  std::printf("boot\n");
  reset_firmware();
  CHECK(Serial.output.find("READY balloon_camera v1") != std::string::npos);
  CHECK(panServo.wroteBeforeAttach && tiltServo.wroteBeforeAttach);
  CHECK(panServo.pin == 9 && tiltServo.pin == 10);
  CHECK(panServo.micros == pan_us(900));
  CHECK(tiltServo.micros == pan_us(950));
}

static void test_moves_smoothly_to_commanded_angles() {
  std::printf("smooth movement\n");
  reset_firmware();
  Serial.input += "M 1300 950\n";
  run_for(21);  // one tick: at most 4 degrees
  CHECK(panServo.micros > pan_us(900) && panServo.micros <= pan_us(940));
  for (int i = 0; i < 10; ++i) {  // keep the commands coming, like the Mac does
    Serial.input += "M 1300 950\n";
    run_for(33);
  }
  CHECK(panServo.micros == pan_us(1300));
  CHECK(last_status() == "S 1300 950 5004 0");
}

static void test_angles_are_clamped_to_limits() {
  std::printf("limits\n");
  reset_firmware();
  for (int i = 0; i < 40; ++i) {
    Serial.input += "M 3000 0\n";
    run_for(33);
  }
  CHECK(logic.pan() == 1700);
  CHECK(logic.tilt() == 500);
}

static void test_full_pulse_range_reaches_the_servos() {
  std::printf("pulse range\n");
  reset_firmware();
  CHECK(panServo.minUs == SERVO_MIN_US && panServo.maxUs == SERVO_MAX_US);
  panServo.writeMicroseconds(SERVO_MIN_US);
  CHECK(panServo.micros == SERVO_MIN_US);  // not cut off at the library's 544 us default
  panServo.writeMicroseconds(SERVO_MAX_US);
  CHECK(panServo.micros == SERVO_MAX_US);
}

static void test_holds_still_mid_move_when_commands_stop() {
  std::printf("safety timeout (logic)\n");
  bc::Config slow = CONFIG;
  slow.maxStepPerTick = 5;  // slow servo, so the move is still going when commands stop
  bc::CameraLogic l(slow);
  l.onMove(1700, 950, 0);
  for (uint32_t t = 20; t <= 2000; t += 20) l.tick(t, 5000);
  CHECK(l.timedOut());
  CHECK(l.pan() > 900 && l.pan() < 1100);  // moved for ~500 ms, then stopped
  int held = l.pan();
  for (uint32_t t = 2020; t <= 4000; t += 20) l.tick(t, 5000);
  CHECK(l.pan() == held);
}

static void test_reports_timeout_when_the_mac_goes_quiet() {
  std::printf("safety timeout (firmware)\n");
  reset_firmware();
  Serial.input += "M 1000 950\n";
  run_for(100);
  CHECK(!logic.timedOut());
  run_for(600);
  CHECK(logic.timedOut());
  CHECK(last_status().substr(last_status().size() - 1) == "1");
}

static void test_stop_button_ignores_commands_until_power_returns() {
  std::printf("stop button\n");
  reset_firmware();
  fake::analog_value = 20;  // servo supply cut
  for (int i = 0; i < 10; ++i) {
    Serial.input += "M 1300 950\n";
    run_for(33);
  }
  CHECK(logic.pan() == 900);
  CHECK(!logic.powerOn());
  CHECK(last_status().substr(last_status().size() - 1) == "2");
  fake::analog_value = 512;  // power back
  for (int i = 0; i < 20; ++i) {
    Serial.input += "M 1300 950\n";
    run_for(33);
  }
  CHECK(logic.pan() == 1300);
}

static void test_bad_and_info_commands_get_replies() {
  std::printf("replies\n");
  reset_firmware();
  Serial.output.clear();
  Serial.input += "hello\n?\n";
  run_for(5);
  CHECK(Serial.output.find("E bad command") != std::string::npos);
  CHECK(Serial.output.find("READY balloon_camera v1") != std::string::npos);
}

static void test_status_is_sent_ten_times_a_second() {
  std::printf("status rate\n");
  reset_firmware();
  Serial.output.clear();
  run_for(1000);
  size_t count = 0;
  for (size_t pos = Serial.output.find("S "); pos != std::string::npos; pos = Serial.output.find("S ", pos + 1))
    ++count;
  CHECK(count >= 9 && count <= 11);
}

static void test_survives_millis_wraparound() {
  std::printf("millis wraparound\n");
  reset_firmware();
  fake::now_ms = 0xFFFFFF00u;
  lastTickMs = fake::now_ms;
  lastStatusMs = fake::now_ms;
  for (int i = 0; i < 20; ++i) {
    Serial.input += "M 1100 950\n";
    run_for(33);
  }
  CHECK(logic.pan() == 1100);
  CHECK(!logic.timedOut());
}

int main() {
  test_logic_helpers();
  test_parser();
  test_boot_says_ready_and_centers_without_jumping();
  test_moves_smoothly_to_commanded_angles();
  test_angles_are_clamped_to_limits();
  test_full_pulse_range_reaches_the_servos();
  test_holds_still_mid_move_when_commands_stop();
  test_reports_timeout_when_the_mac_goes_quiet();
  test_stop_button_ignores_commands_until_power_returns();
  test_bad_and_info_commands_get_replies();
  test_status_is_sent_ten_times_a_second();
  test_survives_millis_wraparound();
  if (failures) {
    std::printf("%d firmware check(s) FAILED\n", failures);
    return 1;
  }
  std::printf("All firmware checks passed\n");
  return 0;
}
