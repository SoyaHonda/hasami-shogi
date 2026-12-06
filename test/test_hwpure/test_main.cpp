#include <unity.h>
#include <cstring>
#include "BoardWatcher.h"
#include "HallClassify.h"
#include "LedIndex.h"
#include "MagnetControl.h"

void setUp() {}
void tearDown() {}

// Board from rows like ".M.\nH.H\n..." (H = human/N, M = machine/S).
static int parseBoard(const char* s, int8_t out[]) {
  int n = 0;
  while (s[n] && s[n] != '\n') n++;
  std::memset(out, 0, MAX_N * MAX_N);
  int r = 0, c = 0;
  for (const char* p = s; *p; ++p) {
    if (*p == '\n') { r++; c = 0; continue; }
    out[r * n + c] = *p == 'H' ? HUMAN : *p == 'M' ? MACHINE : EMPTY;
    c++;
  }
  return n;
}

// Explicit thresholds (not the DRV5053 defaults) for the classify() logic tests.
static const HallThresholds TH{2048, 300, 150, true};

static void test_classify_thresholds() {
  TEST_ASSERT_EQUAL_INT(EMPTY, classify(2048, EMPTY, TH));
  TEST_ASSERT_EQUAL_INT(EMPTY, classify(2048 + 299, EMPTY, TH));
  TEST_ASSERT_EQUAL_INT(EMPTY, classify(2048 - 299, EMPTY, TH));
  TEST_ASSERT_EQUAL_INT(MACHINE, classify(2048 + 300, EMPTY, TH));
  TEST_ASSERT_EQUAL_INT(HUMAN, classify(2048 - 300, EMPTY, TH));
  TEST_ASSERT_EQUAL_INT(MACHINE, classify(4095, EMPTY, TH));
  TEST_ASSERT_EQUAL_INT(HUMAN, classify(0, EMPTY, TH));
}

static void test_classify_south_low() {
  HallThresholds t = TH;
  t.southHigh = false;
  TEST_ASSERT_EQUAL_INT(HUMAN, classify(2048 + 400, EMPTY, t));
  TEST_ASSERT_EQUAL_INT(MACHINE, classify(2048 - 400, EMPTY, t));
}

static void test_classify_hysteresis() {
  // Between exit and enter: keep the previous decision.
  TEST_ASSERT_EQUAL_INT(EMPTY, classify(2048 + 200, EMPTY, TH));
  TEST_ASSERT_EQUAL_INT(MACHINE, classify(2048 + 200, MACHINE, TH));
  TEST_ASSERT_EQUAL_INT(HUMAN, classify(2048 - 200, HUMAN, TH));
  TEST_ASSERT_EQUAL_INT(MACHINE, classify(2048 + 150, MACHINE, TH));
  // Below exit: released.
  TEST_ASSERT_EQUAL_INT(EMPTY, classify(2048 + 149, MACHINE, TH));
  TEST_ASSERT_EQUAL_INT(EMPTY, classify(2048 - 149, HUMAN, TH));
  // Opposite pole beyond enter switches immediately.
  TEST_ASSERT_EQUAL_INT(HUMAN, classify(2048 - 300, MACHINE, TH));
  // Opposite pole between exit and enter does not keep the old piece.
  TEST_ASSERT_EQUAL_INT(EMPTY, classify(2048 - 200, MACHINE, TH));
}

// ADC conversion assumed by the provisional DRV5053 values (HallClassify.h):
// mV = 142 + counts * 3300/4096.
static void test_hall_adc_model() {
  TEST_ASSERT_EQUAL_INT(0, hallcal::countsAtMv(142.0f));
  TEST_ASSERT_EQUAL_INT(1090, hallcal::countsAtMv(1020.0f));  // DRV5053 VQ typ
  TEST_ASSERT_EQUAL_INT(273, hallcal::countsForMv(220.0f));   // 20 mT on OA
  TEST_ASSERT_EQUAL_INT(571, hallcal::countsForMv(460.0f));   // 20 mT on PA
}

