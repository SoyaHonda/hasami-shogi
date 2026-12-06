#include "LedIndex.h"

int ledIndex(int r, int c, int n) {
  const int k = (r % 2 == 0) ? c : (n - 1 - c);
  return (r * n + k) * LEDS_PER_SQUARE;
}
