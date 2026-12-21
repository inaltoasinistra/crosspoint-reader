#pragma once

#include <BoardConfig.h>

#include <atomic>

#include "CrossPointSettings.h"

// Main-loop owned state; the render task reads it for status icons.
extern std::atomic<bool> controlsLocked;

inline bool menuControlsLockEnabled() {
  return !BoardConfig::hasTouch() && SETTINGS.longPressMenuFunction == CrossPointSettings::LP_MENU_CONTROLS_LOCK;
}

inline bool powerControlsLockEnabled() {
  return CrossPointSettings::supportsPowerLock() && SETTINGS.shortPwrBtn == CrossPointSettings::PWR_CONTROLS_LOCK;
}

inline bool controlsLockEnabled() { return menuControlsLockEnabled() || powerControlsLockEnabled(); }
