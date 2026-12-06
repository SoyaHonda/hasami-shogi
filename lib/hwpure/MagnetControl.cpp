#include "MagnetControl.h"

namespace {

bool isPull(MagnetMode m) { return m == MagnetMode::PullMachine || m == MagnetMode::PullHuman; }

// since から now までの経過時間（ms）。now が since より前（符号付き差 <= 0）なら 0。
uint32_t elapsed(uint32_t now, uint32_t since) {
  const int32_t d = static_cast<int32_t>(now - since);
  return d > 0 ? static_cast<uint32_t>(d) : 0;
}

}  // namespace

void MagnetControl::reset() {
  mode_ = MagnetMode::Off;
  duty_ = 0;
  fixed_ = false;
  boosting_ = false;
  timedOut_ = false;
  pullSince_ = 0;
  onSince_ = 0;
  totalOnMs_ = 0;
}

bool MagnetControl::apply(MagnetMode m, uint32_t duty, uint32_t now) {
  if (m == MagnetMode::Off) duty = 0;
  if (duty > MAX_DUTY) duty = MAX_DUTY;
  if (mode_ == MagnetMode::Off && m != MagnetMode::Off) onSince_ = now;
  if (mode_ != MagnetMode::Off && m == MagnetMode::Off) totalOnMs_ += elapsed(now, onSince_);
  const bool changed = (m != mode_) || (duty != duty_);
  mode_ = m;
  duty_ = duty;
  return changed;
}

bool MagnetControl::set(MagnetMode m, uint32_t now) {
  if (m == mode_ && !fixed_) {
    // すでに Off のときに明示的に Off が来たら timedOut_ だけ解除する
    if (m == MagnetMode::Off) timedOut_ = false;
    return false;
  }
  fixed_ = false;
  timedOut_ = false;
  boosting_ = false;
  uint32_t duty = 0;
  if (isPull(m)) {
    pullSince_ = now;
    boosting_ = true;
    duty = PULL_DUTY;
  } else if (m == MagnetMode::RepelWeak) {
    duty = REPEL_WEAK_DUTY;
  }
  return apply(m, duty, now);
}

bool MagnetControl::drive(MagnetMode m, uint32_t duty, uint32_t now) {
  fixed_ = m != MagnetMode::Off;
  timedOut_ = false;
  boosting_ = false;
  return apply(m, duty > MAX_DUTY ? MAX_DUTY : duty, now);
}

bool MagnetControl::update(uint32_t now) {
  if (fixed_ || mode_ == MagnetMode::Off) return false;
  // 連続通電上限に達したら安全のため強制的に Off にする
  if (maxOnMs_ > 0 && elapsed(now, onSince_) >= maxOnMs_) {
    boosting_ = false;
    timedOut_ = true;
    return apply(MagnetMode::Off, 0, now);
  }
  if (!isPull(mode_)) return false;
  // ブースト終了はラッチする（2^31 ms 経過後の再ブーストを防ぐ）
  if (boosting_ && elapsed(now, pullSince_) >= BOOST_MS) boosting_ = false;
  const uint32_t want = boosting_ ? PULL_DUTY : holdDuty_;
  return want != duty_ ? apply(mode_, want, now) : false;
}

void MagnetControl::setHoldDuty(uint32_t d) { holdDuty_ = d > MAX_DUTY ? MAX_DUTY : d; }

uint32_t MagnetControl::onMs(uint32_t now) const {
  return mode_ == MagnetMode::Off ? 0 : elapsed(now, onSince_);
}

uint32_t MagnetControl::totalOnMs(uint32_t now) const { return totalOnMs_ + onMs(now); }