// Field estimate: positive = S pole (output below VQ, negative sensitivity).
static void test_hall_field_estimate() {
  TEST_ASSERT_FLOAT_WITHIN(1e-4f, 6.0f, hallcal::fieldMt(954.0f, 1020.0f, Drv5053::OA));
  TEST_ASSERT_FLOAT_WITHIN(1e-4f, -1.0f, hallcal::fieldMt(1043.0f, 1020.0f, Drv5053::PA));
  TEST_ASSERT_FLOAT_WITHIN(1e-4f, 0.0f, hallcal::fieldMt(1000.0f, 1000.0f, Drv5053::OA));
}

static void test_hall_presets() {
  const HallThresholds oa = hallPreset(Drv5053::OA);
  TEST_ASSERT_EQUAL_INT(1090, oa.center);
  TEST_ASSERT_EQUAL_INT(273, oa.enter);  // 20 mT x 11 mV/mT = 220 mV
  TEST_ASSERT_EQUAL_INT(137, oa.exit);   // 10 mT x 11 mV/mT = 110 mV
  TEST_ASSERT_FALSE(oa.southHigh);
  const HallThresholds pa = hallPreset(Drv5053::PA);
  TEST_ASSERT_EQUAL_INT(1090, pa.center);
  TEST_ASSERT_EQUAL_INT(571, pa.enter);  // 20 mT x 23 mV/mT = 460 mV
  TEST_ASSERT_EQUAL_INT(285, pa.exit);   // 10 mT x 23 mV/mT = 230 mV
  TEST_ASSERT_FALSE(pa.southHigh);
}

// The struct's defaults are the OA preset (the default variant in Pins.h).
static void test_hall_defaults_are_oa() {
  const HallThresholds d;
  const HallThresholds oa = hallPreset(Drv5053::OA);
  TEST_ASSERT_EQUAL_INT(oa.center, d.center);
  TEST_ASSERT_EQUAL_INT(oa.enter, d.enter);
  TEST_ASSERT_EQUAL_INT(oa.exit, d.exit);
  TEST_ASSERT_EQUAL(oa.southHigh, d.southHigh);
}

// Raw reading for a field of mT (positive = S pole) on a DRV5053 at VQ typ.
static int rawAt(float mT, Drv5053 v) {
  return hallcal::countsAtMv(hallcal::VQ_MV + mT * hallcal::sensitivity(v));
}

// With the presets: S (machine) reads below center, N (human) above; 22 mT is
// past enter (20 mT), 15 mT sits in the hysteresis band, 7 mT is below exit (10 mT).
static void test_hall_presets_classify() {
  const Drv5053 variants[] = {Drv5053::OA, Drv5053::PA};
  for (Drv5053 v : variants) {
    const HallThresholds t = hallPreset(v);
    TEST_ASSERT_EQUAL_INT(EMPTY, classify(rawAt(0.0f, v), EMPTY, t));
    TEST_ASSERT_EQUAL_INT(MACHINE, classify(rawAt(22.0f, v), EMPTY, t));
    TEST_ASSERT_EQUAL_INT(HUMAN, classify(rawAt(-22.0f, v), EMPTY, t));
    TEST_ASSERT_EQUAL_INT(EMPTY, classify(rawAt(15.0f, v), EMPTY, t));
    TEST_ASSERT_EQUAL_INT(MACHINE, classify(rawAt(15.0f, v), MACHINE, t));
    TEST_ASSERT_EQUAL_INT(HUMAN, classify(rawAt(-15.0f, v), HUMAN, t));
    TEST_ASSERT_EQUAL_INT(EMPTY, classify(rawAt(7.0f, v), MACHINE, t));
    TEST_ASSERT_EQUAL_INT(EMPTY, classify(rawAt(-7.0f, v), HUMAN, t));
  }
}

static void test_led_index_serpentine() {
  // Two LEDs per square, rows serpentine.
  TEST_ASSERT_EQUAL_INT(0, ledIndex(0, 0, 7));
  TEST_ASSERT_EQUAL_INT(2, ledIndex(0, 1, 7));
  TEST_ASSERT_EQUAL_INT(12, ledIndex(0, 6, 7));
  TEST_ASSERT_EQUAL_INT(14, ledIndex(1, 6, 7));
  TEST_ASSERT_EQUAL_INT(26, ledIndex(1, 0, 7));
  TEST_ASSERT_EQUAL_INT(84, ledIndex(6, 0, 7));
  TEST_ASSERT_EQUAL_INT(96, ledIndex(6, 6, 7));
  bool seen[98] = {};
  for (int r = 0; r < 7; r++)
    for (int c = 0; c < 7; c++)
      for (int k = 0; k < LEDS_PER_SQUARE; k++) seen[ledIndex(r, c, 7) + k] = true;
  for (bool s : seen) TEST_ASSERT_TRUE(s);
}

