#include <OpdsEntry.h>
#include <gtest/gtest.h>

#include <cmath>
#include <set>

// Exercise the private selection rule without exposing pattern IDs to UI callers.
#include "src/components/GeneratedCover.cpp"
#include "src/components/OpdsCover.h"

TEST(GeneratedCover, OpdsPreviewMatchesSavedFilename) {
  OpdsEntry book;
  book.author = "J. Doe";
  book.title = "My:Book";
  book.href = "https://example.org/My%20File.EPUB?token=x";
  book.id = "urn:book:42";
  const auto check = [&](OpdsFilenameFormat format, const char* path) {
    GfxRenderer preview, saved;
    const Rect slot{0, 0, 72, 108};
    GeneratedCover::drawSeed(preview, slot, opdsCoverSeed(book, format));
    GeneratedCover::draw(saved, slot, path);
    EXPECT_EQ(preview.commands, saved.commands);
  };
  check(OpdsFilenameFormat::AuthorTitle, "/Books/J. Doe - My_Book.epub");
  check(OpdsFilenameFormat::TitleAuthor, "/Books/My_Book - J. Doe.epub");
  check(OpdsFilenameFormat::TitleOnly, "/Books/My_Book.epub");
  check(OpdsFilenameFormat::ServerFilename, "/Books/My File.epub");
  book.lcpLicense = true;
  check(OpdsFilenameFormat::ServerFilename, "/Books/J. Doe - My_Book.epub");
}

TEST(GeneratedCover, OpdsUsesFullIdentifierThenAcquisitionUrl) {
  OpdsEntry book;
  book.href = "https://example.org/42/download";
  book.id = "https://example.org/42/edition";
  const auto seed = [&] { return opdsCoverSeed(book, OpdsFilenameFormat::ServerFilename); };
  EXPECT_EQ(seed(), GeneratedCover::seedForKey(book.id));
  const auto first = seed();
  book.id = "https://example.org/43/edition";
  EXPECT_NE(first, seed());
  book.id.clear();
  EXPECT_EQ(seed(), GeneratedCover::seedForKey(book.href));
  const auto second = seed();
  book.href = "https://example.org/43/download";
  EXPECT_NE(second, seed());
}

TEST(GeneratedCover, StableFilenameMapping) {
  const int volumes[] = {49, 3, 62, 5, 14, 38, 23, 9, 15, 35};
  EXPECT_EQ(filenameHash("Été 49.epub"), 170915518u);
  EXPECT_NE(filenameHash("Été 49.epub"), filenameHash("Été 49.txt"));
  for (int id = 1; id <= 10; ++id) {
    const auto name = "Été " + std::to_string(volumes[id - 1]) + ".epub";
    EXPECT_EQ(static_cast<int>(selectPattern(filenameHash(name))), id);
    GfxRenderer first, moved;
    GeneratedCover::draw(first, Rect{15, 20, 180, 270}, name);
    GeneratedCover::draw(moved, Rect{15, 20, 180, 270}, "/other/shelf/" + name);
    EXPECT_EQ(first.commands, moved.commands);
    EXPECT_GT(first.commands.size(), 7u);
  }
}

TEST(GeneratedCover, BalancesFamiliesBySquareRootOfCombinations) {
  const int combinations[] = {288, 108, 72, 648, 288, 96, 216, 1296, 108, 324};
  double total = 0;
  for (int count : combinations) total += std::sqrt(count);
  int frequencies[10]{};
  for (int i = 0; i < 100000; ++i) {
    const auto hash = filenameHash("Book " + std::to_string(i) + ".epub");
    const int id = static_cast<int>(selectPattern(hash));
    ASSERT_GE(id, 1);
    ASSERT_LE(id, 10);
    ++frequencies[id - 1];
  }
  for (int i = 0; i < 10; ++i) {
    EXPECT_NEAR(frequencies[i] / 100000.0, std::sqrt(combinations[i]) / total, 0.005) << i;
  }
}

TEST(GeneratedCover, FrameAndMotifPolicies) {
  std::set<Pattern> framed, plain;
  std::set<std::vector<std::vector<int>>> deco;
  int halos = 0;
  for (int i = 0; i < 1024; ++i) {
    const auto name = std::to_string(i) + ".txt";
    const auto pattern = selectPattern(filenameHash(name));
    GfxRenderer renderer;
    GeneratedCover::draw(renderer, Rect{0, 0, 72, 108}, name);
    const auto& commands = renderer.commands;
    // The inset is painted before the artwork clip, in the opposite color to the paper.
    const bool frame = commands.at(5) == std::vector<int>{0, 5, 5, 62, 2, !commands.at(0).back()};
    (frame ? framed : plain).insert(pattern);
    const bool shrink = frame && pattern != Pattern::Deco;
    EXPECT_EQ(commands.at(frame ? 9 : 5), (shrink ? std::vector<int>{10, 13, 52, 82} : std::vector<int>{5, 5, 62, 98}));
    if (pattern == Pattern::Deco) {
      deco.insert(commands);
      if (commands.at(10).front() == 2) ++halos;
    }
  }
  EXPECT_EQ(framed.size(), 8u);
  EXPECT_FALSE(framed.contains(Pattern::Rectangles));
  EXPECT_FALSE(framed.contains(Pattern::Mondrian));
  EXPECT_EQ(plain.size(), 9u);
  EXPECT_FALSE(plain.contains(Pattern::Deco));
  EXPECT_GT(deco.size(), 150u);
  EXPECT_GT(halos, 60);
  EXPECT_LT(halos, 160);
}

TEST(GeneratedCover, IntersectsAndRestoresParentClip) {
  GfxRenderer renderer;
  const GfxRenderer::Clip original{50, 0, 200, 150};
  renderer.clip = original;
  GeneratedCover::draw(renderer, Rect{10, 10, 180, 270}, "Été 15.epub");
  EXPECT_EQ(renderer.clip, original);
  ASSERT_GT(renderer.commands.size(), 7u);
  EXPECT_EQ(renderer.commands[5], (std::vector<int>{50, 22, 128, 128}));
  renderer.commands.clear();
  GeneratedCover::draw(renderer, Rect{10, 10, 0, 100}, "empty.txt");
  EXPECT_TRUE(renderer.commands.empty());
}

TEST(GeneratedCover, PreservesBandRhythmAcrossSizes) {
  GfxRenderer full, half;
  GeneratedCover::draw(full, Rect{0, 0, 180, 270}, "Été 15.epub");
  GeneratedCover::draw(half, Rect{0, 0, 90, 135}, "Été 15.epub");
  ASSERT_GT(full.commands.size(), 8u);
  ASSERT_EQ(full.commands.size(), half.commands.size());
  EXPECT_EQ(full.commands[6], (std::vector<int>{0, 12, 12, 156, 24, 1}));
  EXPECT_EQ(full.commands[7], (std::vector<int>{0, 12, 60, 156, 12, 1}));
  EXPECT_EQ(full.commands[8], (std::vector<int>{0, 12, 96, 156, 12, 1}));
  EXPECT_EQ(half.commands[7], (std::vector<int>{0, 6, 29, 78, 6, 1}));
}
