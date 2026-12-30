#pragma once

#include <cstdint>
#include <string_view>

class GfxRenderer;
struct Rect;

namespace GeneratedCover {
// Catalog IDs and URLs need the entire key, including any directory separators.
uint32_t seedForKey(std::string_view key);
void drawSeed(const GfxRenderer& renderer, Rect slot, uint32_t seed);
void draw(const GfxRenderer& renderer, Rect slot, std::string_view bookPath);
}  // namespace GeneratedCover
