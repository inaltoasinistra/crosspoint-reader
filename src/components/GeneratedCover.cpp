#include "GeneratedCover.h"

#include <GfxRenderer.h>

#include <algorithm>
#include <cstdint>
#include <numeric>

#include "themes/BaseTheme.h"

uint32_t GeneratedCover::seedForKey(std::string_view key) {
  uint32_t hash = 2166136261u;
  for (unsigned char byte : key) hash = (hash ^ byte) * 16777619u;
  return hash;
}

namespace {
// FNV-1a over the exact UTF-8 filename, including case and extension. Moving a book keeps its cover;
// identical filenames share one. Recompute it on each draw so no per-book seed or bitmap needs saving.
uint32_t filenameHash(std::string_view path) {
  path.remove_prefix(path.find_last_of('/') + 1);
  return GeneratedCover::seedForKey(path);
}

enum class Pattern : uint8_t {
  Stripes = 1,
  Rectangles = 2,
  Checks = 3,
  Sunburst = 4,
  Bauhaus = 5,
  Mondrian = 6,
  Diamonds = 7,
  Deco = 8,
  Bands = 9,
  Rings = 10
};

Pattern selectPattern(uint32_t seed) {
  // Balanced selection favors patterns with more variants. Square-root weighting keeps Art Deco
  // at about 22% of books even though it accounts for 1,296 of the 3,444 designs (38%).
  // Count each pattern's parameter combinations, including both paper colors and any optional frame.
  // Round 6.72 * sqrt(count) once: the scale keeps each weight in one byte and rounding error below
  // 0.02 percentage points per pattern. Each share below is weight / TOTAL, in Pattern order.
  static constexpr uint8_t WEIGHTS[] = {
      114,  // Stripes      288 designs   10.14% of 1,124 tickets
      70,   // Rectangles   108            6.23%
      57,   // Checks        72            5.07%
      171,  // Sunburst     648           15.21%
      114,  // Bauhaus      288           10.14%
      66,   // Mondrian      96            5.87%
      99,   // Diamonds     216            8.81%
      242,  // Art Deco   1,296           21.53%
      70,   // Bands        108            6.23%
      121,  // Rings        324           10.77%
  };
  static_assert(std::size(WEIGHTS) == static_cast<unsigned>(Pattern::Rings));
  constexpr auto TOTAL = std::accumulate(std::begin(WEIGHTS), std::end(WEIGHTS), 0u);
  unsigned ticket = seed % TOTAL;
  unsigned i = 0;
  while (ticket >= WEIGHTS[i]) ticket -= WEIGHTS[i++];
  return static_cast<Pattern>(i + 1);
}

struct Point {
  int x, y;
};

// The 156 x 246 drawing area leaves a 12-unit margin on a 180 x 270 cover. Fit it uniformly so a
// different Home slot changes only the rasterization. Coarse parameter steps keep variants distinct
// at thumbnail size: all 3,444 designs render differently at both 72 x 108 and 144 x 226.
class Cover {
 public:
  Cover(const GfxRenderer& renderer, Rect slot, uint32_t seed)
      : gfx(renderer),
        state(seed),
        scale(std::min(slot.width * 3, slot.height * 2)),
        cx(slot.x + slot.width / 2),
        cy(slot.y + slot.height / 2),
        ink(pick(0, 1)) {}

  void paint(Rect slot, Pattern pattern) {
    gfx.fillRect(slot.x, slot.y, slot.width, slot.height, !ink);
    border(slot.x, slot.y, slot.width, slot.height, stroke(2), true);
    drawFrame(pattern);
    const auto clip = gfx.getClipRect();
    const int left = std::max(clip[0], cx - size(78));
    const int top = std::max(clip[1], cy - size(123));
    const int right = std::min(clip[0] + clip[2], cx + size(78));
    const int bottom = std::min(clip[1] + clip[3], cy + size(123));
    if (left >= right || top >= bottom) return;
    gfx.setClipRect(left, top, right - left, bottom - top);
    switch (pattern) {
      case Pattern::Stripes:
        stripes();
        break;
      case Pattern::Rectangles:
        rectangles();
        break;
      case Pattern::Checks:
        checks();
        break;
      case Pattern::Sunburst:
        sunburst();
        break;
      case Pattern::Bauhaus:
        bauhaus();
        break;
      case Pattern::Mondrian:
        mondrian();
        break;
      case Pattern::Diamonds:
        diamonds();
        break;
      case Pattern::Deco:
        deco();
        break;
      case Pattern::Bands:
        bands();
        break;
      case Pattern::Rings:
        rings();
        break;
    }
    gfx.setClipRect(clip[0], clip[1], clip[2], clip[3]);
  }