static const char* START =
    "MMM\n"
    "...\n"
    "HHH";

static void test_watch_lift() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard(START, exp);
  BoardWatcher w(n);
  parseBoard(START, sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 0, ev));
  parseBoard("MMM\n...\nH.H", sen);
  int k = w.update(sen, exp, mc, 10, ev);
  TEST_ASSERT_EQUAL_INT(1, k);
  TEST_ASSERT_EQUAL_INT(WatchEvent::Lift, ev[0].kind);
  TEST_ASSERT_EQUAL_INT(2, ev[0].r);
  TEST_ASSERT_EQUAL_INT(1, ev[0].c);
  // Reported once even if Game has not updated expected yet.
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 20, ev));
  // Game removes the held piece from expected: still nothing.
  parseBoard("MMM\n...\nH.H", exp);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 30, ev));
}

static void test_watch_place_after_200ms() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard("MMM\n...\nH.H", exp);
  BoardWatcher w(n);
  parseBoard("MMM\n.H.\nH.H", sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1000, ev));
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1100, ev));
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1199, ev));
  int k = w.update(sen, exp, mc, 1200, ev);
  TEST_ASSERT_EQUAL_INT(1, k);
  TEST_ASSERT_EQUAL_INT(WatchEvent::Place, ev[0].kind);
  TEST_ASSERT_EQUAL_INT(1, ev[0].r);
  TEST_ASSERT_EQUAL_INT(1, ev[0].c);
  // Only once (e.g. Game rejected the place and expected stays empty).
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1500, ev));
}

static void test_watch_place_199ms_not_confirmed() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard("MMM\n...\nH.H", exp);
  BoardWatcher w(n);
  parseBoard("MMM\n.H.\nH.H", sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1000, ev));
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1199, ev));
  // Gone before 200ms: nothing, and the timer restarts on reappearance.
  parseBoard("MMM\n...\nH.H", sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1210, ev));
  parseBoard("MMM\n.H.\nH.H", sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1300, ev));
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1499, ev));
  TEST_ASSERT_EQUAL_INT(1, w.update(sen, exp, mc, 1500, ev));
}

static void test_watch_slide_only_last_cell() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  // Human slides the lifted piece from (2,1) along row 1: (1,0) -> (1,1) -> (1,2).
  int n = parseBoard("MMM\n...\nH.H", exp);
  BoardWatcher w(n);
  int total = 0;
  WatchEvent last{};
  parseBoard("MMM\nH..\nH.H", sen);
  for (uint32_t t = 0; t < 100; t += 10) {
    int k = w.update(sen, exp, mc, t, ev);
    total += k;
  }
  parseBoard("MMM\n.H.\nH.H", sen);
  for (uint32_t t = 100; t < 250; t += 10) {
    int k = w.update(sen, exp, mc, t, ev);
    total += k;
  }
  parseBoard("MMM\n..H\nH.H", sen);
  for (uint32_t t = 250; t <= 600; t += 10) {
    int k = w.update(sen, exp, mc, t, ev);
    if (k > 0) last = ev[k - 1];
    total += k;
  }
  TEST_ASSERT_EQUAL_INT(1, total);
  TEST_ASSERT_EQUAL_INT(WatchEvent::Place, last.kind);
  TEST_ASSERT_EQUAL_INT(1, last.r);
  TEST_ASSERT_EQUAL_INT(2, last.c);
}

static void test_watch_machine_touch() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard(START, exp);
  BoardWatcher w(n);
  // Human nudges the machine piece at (0,2) to (1,2).
  parseBoard("MM.\n..M\nHHH", sen);
  int k = w.update(sen, exp, mc, 0, ev);
  TEST_ASSERT_EQUAL_INT(2, k);
  TEST_ASSERT_EQUAL_INT(WatchEvent::MachineTouch, ev[0].kind);
  TEST_ASSERT_EQUAL_INT(0, ev[0].r);
  TEST_ASSERT_EQUAL_INT(2, ev[0].c);
  TEST_ASSERT_EQUAL_INT(WatchEvent::MachineTouch, ev[1].kind);
  TEST_ASSERT_EQUAL_INT(1, ev[1].r);
  TEST_ASSERT_EQUAL_INT(2, ev[1].c);
  // Once per cell while the mismatch lasts.
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 10, ev));
  // Put back, then touched again: reported again.
  parseBoard(START, sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 20, ev));
  parseBoard("M.M\n...\nHHH", sen);
  k = w.update(sen, exp, mc, 30, ev);
  TEST_ASSERT_EQUAL_INT(1, k);
  TEST_ASSERT_EQUAL_INT(0, ev[0].r);
  TEST_ASSERT_EQUAL_INT(1, ev[0].c);
}

