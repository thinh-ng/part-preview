# Coin holder

The coin holder is one plate with a cradle per coin. Each cradle holds a stack of one coin and opens
on one side; a coin slides in and out through that opening past two bumps that spring apart. A
drop-down picks the country ([`STYLE`](model.py)), and each country's coins come
from [coin_countries.py](coin_countries.py). The Thailand holder was printed and
used first; Taiwan was built from it. The values below were settled by the owner's prints, and a
change to them needs a new test print.

## How a coin is held

Seen from above, each cradle is a U. Behind each side of the U a slit runs the full height of the
holder, which leaves a thin flexing wall between the coin and the slit. At the open end each wall
carries a bump, a rounded ridge as tall as the coin stack, that reaches in over the coin's edge. To
pass, the coin pushes both bumps outward and the walls flex; they spring back once it is through.

The rims are the plates over the top and bottom faces of the stack. They stop coins falling out up
or down, and they are also part of the spring: they join the flexing wall along its whole length, so
the wall cannot bend without bending them edge-on. A wider rim stiffens the snap much more than a
thicker one, because the rim bends across its width.

Two values set how hard a coin is to pull out:

- the bump overlap, how far each bump reaches over the coin's edge
- the rim width, how far the rim covers the coin face

## Values settled by print

```
Value                      Now                    What the prints showed
─────────────────────────  ─────────────────────  ─────────────────────────────────────────────────
Bump overlap               0.8 mm                 1.0 hard to pull out; 0.7 on the Thai holder a bit
                                                  loose; 0.7 on the NT$1 test right. 0.8 not yet
                                                  printed on a full holder.
Rim thickness, top/bottom  0.8 / 0.8 mm           0.5 too fragile; 0.8 on the NT$1 test right.
Rim width                  per coin, see below    copied from the printed Thai holder
Top rim edge round         0.5 mm on the top      0.4 (half of a 0.8 rim) felt sharp; 0.5 matches
                                                  the Thai holder's 1.0 mm rim
Raised floor               none                   the owner wanted top and bottom rims even
Flexing wall               0.84 mm (2 lines)      unchanged since the first Thai print
```

## Rim width comes from the Thai print

Each rim width is copied from the printed Thai cradle of the nearest coin size:

```
Coin diameter   Thai cradle (printed)   Rim     Used for
──────────────  ──────────────────────  ──────  ─────────────────────
26 mm           10 baht                 2.6 mm  NT$10, and NT$50 (28 mm, no Thai counterpart)
24 mm           5 baht                  2.1 mm
21.75 mm        2 baht                  1.8 mm  NT$5 (22 mm)
20 mm           1 baht                  1.4 mm  NT$1
```

The model can also size rims by formula ([`_match_rims`](model.py)): it widens or
narrows each rim until a beam estimate of the push equals the push of the first approved 10 baht test
([`TESTED_PUSH`](model.py)). Prints showed that estimate is wrong when rim
thickness or the raised floor changes. With 0.8 mm rims and no raised floor, the formula gave the NT$1
cradle a 2.1 mm rim, and a coin was very hard to pull out. The Thai 1 baht cradle, the same 20 mm
coin, has 1.4 mm and pulls out with one finger. Copying 1.4 mm made the NT$1 test right. The formula
is used only for a country whose STYLE entry gives no rim widths, and its result needs a test print.

## Slot height

A lone coin in a tall slot tilts until it touches the floor and the top rim. Tilted, it is narrower
across the mouth, so the bumps catch less of it. The printed USA holder (10.0 mm slot) dropped a lone
1¢, caught by about 0.11 mm, and the printed Thai holder dropped a lone 2฿.

Each coin has a tallest slot in which a lone coin still meets each bump by `SINGLE_CATCH` (0.4 mm).
A slot taller than that gets a small bump on each side wall part way up (`SEP_T` 0.6 mm thick,
`SEP_TAB` 3 mm long, 0.6 mm over the coin), where a rolling coin's edge rises. Coins stack under and
over the bumps, so every count is kept and the holder grows up to about 0.9 mm. The bumps are flat
with a rounded edge and stick out about 1 mm from the wall, short enough to print without support.

The test cradle is cut from the full-height holder with its separator. A 2-coin test slot hid this.

## Test cradle

Plate 1 of each print file holds one cradle cut from the full-height holder, with its full coin count
and separator ([`test_pieces`](model.py)): the 10 baht for Thailand, the NT$1 for Taiwan, the 1¢ for the
USA, the 1 jiao for China. Test it with one coin as well as a full stack: a 2-coin test slot once hid a
lone coin tilting out of the tall holder slot.

