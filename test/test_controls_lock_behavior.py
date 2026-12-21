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
support = between((ROOT / "src/CrossPointSettings.h").read_text(), "static bool supportsPowerLock()", "\n  }")
eligibility = between(MANAGER, "bool ActivityManager::acceptsControlsLock()", "void ActivityManager::onControlsLocked()")
enabled = between((ROOT / "src/ControlsLock.h").read_text(), "inline bool menuControlsLockEnabled()", "\nEOF")
long_press = between(INPUT, "bool MappedInputManager::wasLongPressed(", "bool MappedInputManager::isPressed(")
reader_lock = between(READER, "void EpubReaderActivity::onControlsLocked()", "void EpubReaderActivity::jumpToPercent(")
boot_state = between(MAIN, "  controlsLocked =", "  RECENT_BOOKS.loadFromFile();")
poll = between(MAIN, "  mappedInputManager.setInputBlocked(false);", "  // Bluetooth page turner")
gate = between(MAIN, "  const ChordPoll chords =", "  // Under the render lock")
reset_holds = between(INPUT, "  updateConfirmHold();", "bool MappedInputManager::isNavDirectionSwapped(")
keyboard = (ROOT / "src/activities/util/KeyboardEntryActivity.cpp").read_text()
keyboard_hold = between(keyboard, "  if (confirmHeld && !confirmLongHandled",
                        "  if (mappedInput.wasReleased(MappedInputManager::Button::Confirm))")