static void test_watch_machine_cells_ignored() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard(START, exp);
  BoardWatcher w(n);
  // The machine itself moves (0,2) -> (1,2).
  mc[0 * n + 2] = true;
  mc[1 * n + 2] = true;
  parseBoard("MM.\n..M\nHHH", sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 0, ev));
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 300, ev));
}

static void test_diff_initial() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  int n = parseBoard(START, exp);
  BoardWatcher w(n);
  int out[MAX_N * MAX_N];
  parseBoard(START, sen);
  TEST_ASSERT_EQUAL_INT(0, w.diffInitial(sen, exp, out));
  parseBoard("M.M\nH..\nHH.", sen);
  int k = w.diffInitial(sen, exp, out);
  TEST_ASSERT_EQUAL_INT(3, k);
  TEST_ASSERT_EQUAL_INT(1, out[0]);
  TEST_ASSERT_EQUAL_INT(3, out[1]);
  TEST_ASSERT_EQUAL_INT(8, out[2]);
}

// The Place event carries the time the piece was first seen (placedAt for Game::onHumanPlace).
static void test_watch_place_carries_first_sighting() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard("MMM\n...\nH.H", exp);
  BoardWatcher w(n);
  parseBoard("MMM\n.H.\nH.H", sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1003, ev));
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1100, ev));
  TEST_ASSERT_EQUAL_INT(1, w.update(sen, exp, mc, 1250, ev));
  TEST_ASSERT_EQUAL_INT(WatchEvent::Place, ev[0].kind);
  TEST_ASSERT_EQUAL_UINT32(1003, ev[0].at);
  // Lift and MachineTouch carry the update time.
  parseBoard("MMM\n.H.\nH..", sen);
  TEST_ASSERT_EQUAL_INT(1, w.update(sen, exp, mc, 1300, ev));
  TEST_ASSERT_EQUAL_INT(WatchEvent::Lift, ev[0].kind);
  TEST_ASSERT_EQUAL_UINT32(1300, ev[0].at);
}

// After resync, differences that were already reported (and ignored by the game while it was
// not playing) are reported again: Lift at the next update, Place PLACE_MS after it.
static void test_watch_resync_reports_again() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard(START, exp);
  BoardWatcher w(n);
  // (2,0) lifted, a piece put on (1,1).
  parseBoard("MMM\n.H.\n.HH", sen);
  TEST_ASSERT_EQUAL_INT(1, w.update(sen, exp, mc, 0, ev));  // Lift
  TEST_ASSERT_EQUAL_INT(1, w.update(sen, exp, mc, 200, ev));  // Place
  TEST_ASSERT_EQUAL_INT(WatchEvent::Place, ev[0].kind);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 1000, ev));
  w.resync(sen, exp);
  int k = w.update(sen, exp, mc, 2000, ev);
  TEST_ASSERT_EQUAL_INT(1, k);
  TEST_ASSERT_EQUAL_INT(WatchEvent::Lift, ev[0].kind);
  TEST_ASSERT_EQUAL_INT(2, ev[0].r);
  TEST_ASSERT_EQUAL_INT(0, ev[0].c);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 2199, ev));
  k = w.update(sen, exp, mc, 2200, ev);
  TEST_ASSERT_EQUAL_INT(1, k);
  TEST_ASSERT_EQUAL_INT(WatchEvent::Place, ev[0].kind);
  TEST_ASSERT_EQUAL_INT(1, ev[0].r);
  TEST_ASSERT_EQUAL_INT(1, ev[0].c);
  TEST_ASSERT_EQUAL_UINT32(2000, ev[0].at);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 2500, ev));
}

