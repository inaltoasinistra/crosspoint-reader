#pragma once

#include <string_view>

class GfxRenderer;
struct Rect;

namespace GeneratedCover {
void draw(const GfxRenderer& renderer, Rect slot, std::string_view bookPath);
}