The test prints without support. On the Taiwan test the top rim's underside slopes 80° from vertical
so it prints over air; the holder keeps a flat underside and prints on support. The slope thickens the
rim towards the wall, which makes the test slightly stiffer than the holder. The Thai test keeps the
2.9 mm rim of the first approved 10 baht test.

## Printing

The holder prints in PETG on the first nozzle, with PLA support from the second under the flat rim
undersides. PLA and PETG do not bond, so the support peels off by hand. A holder printed in PLA with
PLA support fuses to it: one broke when the support was pulled off. A PLA holder needs PETG support.
PLA and PETG are about equally stiff (2680 and 2780 MPa), so the snap feels the same in either.

Bambu Studio does not reload a project when the file changes on disk. After a re-export, close the
open project without saving and open the file again, or the old version is sliced.

## Top text

The text on the top face is engraved 0.7 mm deep under an ironed top skin. A groove narrower than about
two line widths (0.84 mm) prints uneven: the top layers and the ironing partly close it. The first Thai
labels had few such grooves and printed clean. On the printed Taiwan holder, 75 % of the grooves in 臺灣
and the 元 labels were under 0.8 mm, and some strokes came out covered.

Label strokes are widened per side before they are cut: 0.15 mm on the Thai labels, 0.2 mm on
Taiwan's, whose 元 has thinner strokes. Drawn motifs are drawn with their grooves and the plastic between
them near two line widths at their printed size: Taipei 101 at 14 mm tall has five sections, since eight
left 0.4 mm of plastic between them.

## Middle between facing cradles

The plate's width is set by the strip between the cradles that face each other across the middle. The
owner ranks a narrow plate above the text, within reason: the plate narrows until the plastic between
facing cradles, from one cradle's cavity and slits to the other's, is 6 mm, a little more than the 5 mm
kept between neighbouring cradles. Each cradle keeps its label (value and currency sign, 4 mm), the
two of each end stacked beside their cradles; a motif sits in the middle, and the bottom face is plain.

All four holders share one length and width, the largest country's: 81.7 x 45.1 mm (Taiwan). A smaller
layout spreads its cradles apart to fill it: spare width goes between facing cradles, spare length
between the left and right pairs. Thickness still follows each country's slots (11.9 to 12.6 mm),
since a taller slot lets a lone coin tilt out and thicker rims change the snap.

```
Country    Plate width                  Middle motif
Thailand   43.8 mm (printed at 50.7)    elephant 11.2 mm
Taiwan     45.1 mm (printed at 49.1)    Taipei 101 14.3 mm (臺灣 would be under 5 mm, too small)
USA        41.2 mm                      bald eagle 14.3 mm, from the owner's eagle.svg
China      41.9 mm                      福 in Ma Shan Zheng, 14.3 mm
```

Neither width is printed yet.

## Motifs

A motif reads well when a designer drew it as solid shapes: the elephant, the bear and the owner's eagle.svg.
Shapes drawn here from coordinates and an emoji eagle built from thin outline strokes looked bad and were
dropped. Smoothing a motif to remove detail too fine to print rounded its corners and spoiled it; fine detail is
fixed one place at a time instead. The eagle cuts only the SVG's dark layer; its eye is cut whole around a
half-round pupil tilted to the eye's slant, its nostril is dropped, and a triangle of surface pinched at the
corner of the beak is filled.

China's middle is 福 (good fortune) brushed in Ma Shan Zheng, an SIL Open Font License calligraphy font from
Google Fonts kept in `fonts/` with its licence; drawn pandas did not read well. Its strokes are widened only
0.05 mm, which keeps the brush detail and leaves almost every stroke 0.8 mm or wider.

A small ฿ or ¢ has its bar crossing the letter's counters, which close into specks at label size. The sign is
cut as the font's letter with the bar showing above and below it, and the letter is not widened.

## Coin data

Diameters are the central banks' figures. Taiwan's thicknesses come from coin catalogues, not
calipers; they set the stack heights, which have about 0.4 mm of spare room. The owner measured an
NT$5 at 22.5 to 23 mm against the 22.0 mm specification and chose 22.0. US coins are the US Mint's figures,
not measured. The dime, at 17.91 mm, is smaller than any printed coin and takes the narrowest printed rim,
1.4 mm; its cradle is the USA test print.