 private:
  const GfxRenderer& gfx;
  uint32_t state;
  int scale;
  const int cx, cy;
  const bool ink;
  bool mirror = false;

  // Multiply-high maps Xorshift32 to inclusive ranges without division. The filename fixes the sequence:
  // changing weights can reassign patterns, and inserting a pick shifts every later choice in that sequence.
  int pick(int low, int high) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    return low + static_cast<int>((static_cast<uint64_t>(state) * (high - low + 1)) >> 32);
  }

  void drawFrame(Pattern pattern) {
    // Every cover has a black outer edge. Rectangles and Mondrian already outline the art.
    // Deco always has an inset; the other seven patterns choose plain or framed with equal probability.
    if (pattern == Pattern::Rectangles || pattern == Pattern::Mondrian) return;
    if (pattern != Pattern::Deco && !pick(0, 1)) return;
    rect(4, 4, 148, 238, 6);
    // Deco reserves space for the inset. Shrink the others before rasterizing to leave a gap and keep thin lines.
    if (pattern != Pattern::Deco) scale = scale * 5 / 6;
  }

  // 540 is a common multiple of 180 and 270. Round symmetrically around the center to keep mirrored edges aligned.
  int size(int value) const { return (value * scale + (value < 0 ? -270 : 270)) / 540; }
  int stroke(int value) const { return std::max(1, size(value)); }
  int x(int u) const { return cx + size(mirror ? 78 - u : u - 78); }
  int y(int v) const { return cy + size(v - 123); }

  // Four byte-oriented fills avoid drawRect's per-pixel loops for thick, nested borders.
  void border(int left, int top, int w, int h, int t, bool color) const {
    gfx.fillRect(left, top, w, t, color);
    gfx.fillRect(left, top + h - t, w, t, color);
    gfx.fillRect(left, top + t, t, h - 2 * t, color);
    gfx.fillRect(left + w - t, top + t, t, h - 2 * t, color);
  }

  void rect(int u, int v, int width, int height, int outline = 0) const {
    const int left = x(u);
    const int top = y(v);
    const int w = x(u + width) - left;
    const int h = y(v + height) - top;
    if (!outline) {
      gfx.fillRect(left, top, w, h, ink);
      return;
    }
    // Center the stroke on the path so adjacent Mondrian cells share a single line.
    const int t = stroke(outline);
    border(left - t / 2, top - t / 2, w + t, h + t, t, ink);
  }

  void circle(int u, int v, int radius, int outline = 0) const {
    const int t = stroke(outline ? outline : radius);
    const int r = outline ? size(radius) + t / 2 : t;
    for (int dx : {-1, 1}) {
      for (int dy : {-1, 1}) gfx.drawArc(r, x(u), y(v), dx, dy, t, ink);
    }
  }

  // All filled polygons here are convex. Intersect two edges per row without
  // allocating the general renderer's polygon intersection buffer.
  void triangle(int x1, int y1, int x2, int y2, int x3, int y3) const {
    Point vertices[] = {{x1, y1}, {x2, y2}, {x3, y3}};
    for (auto& p : vertices) p = {x(p.x), y(p.y)};
    auto& [a, b, c] = vertices;
    if (b.y < a.y) std::swap(a, b);
    if (c.y < b.y) std::swap(b, c);
    if (b.y < a.y) std::swap(a, b);
    const auto clip = gfx.getClipRect();
    const int end = std::min(c.y, clip[1] + clip[3]);
    auto edge = [](Point p, Point q, int row) { return p.x + (q.x - p.x) * (row - p.y) / (q.y - p.y); };
    for (int row = std::max(a.y, clip[1]); row < end; ++row) {
      int left = edge(a, c, row);
      int right = row < b.y ? edge(a, b, row) : edge(b, c, row);
      if (left > right) std::swap(left, right);
      gfx.fillRect(left, row, right - left + 1, 1, ink);
    }
  }

  void wedge(int tipX, int tipY, int center, int base, int halfWidth) const {
    triangle(tipX, tipY, center - halfWidth, base, center + halfWidth, base);
  }

