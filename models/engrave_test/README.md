# Engrave test

A tile that finds the smallest engraved detail that prints clean on the top face, so text and symbols
on any part can be sized from it instead of test-printing each design. Two identical tiles print
together: the left one ironed, the right one not.

Each row steps one property from small to large, left to right. The row number is the count of square
pits in the left margin; the chamfered corner is top left.

```
Row  Property                         Values (mm)
A    groove along Y                   0.4 0.5 0.6 0.7 0.8 0.9 1.0 1.2
B    groove along X                   same
C    rib between two 1 mm grooves     0.4 0.5 0.6 0.7 0.8 1.0 1.2 1.5
D    island in a 1 mm groove ring     0.4 0.6 0.8 1.0 1.2 1.5 2.0 2.5 (diameter)
E    round hole                       0.4 0.5 0.6 0.8 1.0 1.2 1.5 2.0 (diameter)
F    pocket depth, 4 x 4 mm           0.3 0.5 0.7 1.0 1.4
G    coin holder labels as printed    10฿ 1元 25¢ 5角
H    same labels, strokes +0.15 mm    same
```

Text and symbols break down into these properties: a stroke is a groove (A, B), the plastic between
two strokes is a rib (C), a counter such as the inside of 0 or 8 is an island (D), and a dot is a hole
(E). Read the smallest clean value in each row, and keep every engraved design above those.

The labels come from the coin holder model, so row G changes with it.

## Results

Not printed yet.
