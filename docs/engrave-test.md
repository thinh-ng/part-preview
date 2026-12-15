# Engrave test

A tile that finds which engraved top-face detail prints clean, so text and symbols in any script can
be sized from it without test-printing each design. `scripts/engrave_tile.py` draws the tile and
`scripts/export_engrave_test.py` writes `prints/engrave-test/engrave-test.3mf`: two identical tiles on
one plate, the left ironed and the right not, with the coin holder's top-face settings (0.1 mm layers,
4 walls, arachne, PETG).

Text breaks down into a few properties, and a design fails at the first one it goes under: a stroke is
a groove, the plastic between two strokes is a rib, a curved stroke round a closed counter (o, 8, ฿) is a
ring round an island, a dot is a hole, and a stroke ending in a point is a V groove. Each row steps one
property from small to large, left to right. Rows read left to right and top to bottom; two short rows
share a line where they fit, so the tile stays a small rectangle.

```
Line  Row  Property                                             Values, left to right
1     A    sample text 5 mm tall                                ệ8ü  ไทย  書鬱  あ
2     B    sample text 4 mm tall, the coin holder labels        same
      F    0.8 mm groove, depth                                 0.3 0.4 0.5 0.7 mm
3     C    sample text 3 mm tall                                same
      J    straight stroke tapering to a point, tip angle       10 15 20 30 45°
4     D    vertical stroke (l, 1, H)                            0.3 0.4 0.5 0.6 0.7 0.8 1.0 1.2 mm
      E    0.8 mm strokes side by side (m, 川), gap             0.3 0.4 0.5 0.6 0.8 1.0 1.2 1.5 mm
      L    strokes meeting (T, E, 十)                            T and X junctions
5     G    horizontal stroke (-, 二)                             0.3 to 1.2 mm, as D
      M    two 0.8 mm dots side by side (ü, ไ), gap             0.3 0.5 0.8 mm
6     H    straight diagonal stroke (/, A, X)                   0.3 to 1.2 mm, as D
      N    thin round stroke round a 0.8 mm counter             stroke 0.4 0.5 0.6 mm
7     I    0.8 mm round stroke round a counter (o, 8, ฿)        counter 0.4 0.6 0.8 1.0 1.5 2.0 mm
      K    dot (i, ., Thai and Japanese marks)                  0.4 0.6 0.8 1.0 1.2 1.5 2.0 mm
8     O    curved stroke tapering to a point (丿, 人, brush)     start width 0.6 0.8 1.0 mm
      P    open 0.8 mm curve (C, c, S), inner radius            0.3 0.6 1.0 mm
      Q    two strokes from one point (Λ, V, 人): wedge between  15 30 45°
      R    accent over a stroke (é, ệ, ữ), gap                  0.3 0.5 0.8 mm
9     S    square counter (口, 日), counter side                0.4 0.6 0.8 1.0 1.5 mm
      T    short stroke (丶, dash, comma), length               0.4 0.6 0.8 1.2 mm
      U    stroke beside an edge (label beside a cradle), gap   0.4 0.6 0.8 1.2 mm
```

Rows are engraved 0.7 mm, the coin holder's depth, except F. Features sit 1.2 mm apart; row E tests closer gaps. The sample text checks the rules on real
fonts (Segoe UI, Leelawadee UI, Microsoft YaHei and Yu Gothic, all bold) and is not widened. The text is sized by its full
height, the way the coin holder's 4 mm labels measure about 4 mm.

Published tests were checked first. The MakerWorld and Printables text gauges step whole Arial Bold
words through sizes and depths; they show where one font fails, not which property failed, so they do
not carry over to Thai, Chinese or symbols. This tile steps the properties instead.

Below the rows, each tile names how it was printed in one line: PETG, 0.4 nozzle, 0.1 mm layers, 4
walls, and ironed or not ironed. The label is not part of the test: 1.8 mm semibold text raised
0.4 mm on a 0.4 mm strip, its top under the test face, so topmost-only ironing still irons the test face.
Each tile is about 45 x 49 x 1.0 mm.

`python scripts/export_engrave_test.py ironing` writes `engrave-test-ironing.3mf`: one ironed tile with
the ironing inset at 0.5 mm (stock 0.21 mm, flow 10% unchanged), to compare with the stock ironed tile.
The inset keeps the ironing pass that far from every edge, grooves included, so its extra plastic does not
spill into narrow grooves.

## Not covered

Raised text, text on side walls or the bed face, and colour changes are not on the tile; each needs its
own test.

## Reading it

For rows A to G, note the smallest value that prints with a clear, even edge and an open floor. For row
H, note how far up the tip fills in. Engraved designs then keep every stroke, rib, counter and dot above
those values; a font size that breaks one of them needs bolder strokes or a larger size.

## Results

Not printed yet.

Sources on the starting values: [3D Print Calcs text calculator](https://3dprintcalcs.pages.dev/design/text-emboss-calculator/)
(stroke 2 to 2.5 nozzle widths, depth 4 layers or more), [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-text-and-logos-how-to-emboss-engrave-and-print-clean-details)
(shallow recesses close under the top layers).
[MakerWorld quality gauge](https://makerworld.com/models/49380), [Printables text calibration](https://printables.com/model/392107-text-calibration).