// resync does not repeat MachineTouch for a machine square that still differs.
static void test_watch_resync_keeps_machine_touch() {
  int8_t exp[MAX_N * MAX_N], sen[MAX_N * MAX_N];
  bool mc[MAX_N * MAX_N] = {};
  WatchEvent ev[MAX_WATCH_EVENTS];
  int n = parseBoard(START, exp);
  BoardWatcher w(n);
  parseBoard("MM.\nMMM\nHHH", sen);
  w.resync(sen, exp);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 0, ev));
  parseBoard(START, sen);
  TEST_ASSERT_EQUAL_INT(0, w.update(sen, exp, mc, 10, ev));
  parseBoard("MM.\nMMM\nHHH", sen);
  TEST_ASSERT_EQUAL_INT(4, w.update(sen, exp, mc, 20, ev));
}

// 電磁石: ブースト (300ms) -> 保持デューティ (200)、同一モードの再指示では再ブーストしない。
static void test_magnet_boost_and_hold() {
  MagnetControl mc;
  mc.reset();
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::Off), static_cast<int>(mc.mode()));
  TEST_ASSERT_EQUAL_UINT32(0, mc.duty());
  TEST_ASSERT_TRUE(mc.set(MagnetMode::PullMachine, 1000));
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::PULL_DUTY, mc.duty());
  TEST_ASSERT_FALSE(mc.update(1299));
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::PULL_DUTY, mc.duty());
  TEST_ASSERT_TRUE(mc.update(1300));
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::HOLD_DUTY, mc.duty());
  // 同一モードの再指示では再ブーストしない
  TEST_ASSERT_FALSE(mc.set(MagnetMode::PullMachine, 1500));
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::HOLD_DUTY, mc.duty());
}

// 電磁石: 連続通電上限（60 秒）で自動 Off・timedOut() 通知、再指示で復帰。
static void test_magnet_max_on_cutoff() {
  MagnetControl mc;
  mc.reset();
  TEST_ASSERT_TRUE(mc.set(MagnetMode::PullHuman, 1000));
  TEST_ASSERT_TRUE(mc.update(1300));  // 保持へ
  TEST_ASSERT_FALSE(mc.update(1000 + MagnetControl::MAX_ON_MS - 1));
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::PullHuman), static_cast<int>(mc.mode()));
  TEST_ASSERT_FALSE(mc.timedOut());
  // 上限到達で強制 Off
  TEST_ASSERT_TRUE(mc.update(1000 + MagnetControl::MAX_ON_MS));
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::Off), static_cast<int>(mc.mode()));
  TEST_ASSERT_EQUAL_UINT32(0, mc.duty());
  TEST_ASSERT_TRUE(mc.timedOut());
  TEST_ASSERT_EQUAL_UINT32(0, mc.onMs(1000 + MagnetControl::MAX_ON_MS + 500));
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::MAX_ON_MS, mc.totalOnMs(1000 + MagnetControl::MAX_ON_MS + 500));
  // 以降 update() しても再通電しない
  TEST_ASSERT_FALSE(mc.update(1000 + MagnetControl::MAX_ON_MS + 5000));
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::Off), static_cast<int>(mc.mode()));
  // 新たな set(Pull) で再通電・timedOut 解除
  TEST_ASSERT_TRUE(mc.set(MagnetMode::PullHuman, 70000));
  TEST_ASSERT_FALSE(mc.timedOut());
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::PULL_DUTY, mc.duty());
}

// 電磁石: RepelWeak も上限で切れ、途中の Off で連続通電タイマーがリセットされる。
static void test_magnet_repel_and_off_resets_timer() {
  MagnetControl mc;
  mc.reset();
  mc.set(MagnetMode::PullMachine, 0);
  mc.update(50000);
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::PullMachine), static_cast<int>(mc.mode()));
  mc.set(MagnetMode::Off, 50000);
  // 再通電からさらに 50 秒（累計 100 秒でも連続 50 秒なので切れない）
  mc.set(MagnetMode::PullMachine, 51000);
  mc.update(100999);
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::PullMachine), static_cast<int>(mc.mode()));
  TEST_ASSERT_FALSE(mc.timedOut());
  mc.set(MagnetMode::Off, 101000);
  // RepelWeak も上限で自動 Off
  mc.set(MagnetMode::RepelWeak, 200000);
  TEST_ASSERT_FALSE(mc.update(200000 + MagnetControl::MAX_ON_MS - 1));
  TEST_ASSERT_TRUE(mc.update(200000 + MagnetControl::MAX_ON_MS));
  TEST_ASSERT_TRUE(mc.timedOut());
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::Off), static_cast<int>(mc.mode()));
}