stub = r"""
#include <cassert>
#include <cstdint>
#include <string>
#include "lib/ButtonChord/ButtonChord.h"
#define LOG_DBG(...) ((void)0)
uint32_t nowMs = 0;
uint32_t millis() { return nowMs; }
namespace BoardConfig {
  bool touch = false;
  bool hasTouch() { return touch; }
  enum class InputStyle { Digital, DigitalConfirmPowerHold };
  struct Profile {
    InputStyle inputStyle = InputStyle::Digital;
    struct { int power = 3; } input;
  } ACTIVE;
}
struct CrossPointSettings {
  enum { IGNORE, PWR_CONTROLS_LOCK };
""" + support + r"""
  }
  enum { LP_MENU_DISABLED, LP_MENU_CONTROLS_LOCK };
  enum { VIBRATION_OFF, VIBRATION_TOUCH_PAGE };
};
struct Settings {
  int shortPwrBtn = CrossPointSettings::IGNORE;
  int longPressMenuFunction = CrossPointSettings::LP_MENU_CONTROLS_LOCK;
  uint8_t frontButtonConfirm = 8;
  int vibration = 0, hapticIntensity = 0;
  uint8_t tiltPageTurn = 1, orientation = 0;
} SETTINGS;
struct HalGPIO {
  static constexpr uint8_t BTN_POWER = 1, BTN_DOWN = 2, BTN_UP = 4;
  uint8_t buttons = 0;
  bool confirm = false, released = false;
  unsigned long heldMs = 0;
  bool isPressed(uint8_t b) const { return (b == 8 && confirm) || (buttons & b) != 0; }
  bool wasReleased(uint8_t) const { return released; }
  bool isCapacitivePagePressed(uint8_t) const { return false; }
} gpio;
struct HalHaptics { static void longPress(bool, int) {} };
struct MappedInputManager {
  enum class Button { Confirm, Down, ScreenDown };
  bool blocked = false;
  bool powerClick = false;
  bool wasPowerSingleClick() const { return !blocked && powerClick; }
  bool takePowerSingleClick() {
    if (!wasPowerSingleClick()) return false;
    powerClick = false;
    return true;
  }
  mutable uint16_t longPressFiredButtons = 0, suppressedReleaseButtons = 0;
  mutable uint8_t heldConfirmButton = UINT8_MAX;
  mutable uint32_t confirmPressedAt = 0;
  bool isPressed(Button b) const { return mapButton(b, &HalGPIO::isPressed); }
  unsigned long getHeldTime() const { return gpio.heldMs; }
  bool mapButton(Button b, bool (HalGPIO::*fn)(uint8_t) const) const {
    if (b == Button::Down) return !blocked && (gpio.*fn)(HalGPIO::BTN_DOWN);
    return !blocked && b == Button::Confirm && (gpio.*fn)(SETTINGS.frontButtonConfirm);
  }
  void setInputBlocked(bool value) { blocked = value; }
  bool maskedNavigation = false;
  void suppressHeldNavigation() { maskedNavigation = true; }
  bool wasLongPressed(Button, unsigned long) const;
  void suppressNextRelease(Button) const;
  bool consumeSuppressedRelease() const;
  void updateConfirmHold() const;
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
    + "\nvoid MappedInputManager::update() {\n" + reset_holds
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
  // The SDK starts its shared timer on Down. Only time holding Menu counts toward the threshold.
  gpio.buttons = HalGPIO::BTN_DOWN;
  assert(!frame() && controlsLocked);
  nowMs = gpio.heldMs = 1200;
  gpio.confirm = true;
  assert(!frame() && controlsLocked);
  nowMs = gpio.heldMs = 1350;
  assert(!frame() && controlsLocked);
  gpio.confirm = false;
  gpio.released = true;
  assert(!frame() && controlsLocked);
  assert(!mappedInputManager.consumeSuppressedRelease());
  gpio.released = false;
  // A second hold starts from zero even with Down still pressed.
  gpio.confirm = true;
  assert(!frame() && controlsLocked);
  nowMs += 999;
  gpio.heldMs += 999;
  assert(!frame() && controlsLocked);
  gpio.buttons = 0;
  ++nowMs;
  ++gpio.heldMs;
  assert(frame() && !controlsLocked);
  assert(mappedInputManager.maskedNavigation);
  assert(!frame() && !controlsLocked);
  gpio.confirm = false;
  gpio.released = true;
  frame();
  assert(mappedInputManager.consumeSuppressedRelease());
  gpio.released = false;
  boot();
  // An ordinary Menu hold must also work across millis() wrap.
  nowMs = UINT32_MAX - 500;
  gpio.confirm = true;
  gpio.heldMs = 0;
  assert(!frame() && controlsLocked);
  nowMs += 999;
  gpio.heldMs = 999;
  assert(!frame() && controlsLocked);
  ++nowMs;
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
  gpio.heldMs = 0;
  assert(!frame() && !controlsLocked);
  nowMs += 700;
  gpio.heldMs = 700;
  assert(!frame() && !controlsLocked);
  screen.localHold = true;
  nowMs += 900;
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
  gpio.buttons = HalGPIO::BTN_DOWN;
  gpio.heldMs = 1200;
  assert(!frame() && !controlsLocked);
  gpio.confirm = true;
  assert(!frame() && !controlsLocked);
  nowMs += 1000;
  gpio.heldMs += 1000;
  assert(frame() && controlsLocked);
  gpio.buttons = 0;
  assert(activityManager.notifications == 1);
  // A transfer can poll input while the lock masks local actions. Holding Menu must not unlock again.
  mappedInputManager.update();
  nowMs += 1200;
  assert(!frame() && controlsLocked);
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
  assert(!frame() && controlsLocked);
  nowMs += 900;
  gpio.buttons = 16;
  SETTINGS.frontButtonConfirm = 16;
  assert(!frame() && controlsLocked);
  nowMs += 100;
  assert(!frame() && controlsLocked);
  nowMs += 900;
  assert(frame() && !controlsLocked);
  SETTINGS.frontButtonConfirm = 8;
  gpio.buttons = 0;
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
  // Web Settings can replace the binding while local buttons are locked.
  const int redraws = activityManager.redraws;
  SETTINGS.longPressMenuFunction = CrossPointSettings::LP_MENU_DISABLED;
  assert(frame() && !controlsLocked && !mappedInputManager.blocked);
  assert(activityManager.redraws == redraws + 1);
  assert(!frame() && activityManager.redraws == redraws + 1);
  // The earlier lock release happened while masked. A new click belongs to the new binding.
  mappedInputManager.suppressNextRelease(MappedInputManager::Button::Confirm);
  gpio.confirm = true;
  frame();
  gpio.confirm = false;
  gpio.released = true;
  frame();
  assert(!mappedInputManager.consumeSuppressedRelease());
  gpio.released = false;
  SETTINGS.longPressMenuFunction = CrossPointSettings::LP_MENU_CONTROLS_LOCK;
  boot(true);
  assert(!controlsLocked);
  SETTINGS.longPressMenuFunction = CrossPointSettings::LP_MENU_DISABLED;
  boot();
  gpio.confirm = true;
  assert(!frame() && !controlsLocked);
  keyboardHold();
  assert(keyboardActions == 2);
  gpio.confirm = false;
  frame();
  SETTINGS.shortPwrBtn = CrossPointSettings::PWR_CONTROLS_LOCK;
  boot();
  assert(controlsLocked);
  gpio.confirm = true;
  frame();
  nowMs += 1100;
  gpio.heldMs = 1100;
  assert(!frame() && controlsLocked);
  gpio.confirm = false;
  screen.localHold = true;
  mappedInputManager.powerClick = true;
  assert(frame() && !controlsLocked && !mappedInputManager.wasPowerSingleClick());
  mappedInputManager.powerClick = true;
  assert(frame() && controlsLocked);
  assert(!frame() && controlsLocked);
  SETTINGS.longPressMenuFunction = CrossPointSettings::LP_MENU_CONTROLS_LOCK;
  gpio.confirm = true;
  frame();
  nowMs += 1000;
  assert(frame() && !controlsLocked);
  gpio.confirm = false;
  mappedInputManager.powerClick = true;
  assert(frame() && controlsLocked);
  SETTINGS.longPressMenuFunction = CrossPointSettings::LP_MENU_DISABLED;
  assert(!frame() && controlsLocked);
  SETTINGS.shortPwrBtn = CrossPointSettings::IGNORE;
  assert(frame() && !controlsLocked);
  SETTINGS.shortPwrBtn = CrossPointSettings::PWR_CONTROLS_LOCK;
  BoardConfig::ACTIVE.inputStyle = BoardConfig::InputStyle::DigitalConfirmPowerHold;
  boot();
  assert(!controlsLocked);
  BoardConfig::ACTIVE.inputStyle = BoardConfig::InputStyle::Digital;
  BoardConfig::ACTIVE.input.power = -1;
  boot();
  assert(!controlsLocked);
  BoardConfig::ACTIVE.input.power = 3;
  boot(true);
  assert(!controlsLocked);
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
