#include <gtest/gtest.h>

#include "lib/ButtonChord/ButtonChord.h"

TEST(TestButtonChord, test_single_button_does_nothing) {
  ButtonChord chord;
  EXPECT_FALSE(chord.update(true, false));
  EXPECT_FALSE(chord.update(false, true));
  EXPECT_FALSE(chord.isHeld());
}

TEST(TestButtonChord, test_fires_once_while_held) {
  ButtonChord chord;
  chord.update(false, true);
  EXPECT_TRUE(chord.update(true, true));
  EXPECT_FALSE(chord.update(true, true));
}

TEST(TestButtonChord, test_staggered_release) {
  ButtonChord chord;
  chord.update(true, true);
  chord.update(true, false);
  EXPECT_TRUE(chord.isHeld());
  chord.update(false, false);
  EXPECT_TRUE(chord.isHeld());
  chord.update(false, false);
  EXPECT_FALSE(chord.isHeld());
}

TEST(TestButtonChord, test_simultaneous_release) {
  ButtonChord chord;
  chord.update(true, true);
  chord.update(false, false);
  EXPECT_TRUE(chord.isHeld());
  chord.update(false, false);
  EXPECT_FALSE(chord.isHeld());
}
