#pragma once

#include <array>
#include <vector>

class GfxRenderer {
 public:
  using Clip = std::array<int, 4>;
  mutable Clip clip{0, 0, 480, 800};
  mutable std::vector<std::vector<int>> commands;
  Clip getClipRect() const { return clip; }
  void setClipRect(int x, int y, int w, int h) const {
    clip = {x, y, w, h};
    commands.push_back({x, y, w, h});
  }
  void fillRect(int x, int y, int w, int h, bool ink) const { commands.push_back({0, x, y, w, h, ink}); }
  void drawLine(int x, int y, int u, int v, bool ink) const { drawLine(x, y, u, v, 1, ink); }
  void drawLine(int x, int y, int u, int v, int width, bool ink) const {
    commands.push_back({1, x, y, u, v, width, ink});
  }
  void drawArc(int r, int x, int y, int dx, int dy, int width, bool ink) const {
    commands.push_back({2, r, x, y, dx, dy, width, ink});
  }
};
