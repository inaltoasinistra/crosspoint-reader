#pragma once

#include <BoardConfig.h>

#include <atomic>

#include "CrossPointSettings.h"

// Main-loop owned state; the render task reads it for status icons.
extern std::atomic<bool> controlsLocked;

inline bool controlsLockEnabled() {
  // Touch boards hide Menu long-press and have no physical Menu hold to unlock.
  return !BoardConfig::hasTouch() && SETTINGS.longPressMenuFunction == CrossPointSettings::LP_MENU_CONTROLS_LOCK;
}
