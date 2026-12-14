// Centre nautique Tony-Bertrand. Local axes in metres: u towards Quai
// Claude-Bernard, v downstream. The changes in curvature of the two retaining
// walls are measured on Grand Lyon / CRAIG 2023 ground and wall returns.
export const datum = { x:323, z:460, bearing:.503, apron:164.45 }
// [v,u] samples along each bank, joined by cross-walls at the ends.
export const west = [
  [-222,-17.2],[-219,-20],[-215,-22.9],[-210,-24.95],[-205,-26.1],
  [-199,-26.65],[-195,-26.55],[-155,-23.1],[-120,-20.3],[-90,-18.54],
  [-60,-17.27],[-40,-16.46],[-20,-15.86],[0,-15.54],[30,-15.25],
  [60,-15.06],[94,-14.87],[124,-14.74],[130,-14.47],[135,-13.68],
  [140,-12.43],[145,-9.86],[150,-6.04],[154,-1.62],[160,6.14],[164,11.56]
]
export const east = [
  [-222,20.54],[-90,20.57],[135.8,20.45],[136.6,17.6],[138,15.4],
  [140,13.8],[142.4,12.95],[145,12.8],[157,12.77],[161,12.42],[164,11.83]
]
