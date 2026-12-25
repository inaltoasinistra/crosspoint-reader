#pragma once

#include <cstddef>
#include <cstring>

namespace Dayglyph {
constexpr size_t TOKEN_SIZE = 7;  // Two UTF-8 symbols and a terminator.

// Protocol ∠†: the Dayglyph reference encoder's SHA-256-ranked alphabet (c30c5f5).
// Fixed-width UTF-8 slots allow indexing in flash without a pointer table.
inline size_t encode(int year, int zeroBasedYearDay, char* out) {
  static constexpr char alphabet[][4] = {
      "↖", ".", "g", "_", "≤", "λ", "æ", "†", "⊘", "⊥", "₯", "↑", "·", "Σ", "‡", "↙", "r", "ω", "≡", "⊢", "b", "¤",
      "¿", "j", "e", "§", "œ", "f", "k", "↗", "Γ", "π", "☂", "☆", "…", "£", "₲", "→", "≠", "¬", "⊙", "♠", "♪", "s",
      "■", "⊕", "±", "□", "w", "μ", "η", "♥", "♯", "↘", ":", "•", "∵", "Ω", "÷", "q", "★", "∂", "p", "◐", "⊖", "♭",
      "√", "♫", "d", "+", "♮", "θ", "▽", "▼", "⌘", "‼", "/", "∩", "∠", "⌗", "⏏", "∋", "φ", "≢", "∞", "»", "ξ", "Ψ",
      "◒", "↓", "h", "∈", "Φ", "⊣", "t", "△", "v", "m", "◀", "♣", "∉", "◇", "%", "c", "▲", "¥", "β", ",", "γ", "y",
      "∫", "z", "α", "l", "∴", "○", "◑", "≈", "₮", "‽", "€", "⌐", "●", "∀", "u", "þ", "⊤", "∮", "ζ", "∃", "ψ", "ε",
      "¶", "⁜", "¡", "x", "←", "₵", "≥", "◓", "o", "Ξ", "⊗", "δ", "Λ", "@", "Π", "▶", "a", "⌥", "n", "◆", "⌂", "«",
  };
  constexpr int base = sizeof(alphabet) / sizeof(alphabet[0]);
  const int years = year - 1;
  const int days = 365 * years + years / 4 - years / 100 + years / 400 + zeroBasedYearDay;
  const int right = days % base;
  const int left = (right + base - days / base % base) % base;
  const size_t first = strlen(alphabet[left]);
  const size_t second = strlen(alphabet[right]);
  memcpy(out, alphabet[left], first);
  memcpy(out + first, alphabet[right], second + 1);
  return first + second;
}

inline void fingerprint(char* out) {
  // `dayglyph hash` is the encoded date January 1, 1010.
  encode(1010, 0, out);
}
}  // namespace Dayglyph
