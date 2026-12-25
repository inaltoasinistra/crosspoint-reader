"""Verify the display encoder against the Dayglyph CLI's date protocol."""

import hashlib
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def small_bitmap(symbol: str) -> list[str]:
    header = (ROOT / "lib/EpdFont/builtinFonts/ubuntu_8_regular.h").read_text()
    bitmap = header.split("ubuntu_8_regularBitmaps[", 1)[1].split("};", 1)[0]
    data = bytes(int(value, 16) for value in re.findall(r"0x([0-9A-Fa-f]{2})", bitmap))
    line = next(line for line in header.splitlines() if line.endswith(f"// U+{ord(symbol):04X}"))
    width, height, _, _, _, length, offset = map(int, line.split("{")[1].split("}")[0].split(","))
    bits = "".join(f"{byte:08b}" for byte in data[offset:offset + length])
    return [bits[row * width:(row + 1) * width] for row in range(height)]


def test_sun_rays() -> None:
    """The one-bit sun must retain separated rays above, below and beside the disk."""
    rows = small_bitmap("☀")
    for lines in (rows, list(map("".join, zip(*rows)))):
        middle = lines[len(lines) // 2]
        assert re.fullmatch("0*1+0+1{4,}0+1+0*", middle)
        assert any(len(re.findall("1+", line)) == 3 for line in lines[:3])


def test_top_bar() -> None:
    """Keep the mathematical top wider than its stem is tall."""
    rows = small_bitmap("⊤")
    assert max(row.count("1") for row in rows) > len(rows)
    assert rows[-1].count("1") >= 2


def test_date_cycle(tmp_path: Path) -> None:
    source = tmp_path / "dates.cpp"
    source.write_text("""
#include "Dayglyph.h"
#include <cstdio>
int main() {
  char token[Dayglyph::TOKEN_SIZE];
  Dayglyph::fingerprint(token);
  puts(token);
  int remaining = 165 * 165;
  for (int year = 1970; remaining; ++year) {
    const bool leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
    for (int day = 0; day < 365 + leap && remaining; ++day, --remaining) {
      Dayglyph::encode(year, day, token);
      fputs(token, stdout);
    }
  }
}
""")
    binary = tmp_path / "dates"
    subprocess.run(["c++", "-std=c++17", "-I", ROOT / "src/util", source, "-o", binary], check=True)
    fingerprint, cycle = subprocess.check_output([binary]).split(b"\n", 1)
    assert fingerprint.decode() == "n⌗"
    # 2026-12-14 is day 20801 after 1970-01-01.
    from_epoch = cycle.decode()
    assert from_epoch[20801 * 2 : 20802 * 2] == "+v"
    # Concatenated Dayglyph f22c9e9 output, starting on 1970-01-01.
    assert hashlib.sha256(cycle).hexdigest() == "dbf2df6725ca168ec4f21ae7ff9fbe941e16e4028c7b31c6d8ff20c9815dd044"

    fonts = ROOT / "lib/EpdFont/builtinFonts"
    for name, symbols in (("ubuntu_8_regular", set(from_epoch)), ("ubuntu_10_regular", set(fingerprint.decode()))):
        header = (fonts / f"{name}.h").read_text()
        intervals = header.split(f"{name}Intervals[] = {{")[1].split("};")[0]
        coverage = set()
        for start, end in re.findall(r"\{ (0x\w+), (0x\w+),", intervals):
            coverage.update(range(int(start, 16), int(end, 16) + 1))
        assert all(ord(symbol) in coverage for symbol in symbols)
