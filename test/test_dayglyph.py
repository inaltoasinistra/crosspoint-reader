"""Verify the display encoder against the Dayglyph CLI's date protocol."""

import hashlib
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_date_cycle(tmp_path: Path) -> None:
    source = tmp_path / "dates.cpp"
    source.write_text("""
#include "Dayglyph.h"
#include <cstdio>
int main() {
  char token[Dayglyph::TOKEN_SIZE];
  Dayglyph::fingerprint(token);
  puts(token);
  int remaining = 154 * 154;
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
    assert fingerprint.decode() == "⏏†"
    # 2026-12-14 is day 20801 after 1970-01-01.
    from_epoch = cycle.decode()
    assert from_epoch[20801 * 2 : 20802 * 2] == "◑▶"
    # Concatenated reference CLI output, starting on 1970-01-01.
    assert hashlib.sha256(cycle).hexdigest() == "84a5e380c231af863c85b7c084eb6085261b9adebc4bf3d2edca977b253d18df"

    fonts = ROOT / "lib/EpdFont/builtinFonts"
    for name, symbols in (("ubuntu_8_regular", set(from_epoch)), ("ubuntu_10_regular", set(fingerprint.decode()))):
        header = (fonts / f"{name}.h").read_text()
        intervals = header.split(f"{name}Intervals[] = {{")[1].split("};")[0]
        coverage = set()
        for start, end in re.findall(r"\{ (0x\w+), (0x\w+),", intervals):
            coverage.update(range(int(start, 16), int(end, 16) + 1))
        assert all(ord(symbol) in coverage for symbol in symbols)
