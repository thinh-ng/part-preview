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
share a line where they fit.

```
Line  Row  Property                                       Values, left to right
1     A    groove along Y                                 0.3 0.4 0.5 0.6 0.7 0.8 1.0 1.2 mm
      B    0.8 mm grooves, the rib between them widening  0.3 0.4 0.5 0.6 0.8 1.0 1.2 1.5 mm
2     C    groove along X                                 0.3 to 1.2 mm, as A
3     D    groove at 45°                                  0.3 to 1.2 mm, as A
      E    0.8 mm groove, depth                           0.3 0.4 0.5 0.7 mm
4     F    0.8 mm ring groove round an island, diameter   0.4 0.6 0.8 1.0 1.5 2.0 mm
5     G    round hole, diameter                           0.4 0.5 0.6 0.8 1.0 1.2 1.5 2.0 mm
6     H    V groove, tip angle                            10 15 20 30 45 60°
7-9   I-K  sample text 2.5, 3, 4 mm tall                  Ag8  ไทย  書鬱  あ
```

Rows are engraved 0.7 mm, the coin holder's depth, except E. The sample text checks the rules on real
fonts (Segoe UI, Leelawadee UI, Microsoft YaHei and Yu Gothic, all bold) and is not widened. Large text is
left out: the Thai holder's labels printed fine.

Published tests were checked first. The MakerWorld and Printables text gauges step whole Arial Bold
words through sizes and depths; they show where one font fails, not which property failed, so they do
not carry over to Thai, Chinese or symbols. This tile steps the properties instead.

Below the rows, each tile names how it was printed in two lines: PETG, 0.4 nozzle, 0.1 mm layers, 4
walls, and ironed or not ironed. The label is not part of the test: 2.2 mm regular-weight text raised
0.4 mm on a 0.4 mm strip, its top under the test face, so topmost-only ironing still irons the test face.
Each tile is about 41 x 48 x 1.0 mm.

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
