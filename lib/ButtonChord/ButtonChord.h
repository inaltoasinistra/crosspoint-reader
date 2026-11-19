#pragma once

#include <cstdint>

// A two-button chord such as Power + side Down. Hardware-free so the host test suite can drive it with
// synthetic button states. The two buttons must sit on separately readable inputs: the front buttons
// share one ADC ladder that decodes a single button at a time.
class ButtonChord {
 public:
  // Feed the raw state of both buttons on every poll. Returns true on the poll where the chord fires.
  bool update(const bool firstDown, const bool secondDown) {
    const bool anyDown = firstDown || secondDown;
    // Stay held through the poll that releases the last button, so its release edge is swallowed too.
    if (held && !anyDown && !wasAnyDown) held = false;
    const bool bothDown = firstDown && secondDown;
    const bool fired = bothDown && !wasBothDown;
    if (fired) held = true;
    wasBothDown = bothDown;
    wasAnyDown = anyDown;
    return fired;
  }

  // The chord fired and its buttons are not fully released yet; their input must not reach activities.
  bool isHeld() const { return held; }

  void reset() { held = wasBothDown = wasAnyDown = false; }

 private:
  bool held = false;
  bool wasBothDown = false;
  bool wasAnyDown = false;
};
