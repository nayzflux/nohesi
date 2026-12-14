# Lyon walking surfaces

Run from the repository root with the local map pipeline dependencies and
caches. No part of this step downloads data or modifies the road graph.

```sh
python -B scripts/geo/walk_survey.py
python -B scripts/geo/walk_survey.py --inspect -5998
python -B scripts/geo/walk_survey_test.py
node --test test/walk-survey.test.js
```

The first command writes `src/map/walk-survey.js`. Run after packing streets
and tiles and compiling the step survey. The second prints one tile without
changing game assets. A cold run reads many LAZ blocks. Local measurements
in `.geo/walk-laser/` are reusable only for the same station coordinates and
LAZ file revision. Source credits are in `public/licences/lyon.txt`.

* OpenStreetMap `.geo/lyon.osm.pbf` supplies explicit surface, handrail and
  barrier tags. Match each way to its packed path by repeating the original
  simplification and tile split. Skip ambiguous matches, crossings, grade
  separations and ramps already fitted by the step survey. Use existing
  street furniture for bollards that are already inventoried.
* Métropole de Lyon PCRS `pcrs.npz`, `pcrs-walls.npz` and
  `pcrs-facades.npz` give pairs of roughly parallel boundaries. Fit sustained
  cross sections between consecutive edges. Preserve endpoint coordinates
  and reconcile widths across tile splits. A path without enough evidence
  keeps its mapped width or the previous default. The 2023 orthophoto in
  the local ortho cache can veto excessive widening onto a visible grass
  verge on steep paths. It does not identify paving under trees.
* Screen grades against `.geo/ground-2m.npy`. Fit the steep ones against
  direct 2023 class 2 ground returns in `LYON_LIDAR/global_2023`, filling
  short gaps from consistent PCRS side heights. Reject profiles with sparse
  support, disagreement with the terrain or an abrupt rise. All other paths
  follow the terrain. At PCRS staircases lacking endpoint heights, fit the
  step rise to clusters of class 1 and 2 returns at measured tread positions.
  Returns from the road below can share a column with a higher tread.
* For roads the Métropole street inventory `.geo/chaussee.json` already
  supplies the stone family through `lyon_profiles.widths`. Refine this
  family with local material descriptions and matched OSM cobbles.

`walkSurvey(tile,path)` returns a surface, ordered horizontal controls and
optional elevations in decimetres, full widths in metres per control,
handrail side in path order (left −1, right 1, both 2), and deduplicated
barrier positions in metres with heading in radians. A null elevation array
means to drape the path. Pass the original path or its `pathProfiles` view.
`stairLevels(tile,path)` returns two centimetre heights in survey order.
`roadPaving(segment)` returns a stone material only for a surveyed stone
section. None of these functions assigns vehicle access.

The Génovéfains regression in tile −5998 exercises parallel cobbles and
asphalt, the fixed cycle barrier and the separate flight east of Choulans.
The synthetic checks cover noisy laser returns, a false ground level under
a stair, transverse edges and split ribbons. Changes to the OSM extract or
tile order require regeneration and a review of the regression fixture.
