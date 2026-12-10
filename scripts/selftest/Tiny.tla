---- MODULE Tiny ----
\* A three-state counter used only to check that TLC runs.
EXTENDS Naturals
VARIABLE x
Init == x = 0
Next == x' = (x + 1) % 3
Inv == x < 3
====
