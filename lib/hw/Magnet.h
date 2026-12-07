#pragma once
#include <stdint.h>
#include "MagnetControl.h"
#include "Types.h"

// 電磁石（共立 ZYE1-P25/20、12 V / 0.33 A）を TB67H450 H ブリッジの
// 2 系統 PWM（LEDC）で駆動するハードウェア層。
// ブースト・保持デューティ・連続通電上限のロジックは MagnetControl に集約する。
class Magnet {
 public:
  static constexpr uint32_t PWM_FREQ_HZ = 20000;
  static constexpr uint8_t PWM_BITS = MagnetControl::PWM_BITS;
  static constexpr uint32_t MAX_DUTY = MagnetControl::MAX_DUTY;
  // 実測値（docs/board/test-log.md, 2026-12-06）:
  // ブースト 255 (300 ms) -> 保持 200（下限 180 より 1 段上）、連続通電上限 60 秒。
  static constexpr uint32_t PULL_DUTY = MagnetControl::PULL_DUTY;
  static constexpr uint32_t BOOST_MS = MagnetControl::BOOST_MS;
  static constexpr uint32_t HOLD_DUTY = MagnetControl::HOLD_DUTY;
  static constexpr uint32_t REPEL_WEAK_DUTY = MagnetControl::REPEL_WEAK_DUTY;
  static constexpr uint32_t MAX_ON_MS = MagnetControl::MAX_ON_MS;
  // ESP32 LEDC チャンネル（0-15）
  static constexpr uint8_t CH_IN1 = 0;
  static constexpr uint8_t CH_IN2 = 1;

  void begin();
  // モード切替。Pull モードでブーストを開始する。同じモードなら何もしない。
  void set(MagnetMode m);
  // 測定専用（rig `heat`）: ブースト・保持・連続通電上限なしで固定デューティ駆動。
  void drive(MagnetMode m, uint32_t duty);
  // ブースト後の保持切替と、連続通電上限（MAX_ON_MS）到達時の安全遮断を行う。
  void update(uint32_t now);
  MagnetMode mode() const { return ctrl_.mode(); }
  uint32_t duty() const { return ctrl_.duty(); }
  void setHoldDuty(uint32_t d) { ctrl_.setHoldDuty(d); }
  uint32_t holdDuty() const { return ctrl_.holdDuty(); }
  void setMaxOnMs(uint32_t ms) { ctrl_.setMaxOnMs(ms); }
  uint32_t maxOnMs() const { return ctrl_.maxOnMs(); }
  // 連続通電上限で自動 Off された状態か（次の set() / drive() まで true）。
  bool timedOut() const { return ctrl_.timedOut(); }
  // 現在の連続通電時間（Off なら 0）。
  uint32_t onMs(uint32_t now) const { return ctrl_.onMs(now); }
  // begin() 以降の累計通電時間（現在の通電を含む）。
  uint32_t totalOnMs(uint32_t now) const { return ctrl_.totalOnMs(now); }

 private:
  void writeOutput();

  MagnetControl ctrl_;
};
