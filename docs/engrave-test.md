# Engrave test

A tile that finds which engraved top-face detail prints clean, so text and symbols in any script can
be sized from it without test-printing each design. `scripts/engrave_tile.py` draws the tile and
`scripts/export_engrave_test.py` writes `prints/engrave-test/engrave-test.3mf`: two identical tiles on
one plate, the left ironed and the right not, with the coin holder's top-face settings (0.1 mm layers,
4 walls, arachne, PETG).

Text breaks down into a few properties, and a design fails at the first one it goes under: a stroke is
a groove, the plastic between two strokes is a rib, a closed counter (inside 0, 8, ฿) is an island,
a dot is a hole, and a stroke ending in a point is a V groove. Each row steps one property from small to
large, left to right, top to bottom in this order. Each row's strip is only as long as its features, so
the right edge steps; that saves about 70 % of the filament of a full rectangle.

```
Row  Property                                   Values, left to right
A    groove along Y                             0.3 0.4 0.5 0.6 0.7 0.8 1.0 1.2 mm
B    groove along X                             same
C    groove at 45°                              same
D    rib between two 1 mm grooves               0.3 0.4 0.5 0.6 0.8 1.0 1.2 1.5 mm
E    comb: 3 grooves and 2 ribs, all one width  0.4 0.5 0.6 0.7 0.8 mm
F    island in a 1 mm groove ring, diameter     0.4 0.6 0.8 1.0 1.2 1.5 2.0 mm
G    round hole, diameter                       0.4 0.5 0.6 0.8 1.0 1.2 1.5 2.0 mm
H    V groove, tip angle                        10 15 20 30 45 60°
I    0.8 mm groove, depth                       0.3 0.4 0.5 0.7 mm
J-L  sample text 2.5, 3, 4 mm tall              Ag8  ไทย  書鬱  あ
```

Rows A to H are engraved 0.7 mm, the coin holder's depth, in 3 mm long features. The sample text checks
the rules on real fonts (Segoe UI, Leelawadee UI, Microsoft YaHei and Yu Gothic, all bold) and is not
widened. Large text is left out: the Thai holder's labels printed fine.

Below the rows, each tile names how it was printed: PETG, 0.4 nozzle, 0.1 mm layers, 4 walls, and ironed
or not ironed. The label is not part of the test: 2.2 mm regular-weight text raised 0.4 mm on a 0.4 mm
strip, its top under the test face, so topmost-only ironing still irons the test face. Each tile is about
47 x 58 x 1.0 mm.

## Reading it

For rows A to G, note the smallest value that prints with a clear, even edge and an open floor. For row
H, note how far up the tip fills in. Engraved designs then keep every stroke, rib, counter and dot above
those values; a font size that breaks one of them needs bolder strokes or a larger size.

## Results

Not printed yet.

Sources on the starting values: [3D Print Calcs text calculator](https://3dprintcalcs.pages.dev/design/text-emboss-calculator/)
(stroke 2 to 2.5 nozzle widths, depth 4 layers or more), [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-text-and-logos-how-to-emboss-engrave-and-print-clean-details)
(shallow recesses close under the top layers).
