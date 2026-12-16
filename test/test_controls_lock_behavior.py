"""Compile production lock and long-press paths with simulated input frames."""

from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MAIN = (ROOT / "src/main.cpp").read_text()
INPUT = (ROOT / "src/MappedInputManager.cpp").read_text()
MANAGER = (ROOT / "src/activities/ActivityManager.cpp").read_text()
READER = (ROOT / "src/activities/reader/EpubReaderActivity.cpp").read_text()


def between(source: str, start: str, end: str) -> str:
    return start + source.split(start, 1)[1].split(end, 1)[0]


paths = between(MAIN, "struct ChordPoll", "}  // namespace")
eligibility = between(MANAGER, "bool ActivityManager::acceptsControlsLock()", "void ActivityManager::onControlsLocked()")
enabled = between((ROOT / "src/ControlsLock.h").read_text(), "inline bool controlsLockEnabled()", "\nEOF")
long_press = between(INPUT, "bool MappedInputManager::wasLongPressed(", "bool MappedInputManager::isPressed(")
reader_lock = between(READER, "void EpubReaderActivity::onControlsLocked()", "void EpubReaderActivity::jumpToPercent(")
boot_state = between(MAIN, "  controlsLocked =", "  RECENT_BOOKS.loadFromFile();")
poll = between(MAIN, "  mappedInputManager.setInputBlocked(false);", "  // Bluetooth page turner")
gate = between(MAIN, "  const ChordPoll chords =", "  // Under the render lock")
reset_holds = between(INPUT, "  for (uint8_t value =", "\n}\n")
keyboard = (ROOT / "src/activities/util/KeyboardEntryActivity.cpp").read_text()
keyboard_hold = between(keyboard, "  if (confirmHeld && !confirmLongHandled",
                        "  if (mappedInput.wasReleased(MappedInputManager::Button::Confirm))")

stub = r"""
#include <cassert>
#include <cstdint>
#include <string>
#include "lib/ButtonChord/ButtonChord.h"
#define LOG_DBG(...) ((void)0)
struct CrossPointSettings {
  enum { LP_MENU_DISABLED, LP_MENU_CONTROLS_LOCK };
  enum { VIBRATION_OFF, VIBRATION_TOUCH_PAGE };
};
struct Settings {
  int longPressMenuFunction = CrossPointSettings::LP_MENU_CONTROLS_LOCK;
  int vibration = 0, hapticIntensity = 0;
  uint8_t tiltPageTurn = 1, orientation = 0;
} SETTINGS;
struct BoardConfig {
  static inline bool touch = false;
  static bool hasTouch() { return touch; }
};
struct HalGPIO {
  static constexpr uint8_t BTN_POWER = 1, BTN_DOWN = 2, BTN_UP = 4;
  uint8_t buttons = 0;
  bool confirm = false, released = false;
  unsigned long heldMs = 0;
  bool isPressed(uint8_t b) const { return (buttons & b) != 0; }
  bool wasReleased(uint8_t) const { return released; }
  bool isCapacitivePagePressed(uint8_t) const { return false; }
} gpio;
struct HalHaptics { static void longPress(bool, int) {} };
struct MappedInputManager {
  enum class Button { Confirm, ScreenDown };
  bool blocked = false;
  mutable uint16_t longPressFiredButtons = 0, suppressedReleaseButtons = 0;
  bool isPressed(Button b) const { return !blocked && b == Button::Confirm && gpio.confirm; }
  unsigned long getHeldTime() const { return gpio.heldMs; }
  bool mapButton(Button b, bool (HalGPIO::*fn)(uint8_t) const) const {
    return !blocked && b == Button::Confirm && (gpio.*fn)(0);
  }
  void setInputBlocked(bool value) { blocked = value; }
  bool wasLongPressed(Button, unsigned long) const;
  void suppressNextRelease(Button) const;
  bool consumeSuppressedRelease() const;
  void update();
} mappedInputManager;
struct Activity {
  std::string name = "Home";
  bool exclusive = false, localHold = false;
  bool ownsConfirmHold() const { return localHold; }
  bool requiresExclusiveStorageLoop() const { return exclusive; }
};
struct ActivityManager {
  Activity* currentActivity = nullptr;
  int notifications = 0, redraws = 0;
  bool acceptsControlsLock() const;
  bool ownsConfirmHold() const;
  bool isReaderActivity() const { return currentActivity && currentActivity->name == "EpubReader"; }
  void onControlsLocked() { ++notifications; }
  void requestUpdate() { ++redraws; }
} activityManager;
namespace CrossPointTiltPageTurn { constexpr uint8_t TILT_OFF = 0; }
struct TiltSensor {
  int clears = 0;
  uint8_t mode = 0;
  void clearPendingEvents() { ++clears; }
  void update(uint8_t value, uint8_t, bool) { mode = value; }
} halTiltSensor;
struct RenderLock { ~RenderLock() {} };
int renderer = 0, screenshots = 0;
struct ScreenshotUtil { static void takeScreenshot(int) { ++screenshots; } };
bool controlsLocked = false;
struct EpubReaderActivity {
  bool pendingTurnFromRemote = false, pendingManualTurnTouch = false;
  int pendingManualTurn = 1;
  void onControlsLocked();
};
int keyboardActions = 0;
bool clearAllOrAltOnSelected() { ++keyboardActions; return true; }
void requestUpdate() {}
"""

