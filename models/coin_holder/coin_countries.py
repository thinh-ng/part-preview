"""Coins per country for the coin holder. Add a country here, then run bake_coin_glyphs.py.

Each coin: diameter d (mm), per-coin thickness t (mm) from a caliper stack, count n per cradle, colour.
`top` and `bottom` list the coins along each long side, left to right; the largest goes first on top."""

BRASS = (0.82, 0.68, 0.36)
SILVER = (0.80, 0.80, 0.82)

COUNTRIES = {
    "Thailand": dict(
        unit="baht", sign="฿", name="THAILAND", native="ประเทศไทย",
        animal="Elephant", landmark="Temple roof",
        coins={
            # diameter: online specs (Wikipedia / Numista); thickness: owner's caliper stack; count: owner
            "10": dict(d=26.00, t=8.0 / 3, n=4, colour=BRASS),    # owner: 3 coins = 8 mm
            "5": dict(d=24.00, t=5.0 / 2, n=4, colour=SILVER),    # owner: 2 coins = 5 mm
            "2": dict(d=21.75, t=4.0 / 2, n=5, colour=BRASS),     # owner: 2 coins = 4 mm
            "1": dict(d=20.00, t=5.5 / 3, n=5, colour=SILVER),    # owner: 3 coins = 5.5 mm
        },
        top=["10", "5"], bottom=["2", "1"],
    ),
    "Taiwan": dict(
        unit="NT$", sign="元", name="TAIWAN", native="臺灣",
        animal="Formosan black bear", landmark="Taipei 101",
        font="C:/Windows/Fonts/msjhbd.ttc",   # Microsoft JhengHei Bold: Latin and traditional Chinese
        coins={
            # diameter: Central Bank of the ROC (cbc.gov.tw), NT$50 Numista 19429; thickness: Numista / Colnect /
            # ucoin, the CBC lists none (not measured); count: design choice, every stack 9.0-9.6 mm
            "50": dict(d=28.00, t=2.40, n=4, colour=BRASS),    # Numista, Colnect
            "10": dict(d=26.00, t=1.87, n=5, colour=SILVER),   # Numista 10247; another variant 1.63, the thicker kept
            "5": dict(d=22.00, t=1.50, n=6, colour=SILVER),    # ucoin
            "1": dict(d=20.00, t=1.57, n=6, colour=BRASS),     # Colnect
        },
        top=["50", "10"], bottom=["5", "1"],
    ),
    "USA": dict(
        unit="cent", sign="¢", name="USA", native="USA",
        animal="Bald eagle",
        # the eagle pictogram of Segoe UI Emoji (Windows): drawn by a designer, detailed enough to read at 13 mm
        animal_glyph=("\U0001F985", "C:/Windows/Fonts/seguiemj.ttf"),
        coins={
            # diameter and thickness: US Mint coin specifications (usmint.gov), not measured; count: design choice,
            # every stack 8.8-9.8 mm; the half dollar and dollar coin are rare in circulation and left out
            "25": dict(d=24.26, t=1.75, n=5, colour=SILVER),
            "5": dict(d=21.21, t=1.95, n=5, colour=SILVER),
            "1": dict(d=19.05, t=1.52, n=6, colour=BRASS),
            "10": dict(d=17.91, t=1.35, n=7, colour=SILVER),
        },
        top=["25", "5"], bottom=["1", "10"],
    ),
}


# a small sign whose bar crosses its letter is drawn as the letter with the bar above and below it only: at
# label size the crossed counters close into specks. model.py: _label_mark
SIGN_LETTER = {"฿": "B", "¢": "c"}


def label(country: dict, key: str) -> str:
    return f"{key}{country['sign']}"


def strings() -> list[tuple[str, str | None]]:
    """Every text the holder cuts, with the country's font (None: the baker's default), for the glyph baker."""
    out = []
    for c in COUNTRIES.values():
        out += [(s, c.get("font")) for s in [label(c, k) for k in c["coins"]] + [c["sign"], c["name"], c["native"]]]
        if c["sign"] in SIGN_LETTER:   # the number, and the label with the plain letter
            out += [(s, c.get("font")) for k in c["coins"]
                    for s in (k, label(c, k).replace(c["sign"], SIGN_LETTER[c["sign"]]))]
        if "animal_glyph" in c:
            out.append(c["animal_glyph"])
    return out
