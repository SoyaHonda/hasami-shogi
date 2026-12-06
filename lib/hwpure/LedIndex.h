#pragma once

// Two WS2812B LEDs per square (60 LED/m tape, 16.7 mm apart on 33.3 mm squares).
constexpr int LEDS_PER_SQUARE = 2;

// First LED of square (r, c) on an n x n board wired serpentine by rows: even rows run
// left to right, odd rows right to left; a square's two LEDs follow its row's direction,
// so the second one is ledIndex + 1.
int ledIndex(int r, int c, int n);