program = (
    stub + enabled + eligibility + long_press + paths + reader_lock
    + "\nvoid MappedInputManager::update() {\n" + reset_holds + "\n}\n"
    + "\nvoid boot(bool isSilentReboot = false) {\n" + boot_state + "\n}\n"
    + "\nbool frame() {\n" + poll + gate + "\nreturn lockToggled;\n}\n"
    + """
void keyboardHold(bool selectedDel = false) {
  auto& mappedInput = mappedInputManager;
  bool confirmHeld = true, confirmLongHandled = false;
  constexpr unsigned long DEL_LONG_PRESS_MS = 1500, LONG_PRESS_MS = 500;
""" + keyboard_hold + "\n}\n"
    + r"""
int main() {
  Activity screen;
  activityManager.currentActivity = &screen;
  boot();
  assert(controlsLocked);
  frame();
  assert(mappedInputManager.blocked && halTiltSensor.mode == 0);
  for (const char* name : {"Settings", "EpubReader", "Home"}) {
    screen.name = name;
    frame();
    assert(mappedInputManager.blocked);
  }
  // A short Menu press cannot unlock; threshold fires once, even across blocked frames.
  gpio.confirm = true;
  gpio.heldMs = 999;
  assert(!frame() && controlsLocked);
  gpio.heldMs = 1000;
  assert(frame() && !controlsLocked);
  assert(!frame() && !controlsLocked);
  gpio.heldMs = 5000;
  assert(!frame() && !controlsLocked);
  gpio.confirm = false;
  gpio.released = true;
  frame();
  assert(mappedInputManager.consumeSuppressedRelease());
  assert(!mappedInputManager.consumeSuppressedRelease());
  gpio.released = false;
  gpio.confirm = true;
  gpio.heldMs = 700;
  assert(!frame() && !controlsLocked);
  screen.localHold = true;
  gpio.heldMs = 1600;
  assert(!frame() && !controlsLocked);
  assert(mappedInputManager.wasLongPressed(MappedInputManager::Button::Confirm, 700));
  assert(!frame() && !controlsLocked);
  gpio.confirm = false;
  gpio.released = true;
  frame();
  assert(mappedInputManager.consumeSuppressedRelease());
  gpio.released = false;
  gpio.confirm = true;
  frame();
  keyboardHold(true);
  assert(keyboardActions == 1);
  gpio.confirm = false;
  frame();
  screen.localHold = false;
  gpio.confirm = true;
  gpio.heldMs = 1000;
  assert(frame() && controlsLocked);
  assert(activityManager.notifications == 1);
  screen.localHold = true;
  assert(!frame() && controlsLocked);
  gpio.confirm = false;
  frame();
  // Old lock chords never toggle; screenshots stay blocked while locked.
  gpio.buttons = HalGPIO::BTN_POWER | HalGPIO::BTN_UP;
  frame();
  assert(controlsLocked);
  gpio.buttons = HalGPIO::BTN_POWER | HalGPIO::BTN_DOWN;
  frame();
  assert(controlsLocked && screenshots == 0);
  gpio.buttons = 0;
  gpio.confirm = true;
  assert(frame() && !controlsLocked);
  gpio.confirm = false;
  frame();
  gpio.buttons = HalGPIO::BTN_POWER | HalGPIO::BTN_DOWN;
  frame();
  frame();
  assert(screenshots == 1);
  gpio.buttons = 0;
  frame();
  frame();
  // Sleeping after unlocking still starts locked on the next wake.
  boot();
  assert(controlsLocked);
  boot(true);
  assert(!controlsLocked);
  SETTINGS.longPressMenuFunction = CrossPointSettings::LP_MENU_DISABLED;
  boot();
  gpio.confirm = true;
  assert(!frame() && !controlsLocked);
  keyboardHold();
  assert(keyboardActions == 2);
  SETTINGS.longPressMenuFunction = CrossPointSettings::LP_MENU_CONTROLS_LOCK;
  BoardConfig::touch = true;
  boot();
  assert(!frame() && !controlsLocked);
  BoardConfig::touch = false;
  for (const char* name : {"Boot", "Sleep", "UsbDrive"}) {
    screen.name = name;
    screen.exclusive = screen.name == "UsbDrive";
    assert(!activityManager.acceptsControlsLock());
  }
  EpubReaderActivity reader;
  reader.onControlsLocked();
  assert(reader.pendingManualTurn == 0);
  reader.pendingManualTurn = 1;
  reader.pendingTurnFromRemote = true;
  reader.onControlsLocked();
  assert(reader.pendingManualTurn == 1);
}
"""
)

with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / "controls_lock.cpp"
    executable = Path(directory) / "controls_lock"
    source.write_text(program)
    subprocess.run(
        ["c++", "-std=c++20", "-Wall", "-Wextra", "-I", str(ROOT), str(source), "-o", str(executable)],
        check=True,
    )
    subprocess.run([str(executable)], check=True)