  void diamond(int u, int v, int w, int h) const {
    for (int sign : {-1, 1}) wedge(u, v + sign * h, u, v, w);
  }

  void stripes() {
    mirror = pick(0, 1);
    // Rise over 156 units and secant in Q10 at 20, 35, 50 and 65 degrees. Project perpendicular
    // spacing onto the vertical axis so steeper stripes keep the same apparent width and spacing.
    static constexpr uint16_t RISE[] = {57, 109, 186, 335};
    static constexpr uint16_t SEC[] = {1090, 1250, 1593, 2423};
    const int angle = pick(0, 3);
    const int rise = RISE[angle];
    const int pitch = (pick(1, 3) * 15 * SEC[angle] + 512) >> 10;
    const int width = (pitch * (20 + pick(0, 2) * 25) + 50) / 100;
    for (int v = -rise; v < 246; v += pitch) {
      triangle(0, v, 156, v + rise, 156, v + rise + width);
      triangle(0, v, 156, v + rise + width, 0, v + width);
    }
  }

  void rectangles() {
    // Move each edge toward the same focal point, keeping the outer rectangle fixed as the count varies.
    const int count = pick(2, 4) * 2;
    const int u = 38 + pick(0, 2) * 40;
    const int v = 50 + pick(0, 2) * 73;
    const int width = pick(1, 2) * 4;
    for (int i = 0; i < count; ++i) {
      rect(4 + u * i / count, 4 + v * i / count, 148 * (count - i) / count, 238 * (count - i) / count, width);
    }
  }

  void checks() {
    // Subtract the gap from the painted area so adding a paper seam preserves the grid pitch.
    const int w = pick(1, 3) * 16;
    const int h = pick(1, 3) * 16;
    const int gap = pick(0, 1) * 4;
    int start = 0;
    for (int v = 0; v < 246; v += h) {
      for (int u = start; u < 156; u += 2 * w) rect(u, v, w - gap, h - gap);
      start = w - start;
    }
  }

  // Quarter-wave sine, radius 400. Interpolate between samples to keep the narrowest rays distinct.
  static int sine(int phase) {
    static constexpr int16_t QUARTER[] = {0,   20,  39,  59,  78,  97,  116, 135, 153, 171, 189,
                                          206, 222, 238, 254, 269, 283, 296, 309, 321, 333, 343,
                                          353, 362, 370, 377, 383, 388, 392, 396, 398, 400, 400};
    int angle = phase & 2047;
    if (angle > 1024) angle = 2048 - angle;
    const int i = angle / 32;
    int value = QUARTER[i];
    if (i < 32) value += (QUARTER[i + 1] - value) * (angle % 32) / 32;
    return phase & 2048 ? -value : value;
  }

  void sunburst() {
    const int u = 18 + pick(0, 2) * 60;
    const int v = 23 + pick(0, 2) * 100;
    const int count = 7 + pick(0, 2) * 8;
    // Measure aperture as a percentage of one ray's sector, so coverage is independent of ray count.
    const int aperture = 25 + pick(0, 2) * 20;
    auto endpoint = [&](int step) {
      const int phase = step * 4096 / (100 * count);
      return Point{u + sine(phase + 1024), v + sine(phase)};
    };
    for (int i = 0; i < count * 100; i += 100) {
      const auto a = endpoint(i);
      const auto b = endpoint(i + aperture);
      triangle(u, v, a.x, a.y, b.x, b.y);
    }
    circle(u, v, 6 + pick(0, 1) * 20);
  }

  // Bauhaus and Mondrian each use eight composition numbers as seeds. Spread them across 32 bits
  // so adjacent numbers give different layouts. The same composition survives changes to paper or split.
  void selectComposition() { state = pick(1, 8) * 0x9e3779b9u; }

  void bauhaus() {
    const int rows = pick(2, 4);
    const int split = 56 + pick(0, 2) * 22;
    selectComposition();
    const int h = 246 / rows - 4;
    for (int row = 0; row < rows; ++row) {
      const int v = row * 246 / rows;
      for (int u : {0, split + 2}) {
        const int w = u ? 154 - split : split - 2;
        switch (pick(0, 5)) {
          case 0:
            rect(u, v, w, h);
            break;
          case 1:
          case 2:
            circle(u + w / 2, v + h / 2, std::min(w, h) / 2 - 4, pick(0, 1) * 8);
            break;
          case 3:
            triangle(u, v, u + w, v, u, v + h);
            break;
          case 4:
            triangle(u + w, v, u + w, v + h, u, v + h);
            break;
          case 5:
            for (int k = 0; k < w - 4; k += 10) rect(u + k, v, 5, h);
            break;
        }
      }
    }
  }

