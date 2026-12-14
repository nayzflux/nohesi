// Scope both the near models and the distant silhouettes to the original
// owner tiles, even for the separate stair tower of the science library.
import { footprintKey } from './facades.js'
import owners from './map/campus-owners.js'
import extra from './map/campus-extra.js'
import { science, marieCurie } from './campus-libraries.js'
import { cpe } from './campus-cpe.js'
import { iFactory, inl } from './campus-labs.js'
import { saddleHall, rotonde } from './campus-theatres.js'
import { dome, pagode, haefely, vanDeGraaff } from './campus-physics.js'
import { atrium, condorcet, quai43, mendel } from './campus-lyon1.js'
import { canopy, chaufferie, capelle } from './campus-roofs.js'
export { campusOccupied } from './campus-roofs.js'
import { mde, galilee, doubleMixte } from './campus-life.js'

export function isCampusModel(tile,rings) {
  if(!owners[tile.key] && !extra[tile.key])return false
  const key=footprintKey(rings)
  return owners[tile.key]?.includes(key) || extra[tile.key]?.includes(key) || false
}

export function isCampusShell(tile,id,xyz) {
  // Atrium (69266AD8). Verify the vertices as well as the slot, so an
  // unrelated replacement loaded into this slot never disappears.
  return tile.key===9989 && id===1 && xyz.length===84 &&
    xyz[0]===24783 && xyz[1]===1672 && xyz[2]===-23944
}

// Traverse the same envelopes as the skyline, without generating the
// decorative mesh, instancing any props or creating GPU materials. The
// ground-floor boxes and irregular footprints include their own heights so
// courtyards, overhangs and the upper-level links at CPE stay driveable.
export function addCampusSolids(tile,add) {
  if(owners[tile.key] || extra[tile.key])campus(tile,{face(){},solid:add},true)
}

export function campus(tile,batch,far=false) {
  switch (tile.key) {
    case 9987: haefely(batch,far); break
    case 9988: dome(batch,far); vanDeGraaff(batch,far); break
    case 9989: atrium(batch,far); break
    case 9990: condorcet(batch,far); break
    case 10987: cpe(batch,far); pagode(batch,far); break
    case 10988: science(batch,far,false); inl(batch,far); break
    case 10989: mendel(batch,far); break
    case 11988: science(batch,far,true); saddleHall(batch,far,'berger'); break
    case 11989:
      quai43(batch,far)
      doubleMixte(batch,far)
      galilee(batch,far)
      canopy(batch,far)
      break
    case 12987: rotonde(batch,far); mde(batch,far); break
    case 12988:
      marieCurie(batch,far)
      saddleHall(batch,far,'bassi')
      saddleHall(batch,far,'seguin')
      chaufferie(batch,far)
      break
    case 12989: iFactory(batch,far); break
    case 14988: capelle(batch,far); break
  }
}
