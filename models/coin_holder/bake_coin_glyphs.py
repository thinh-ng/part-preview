"""Write coin_glyphs.json: outlines of every string the coin holder cuts, so the server needs no fonts.

Run on Windows after adding a country or changing a coin count:
    python bake_coin_glyphs.py"""

import json
import pathlib

from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath

from coin_countries import strings

FONT = "C:/Windows/Fonts/LeelaUIb.ttf"   # Leelawadee UI Bold: Latin, Thai, ฿ and ×
SIZE = 10.0

out = {}
for entry in strings():
    key, s, font = entry if len(entry) == 3 else (entry[0], *entry)
    if font and not pathlib.Path(font).is_absolute():
        font = str(pathlib.Path(__file__).parent / font)
    path = TextPath((0, 0), s, size=SIZE, prop=FontProperties(fname=font or FONT))
    out[key] = [[[round(x, 4), round(y, 4)] for x, y in ring]
              for ring in path.to_polygons(closed_only=True) if len(ring) > 2]
target = pathlib.Path(__file__).with_name("coin_glyphs.json")
target.write_text(json.dumps({"size": SIZE, "glyphs": out}, ensure_ascii=False), encoding="utf-8")
print(f"wrote {target}")
