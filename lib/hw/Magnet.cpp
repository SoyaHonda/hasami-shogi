#include "Magnet.h"
#include <Arduino.h>
#include "Pins.h"

void Magnet::begin() {
  ledcSetup(CH_IN1, PWM_FREQ_HZ, PWM_BITS);
  ledcSetup(CH_IN2, PWM_FREQ_HZ, PWM_BITS);
  ledcAttachPin(pins::MAGNET_IN1, CH_IN1);
  ledcAttachPin(pins::MAGNET_IN2, CH_IN2);
  ctrl_.reset();
  writeOutput();
}

void Magnet::writeOutput() {
  uint32_t in1 = 0, in2 = 0;
  const uint32_t d = ctrl_.duty();
  switch (ctrl_.mode()) {
    case MagnetMode::Off: break;
    case MagnetMode::PullMachine: in1 = d; break;
    case MagnetMode::PullHuman: in2 = d; break;
    case MagnetMode::RepelWeak: in1 = d; break;
  }
  ledcWrite(CH_IN1, in1);
  ledcWrite(CH_IN2, in2);
}

void Magnet::set(MagnetMode m) {
  if (ctrl_.set(m, millis())) writeOutput();
}

void Magnet::drive(MagnetMode m, uint32_t duty) {
  if (ctrl_.drive(m, duty, millis())) writeOutput();
}

void Magnet::update(uint32_t now) {
  if (ctrl_.update(now)) writeOutput();
}
