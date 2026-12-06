#pragma once
#include <cstdint>
#include "Types.h"

// 電磁石（ZYE1-P25/20 + TB67H450）のブースト・保持デューティ・連続通電上限を
// Arduino 非依存で管理する状態機械（PC 上のネイティブテスト対象）。
//
// 実測根拠（docs/board/test-log.md, 2026-11-28 / 2026-12-06）:
//  - デューティ 255 で 60 秒通電して +5.2℃（約 4W、熱容量約 46 J/℃）。
//  - 保持デューティ 200（fast decay で電流約 57%、発熱は約 1/3 の約 1.3W）なら
//    60 秒通電しても表面温度上昇は約 +1.7℃ に収まる。
//  - 通常の移動（最長 ~4 秒）や取り運び出し（最長 ~10 秒）では絶対に達せず、
//    食い違い一時停止で長時間放置されたときだけ安全に切るため、上限を 60 秒とする。
class MagnetControl {
 public:
  static constexpr uint8_t PWM_BITS = 8;
  static constexpr uint32_t MAX_DUTY = (1u << PWM_BITS) - 1;
  static constexpr uint32_t PULL_DUTY = 255;
  static constexpr uint32_t BOOST_MS = 300;
  static constexpr uint32_t HOLD_DUTY = 200;
  static constexpr uint32_t REPEL_WEAK_DUTY = 60;
  // 通常運転（set()）での連続通電上限（ms）。0 で上限無効。
  static constexpr uint32_t MAX_ON_MS = 60000;

  void reset();
  // モード切替。Pull モードへの切替でブーストを開始する。同じモードなら何もしない
  // （ただし上限到達で切れたあとの再指示や drive() からの復帰は反映する）。
  // 出力（モードまたはデューティ）が変わったとき true を返す。
  bool set(MagnetMode m, uint32_t now);
  // 測定専用（rig `heat`）: ブースト・保持・連続通電上限なしで固定デューティ駆動。
  // 出力が変わったとき true を返す。
  bool drive(MagnetMode m, uint32_t duty, uint32_t now);
  // ブースト終了後の保持デューティへの切り替えと、連続通電上限での強制 Off を行う。
  // 出力が変わったとき true を返す。
  bool update(uint32_t now);

  void setHoldDuty(uint32_t d);
  uint32_t holdDuty() const { return holdDuty_; }
  void setMaxOnMs(uint32_t ms) { maxOnMs_ = ms; }
  uint32_t maxOnMs() const { return maxOnMs_; }

  MagnetMode mode() const { return mode_; }
  uint32_t duty() const { return duty_; }
  // 連続通電上限に達して自動 Off された直後（次の set() / drive() / reset() まで true）。
  bool timedOut() const { return timedOut_; }
  // 中断なく通電している時間（Off なら 0）。
  uint32_t onMs(uint32_t now) const;
  // reset() 以降の累計通電時間（現在の通電区間を含む）。
  uint32_t totalOnMs(uint32_t now) const;

 private:
  bool apply(MagnetMode m, uint32_t duty, uint32_t now);

  MagnetMode mode_ = MagnetMode::Off;
  uint32_t duty_ = 0;
  uint32_t holdDuty_ = HOLD_DUTY;
  uint32_t maxOnMs_ = MAX_ON_MS;
  bool fixed_ = false;      // drive(): ブースト・保持・上限を無効化
  bool boosting_ = false;   // Pull 切替直後の BOOST_MS 期間中
  bool timedOut_ = false;   // 連続通電上限で自動遮断された
  uint32_t pullSince_ = 0;  // 現在の Pull 開始時刻
  uint32_t onSince_ = 0;    // 現在の連続通電開始時刻
  uint32_t totalOnMs_ = 0;  // 終了した通電区間の累計
};
