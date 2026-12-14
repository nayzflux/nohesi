import { unzlibSync } from 'fflate'
import municipal from './map/municipal.js'
import recess from './map/recess.js'
import roofs from './map/roof.js'
import apertures from './map/apertures.js'
import landmarks from './map/landmark.js'

// Do not make a visitor to one street download measurements of the whole
// city. Vite discards the embedded maps in network builds. Node, Vite dev
// and the explicit offline build can work entirely without HTTP.
const index = typeof __BUILDING_PACKS__ === 'undefined' ? null : __BUILDING_PACKS__
// Keep this condition a compile-time literal. The injected dictionary is an
// object, and the bundler cannot always fold its truthiness before parsing.
const builtin = typeof __STREET_VERSION__ === 'undefined' || !__STREET_VERSION__
  ? {roofs, apertures, landmarks, recess, municipal} : null
const monuments = new Map()
export const municipalData = tile => builtin ? builtin.municipal[tile.key] : tile.block?.municipal
export const recessData = tile => builtin ? builtin.recess[tile.key] : tile.block?.recess
export const roofData = tile => builtin ? builtin.roofs[tile.key] : tile.block?.roof
export const apertureData = tile => builtin ? builtin.apertures[tile.key] : tile.block?.openings
export const landmarkData = id => builtin ? builtin.landmarks[id] : monuments.get(id)

export function decodeBlock(bytes, key) {
  const block = JSON.parse(new TextDecoder().decode(unzlibSync(bytes)))
  if (block.version !== 1 || block.key !== key) throw Error('Invalid building survey')
  return block
}

export async function fetchBlock(tile) {
  const hash = index?.[tile.key]
  if (!hash || tile.block || location.protocol === 'file:') return
  const response = await fetch('./buildings/' + hash + '.bin', {signal:AbortSignal.timeout(6000)})
  if (!response.ok) throw Error(response.statusText)
  const block = decodeBlock(new Uint8Array(await response.arrayBuffer()), tile.key)
  for (const [id, data] of block.monuments ?? []) monuments.set(id,data)
  tile.block = block
}
