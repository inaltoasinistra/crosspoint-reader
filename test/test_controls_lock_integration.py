"""Source contracts supplement the executable controls-lock regression tests."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestControlsLockIntegration(unittest.TestCase):
    def test_percent_slider_owns_hold(self) -> None:
        slider = (ROOT / "src/activities/reader/EpubReaderPercentSelectionActivity.h").read_text()
        self.assertIn("ownsConfirmHold() const override { return !keypadActive; }", slider)

    def test_wifi_prompts_wait_for_release(self) -> None:
        wifi = (ROOT / "src/activities/network/WifiSelectionActivity.cpp").read_text()
        for state in ("SAVE_PROMPT", "FORGET_PROMPT"):
            prompt = wifi.split(f"if (state == WifiSelectionState::{state}) {{", 1)[1].split("\n  }", 1)[0]
            self.assertIn("promptConfirmed", prompt)
            self.assertNotIn("mappedInput.wasPressed(MappedInputManager::Button::Confirm)", prompt)

    def test_screenshot_respects_unlock(self) -> None:
        main = (ROOT / "src/main.cpp").read_text()
        self.assertNotIn("gpio.isPressed(HalGPIO::BTN_DOWN)", main.split("ChordPoll updateButtonChords()", 1)[1])

    def test_suspended_reader_notified(self) -> None:
        manager = (ROOT / "src/activities/ActivityManager.cpp").read_text()
        notify = manager.split("void ActivityManager::onControlsLocked() {", 1)[1].split("\n}", 1)[0]
        self.assertIn("for (const auto& activity : stackActivities) activity->onControlsLocked();", notify)

    def test_files_hold_ownership(self) -> None:
        browser = ROOT / "src/activities/home/FileBrowserActivity"
        self.assertIn("ownsConfirmHold() const override { return mode == Mode::Books; }",
                      browser.with_suffix(".h").read_text())
        handler = browser.with_suffix(".cpp").read_text().split("bool FileBrowserActivity::handleButtons()", 1)[1]
        self.assertIn("showEntryActions();", handler.split("if (mappedInput.wasReleased(", 1)[0])

    def test_no_undo(self) -> None:
        for path in ("src/main.cpp", "src/activities/reader/ReaderActivity.cpp",
                     "src/activities/reader/EpubReaderActivity.cpp"):
            self.assertNotIn("revertChordPageTurn", (ROOT / path).read_text())
            self.assertNotIn("restoreChordTurnStart", (ROOT / path).read_text())

    def test_assignment_only(self) -> None:
        settings = (ROOT / "src/CrossPointSettings.h").read_text()
        self.assertIn("LP_MENU_CONTROLS_LOCK = 7", settings)
        self.assertNotIn("lockOnWake", settings)
        self.assertIn("StrId::STR_CONTROLS_LOCK", (ROOT / "src/SettingsList.h").read_text())

    def test_short_click_only(self) -> None:
        settings = (ROOT / "src/SettingsList.h").read_text()
        common, rest = settings.split("shortPowerButtonOptions() {", 1)
        single, double = rest.split("doublePowerButtonOptions() {", 1)
        self.assertIn("CrossPointSettings::supportsPowerLock()", single)
        self.assertIn("StrId::STR_CONTROLS_LOCK, CrossPointSettings::PWR_CONTROLS_LOCK", single)
        self.assertNotIn("PWR_CONTROLS_LOCK", common)
        self.assertIn("commonPowerButtonOptions()", double)
        self.assertNotIn("shortPowerButtonOptions()", double)

    def test_indicators(self) -> None:
        base = (ROOT / "src/components/themes/BaseTheme.cpp").read_text()
        self.assertIn("drawLeftStatusIcon(LockStatusIcon)", base)
        self.assertIn("drawStatusIcon(renderer, LockStatusIcon, iconX, iconY)", base)
        rounded = (ROOT / "src/components/themes/roundedraff/RoundedRaffTheme.cpp").read_text()
        header = rounded.split("void RoundedRaffTheme::drawHeader(", 1)[1].split("\n}", 1)[0]
        self.assertIn("BaseTheme::drawHeader(", header)
        self.assertNotIn("return;", header)

    def test_input_before_remote(self) -> None:
        source = (ROOT / "src/main.cpp").read_text().split("void loop() {", 1)[1]
        self.assertLess(source.index("const bool lockToggled = updateControlsLock();"), source.index("bleturner::tick"))
        self.assertLess(source.index("mappedInputManager.setInputBlocked(false);"),
                        source.index("mappedInputManager.update();"))


if __name__ == "__main__":
    unittest.main()
