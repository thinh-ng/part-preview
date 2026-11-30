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
}


def label(country: dict, key: str) -> str:
    return f"{key}{country['sign']} ×{country['coins'][key]['n']}"


def strings() -> list[str]:
    """Every text the holder cuts, for the glyph baker."""
    out = []
    for c in COUNTRIES.values():
        out += [label(c, k) for k in c["coins"]] + [c["sign"], c["name"], c["native"]]
    return out + [f"{tenths / 10:.1f}" for tenths in range(1, 20)]   # test cradle overlap marks
