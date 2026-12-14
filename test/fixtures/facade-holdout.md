# Lyon street-facing wall holdout

These are final-check labels for the offline aperture detector. They were
drawn on the rectified photographs without looking at detector output.
Keep the tiles out of training, automatic label generation and parameter
selection. Recheck the exclusion whenever the training data are rebuilt.

| Source | Inspected views | Retained | Empty regions | Windows | Doors | Shops |
|---|---:|---:|---:|---:|---:|---:|
| 2018 CityGML | 194 | 115 | 24 | 545 | 23 | 3 |
| 2023 photomesh | 98 | 80 | 13 | 466 | 4 | 2 |

The 195 retained views cover 164 different wall keys in 120 tiles. Of these
walls, 118 use footprint geometry and 46 use CityGML model geometry. There
are 31 walls in both files. Use the year as part of the observation key.
Report the two years separately. A direct comparison between years requires
the paired subset and the visible area common to each pair. The images can
differ in parallax, occlusion and even the building present at the address.

## What is annotated

Load `facade-holdout-2018.json` with `facade_labels.hand` and
`facade-holdout-2023.json` with the same reader and `cache=MESH`. Each
rectangle uses original 12 px/m image coordinates from the top left.
Only the selected region is scored. An empty list means no visible opening
in that region. A different part of the same wall may have windows.

The annotator selected a contiguous readable region in each view, including
faint shutters, shadows, repeated balconies and irregular bays. Boxes were
drawn separately for each year. Frames and transoms within one continuous
opening are grouped. A separate opening above a lintel gets its own box.
Long uninterrupted glazed strips can therefore be wide. An open balcony
bay is measured at the visible opening when the wall behind it is hidden.
The classes identify apparent form, without verifying commercial occupancy
or access. Boundaries and types can be uncertain in low-resolution views.
Each retained region has at least 95% valid image pixels and each box at
least 90%, counting alpha above 127. The mask only establishes availability
of imagery. It does not detect trees or incorrect projection.

## Sampling and reproducibility

The starting population is the output of `scripts/facade-priorities.mjs`.
Its score of at least 70 accounts for street distance, facing, area,
approach angle, road importance and previous survey coverage. This is a
proxy for exposure. It does not ray-trace a driver's actual view.

1. Exclude whole tiles in the frozen bootstrap cache (363), the four manual
   training files `lyon*.json` and `entrances*.json` (122), and the previous
   validation sets in `facade_labels.EXCLUDED` (30). The union has 398
   tiles. Keep only unique priority keys `(tile, group, id, slot)`. Duplicate
   priority entries are ambiguous and were skipped.
2. Among 2,426 remaining priority tiles, distinguish keys with a cached photo
   in 2018 alone (38,991), 2023 alone (751), or both (202). Freeze the 2023
   tile list and entry counts below because the cache was growing. Require a
   26 by 32 pixel patch with at least 90% valid alpha in each available
   image. Do not rank images by contrast or by detected openings.
3. Sort by ascending SHA-256 of the UTF-8 string
   `lyon-holdout-1:{tile}:{group}:{id}:{slot}`, using decimal integers.
   For 2018-only images the scan read masks only in the first sixteenth of
   the hash space (initial hexadecimal digit 0), which filled the quota.
4. In order, reserve up to 100 paired keys (87 available after constraints),
   150 keys from 2023 alone, then 230 from 2018 alone. Use one wall per
   `(tile, group, id)` and at most four walls per tile across all three
   lists, including reserves. Inspect the first 42 pairs, 56 single views
   from 2023, and 152 single views from 2018. These prefixes were extended
   during image review to reach the desired wall count after rejection.
   No model performance was used in this process.

Single-source lists yielded 81 readable 2018 views and 46 readable 2023
views. Of the 42 pairs, 31 had two readable views, three had only the
2018 view, three only the 2023 view, and five had none. Overall, 97 of
292 inspected views were rejected. The following one-based ranks refer
to the three reserved lists before any manual rejection.

| List and source | Roof or other plane | Vegetation | Clipped or insufficient region | Too ambiguous to label |
|---|---|---|---|---|
| 2018 only | 4,9,15,21,22,24,26,30,39,45,59,64,69,72,83,85,89,90,99,111,114,115,116,120,124,145 | 13,16,20,40,51,55,66,71,73,87,112,117,128,132,140 | 5,8,19,28,41,48,82,93,97,109,125,129,135,137,147 | 34,56,57,68,77,78,94,102,106,113,122,131,142,146,152 |
| 2023 only | — | 15,17 | 6,13,14,23,26,28,56 | 33 |
| Pair, 2018 | — | 2,34,39 | 27,37 | 8,21,25 |
| Pair, 2023 | — | — | 7,10,21,34,37 | 5,25,39 |

The frozen priority file SHA-256 is
`6f069b5b31b5b0fc9dd6d9c12b78f9f82af8c3c0d740e885a7809b4b30d9046c`.
The bootstrap cache SHA-256 is
`85d7f33bf0b210547b3b63b907889b4b26f30a226c70349f278920fcf3a7728e`.
The eligible 2023 cache tiles at the time of the draw were

```text
-20003 -19003 -18993 -18009 -18008 -18004 -18003 -18001 -17004 -17003
-14995 -14008 -13996 -12000 -11996 -10997 -10995 -10991 -10990 -9991
-9990 -9988 -7999 -7991 -7011 -7010 -7009 -6993 -6991 -6990
-5992 -5991 -5985 -5003 -4989 -4982 -4015 -4004 -4003 -3998
-3992 -3991 -3986 -2993 -2992 -2987 11 1011 1988 3012
5008 6009 6011 7992 8000 8993 9995 10995 11995 11996
11997 12011 12997 13006 14996 14997 14998 15001 15006 15996
15998 16998 17000 17999 18000 18996 18999 19009 21007
```

Take the following number of wall entries in each of the tiles above, in
the same order. Count from the beginning of each photomesh pickle in
insertion order, before filtering against the priority keys. Later runs
appended entries even to existing tiles. Replaying with these counts and
the rejection table reproduced the exact sets of 115 and 80 retained keys.
Use the JSON keys themselves if the cache is regenerated in another order.

```text
17 13 6 8 21 10 17 6 21 20
17 15 11 4 13 8 14 19 21 20
26 9 18 4 17 10 14 3 3 4
10 7 6 4 1 14 5 4 10 6
4 2 6 2 13 7 13 10 14 18
10 17 14 15 13 10 10 19 17 9
25 17 21 7 12 6 16 5 19 20
19 20 28 10 6 9 15 13 8
```

## Limits

This sample measures localization in readable, photographed regions near
roads. Training exclusions disproportionately remove the historic centre.
The 2023 cache was geographically selective and the design oversamples it.
Windows dominate the boxes. The very few shopfronts and doors cannot support
a reliable citywide estimate for either class. Dense repetitive elevations
can dominate a pooled score. Show the region counts, empty-region errors and
rejections alongside any detection metrics. Coverage of unphotographed or
unreadable walls and accuracy of the rendered fallback require separate checks.