// 電磁石: 測定用 drive() は上限や保持に干渉されず、set() に戻ると連続通電上限が再び効く。
static void test_magnet_drive_bypasses_cutoff() {
  MagnetControl mc;
  mc.reset();
  TEST_ASSERT_TRUE(mc.drive(MagnetMode::PullMachine, 255, 0));
  TEST_ASSERT_FALSE(mc.update(120000));
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::PullMachine), static_cast<int>(mc.mode()));
  TEST_ASSERT_EQUAL_UINT32(255, mc.duty());
  TEST_ASSERT_FALSE(mc.timedOut());
  // 既に 60 秒超の drive() 直後に Off を挟まず set() すると安全のため即座に切れる
  TEST_ASSERT_FALSE(mc.set(MagnetMode::PullMachine, 120000));
  TEST_ASSERT_TRUE(mc.update(120001));
  TEST_ASSERT_TRUE(mc.timedOut());
  TEST_ASSERT_EQUAL_INT(static_cast<int>(MagnetMode::Off), static_cast<int>(mc.mode()));
  // 上限未満の drive() (10 秒) から set() に戻すと 300ms 後に保持へ落ち、通算 60 秒で切れる
  mc.reset();
  TEST_ASSERT_TRUE(mc.drive(MagnetMode::PullMachine, 255, 0));
  TEST_ASSERT_FALSE(mc.set(MagnetMode::PullMachine, 10000));
  TEST_ASSERT_TRUE(mc.update(10300));
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::HOLD_DUTY, mc.duty());
  TEST_ASSERT_TRUE(mc.update(MagnetControl::MAX_ON_MS));
  TEST_ASSERT_TRUE(mc.timedOut());
}

// 電磁石: millis() の 32-bit 折り返しをまたいでもブースト・上限が正しく働く。
static void test_magnet_wraparound() {
  MagnetControl mc;
  mc.reset();
  const uint32_t t0 = 0xFFFFFF00u;
  mc.set(MagnetMode::PullMachine, t0);
  TEST_ASSERT_FALSE(mc.update(t0 + 299u));
  TEST_ASSERT_TRUE(mc.update(t0 + 300u));
  TEST_ASSERT_EQUAL_UINT32(MagnetControl::HOLD_DUTY, mc.duty());
  TEST_ASSERT_FALSE(mc.update(t0 + MagnetControl::MAX_ON_MS - 1u));
  TEST_ASSERT_TRUE(mc.update(t0 + MagnetControl::MAX_ON_MS));
  TEST_ASSERT_TRUE(mc.timedOut());
}

int main(int, char**) {
  UNITY_BEGIN();
  RUN_TEST(test_classify_thresholds);
  RUN_TEST(test_classify_south_low);
  RUN_TEST(test_classify_hysteresis);
  RUN_TEST(test_hall_adc_model);
  RUN_TEST(test_hall_field_estimate);
  RUN_TEST(test_hall_presets);
  RUN_TEST(test_hall_defaults_are_oa);
  RUN_TEST(test_hall_presets_classify);
  RUN_TEST(test_led_index_serpentine);
  RUN_TEST(test_watch_lift);
  RUN_TEST(test_watch_place_after_200ms);
  RUN_TEST(test_watch_place_199ms_not_confirmed);
  RUN_TEST(test_watch_slide_only_last_cell);
  RUN_TEST(test_watch_machine_touch);
  RUN_TEST(test_watch_machine_cells_ignored);
  RUN_TEST(test_diff_initial);
  RUN_TEST(test_watch_place_carries_first_sighting);
  RUN_TEST(test_watch_resync_reports_again);
  RUN_TEST(test_watch_resync_keeps_machine_touch);
  RUN_TEST(test_magnet_boost_and_hold);
  RUN_TEST(test_magnet_max_on_cutoff);
  RUN_TEST(test_magnet_repel_and_off_resets_timer);
  RUN_TEST(test_magnet_drive_bypasses_cutoff);
  RUN_TEST(test_magnet_wraparound);
  return UNITY_END();
}