  void mondrian() {
    const int width = 3 + pick(0, 1) * 5;
    const int split = 56 + pick(0, 2) * 22;
    selectComposition();
    rect(2, 2, 152, 242, width);
    for (int u : {0, split}) {
      const int w = u ? 156 - split : split;
      const int cuts[] = {0, pick(28, 89), pick(122, 214), 246};
      const int filled = pick(0, 2);
      for (int i = 0; i < 3; ++i) {
        const int h = cuts[i + 1] - cuts[i];
        rect(u, cuts[i], w, h, i == filled ? 0 : width);
        if (i != filled && pick(0, 1)) rect(u, cuts[i], pick(16, w - 16), h, width);
      }
    }
  }

  void diamonds() {
    // Only the horizontal gap varies. Keep rows touching at the tips when aligned, or offset by half a pitch.
    const int w = pick(1, 3) * 10;
    const int h = pick(1, 3) * 12;
    const int pitch = 2 * w + pick(0, 2) * 7;
    const int dy = 2 * h;
    const int stagger = pick(0, 1) * (pitch / 2);
    int offset = 0;
    for (int v = 0; v < 246 + h; v += dy) {
      for (int u = offset - pitch; u < 156 + w; u += pitch) diamond(u, v, w, h);
      offset = stagger - offset;
    }
  }

  void deco() {
    // Only Art Deco offers a halo. The smaller diamond fits inside it; both motifs use the same
    // clearance for the ornaments. Six choices at each end give 36 layouts without storing templates.
    const int center = 99 + pick(0, 2) * 24;
    const bool halo = pick(0, 1);
    if (halo) circle(78, center, 25, 5);
    const int r = halo ? 10 : 24;
    diamond(78, center, r, r + 5);
    // Each pair count divides 48 exactly, keeping the outermost wedges fixed as density changes.
    const int pitch = 48 / pick(2, 4);
    for (int edge = 18, near = center - 36; edge <= 228; edge += 210, near += 72) {
      const int layout = pick(0, 5);
      const int base = layout & 1 ? near : edge;
      const int tip = layout & 1 ? edge : near;
      // Reflect tips for crosses, converge for fans, or keep parallel for spires.
      const int focus = (layout >> 1) - 1;
      for (int i = -48; i <= 48; i += pitch) {
        wedge(78 + i * focus, tip, 78 + i, base, 4);
      }
    }
  }

  void bands() {
    const int thickness = 8 + pick(0, 2) * 16;
    const int gap = 8 + pick(0, 2) * 16;
    // Keep the gap fixed. A full band is followed by zero, one or two half-height bands.
    const int period = pick(1, 3);
    for (int v = 0, i = 0; v < 246; ++i) {
      const int h = i % period ? thickness / 2 : thickness;
      rect(0, v, 156, h);
      v += h + gap;
    }
  }

  void rings() {
    const int u = 18 + pick(0, 2) * 60;
    const int v = 23 + pick(0, 2) * 100;
    const int step = pick(1, 3) * 12;
    const int width = (step * (20 + pick(0, 2) * 25) + 50) / 100;
    const int dx = std::max(u, 156 - u);
    const int dy = std::max(v, 246 - v);
    // An off-center ring can reach just one corner. Stop once even its inner edge clears the farthest one.
    for (int r = step; r < 295 && (r - width) * (r - width) <= dx * dx + dy * dy; r += step) {
      circle(u, v, r, width);
    }
    circle(u, v, step / 2);
  }
};
}  // namespace

void GeneratedCover::draw(const GfxRenderer& renderer, Rect slot, std::string_view bookPath) {
  drawSeed(renderer, slot, filenameHash(bookPath));
}

void GeneratedCover::drawSeed(const GfxRenderer& renderer, Rect slot, uint32_t seed) {
  if (slot.width <= 0 || slot.height <= 0) return;
  Cover(renderer, slot, seed).paint(slot, selectPattern(seed));
}
