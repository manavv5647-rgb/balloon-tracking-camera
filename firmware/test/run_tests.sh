#!/bin/sh
# Compiles the Arduino firmware for this computer (with fake hardware) and runs its checks.
set -e
cd "$(dirname "$0")"
OUT="${TMPDIR:-/tmp}/balloon_firmware_test"
c++ -std=c++11 -Wall -Wextra -Werror -I stubs firmware_test.cpp -o "$OUT"
"$OUT"
