// Fit doors to the same reconstructed spans as the driving view. Only reviewed
// physical shop signs can be promoted from the local cache to the game.
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { terrain, evict } from '../src/terrain.js'
import { tileId } from '../src/lyon.js'
import { architecture } from '../src/architecture.js'
import { shopLocations, shopBay } from '../src/storefronts.js'
import { merchantBay } from '../src/commerce.js'

const folder = join(process.env.LYON_WORK ?? 'F:/lyon-work','commerce')
const wall = {userData:{}}
const materials = {stone:Array(4).fill(wall),business:wall,church:wall,hall:wall,quays:wall,renaissance:wall,canut:wall}
const round = value=>Math.round(value*100)/100
// Public-facing shop signs only. Do not approve personal names, legal names,
// mixed NAF categories with conflicting trade (e.g. pet store vs florist) or
// ambiguous labels. In particular a fresh download cannot publish new names.
const approved = new Set([
  'LA MECANIQUE DES FLUIDES','LA RAFFINERIE VALMY','LE JOKER','LE VOXX',
  'MALTING-POT','ORGAO BEER HOUSE','BEAUTIFUL ESTHETIQUE SPA COIFFURE',
  'ESSENCE OF BEAUTY SALON','BOUCHERIE DES AURES','LIGNE 19','METAMORPHOSE',
  'OH MY ROBE','AU BONHEUR DES SAISONS','GALITE BEAUTE','CHAMAZONIA',
  'DELICE FOOD',"KEBAB D'OR",'KOUL EXPRESS','LE MAGISTRAL','MEAL GRILL',
  'MIX FOOD','PIZZA COSY','LE COMPTOIR CHEZ VOUS','12EME AVENUE BARBER',
  '5EME HAIR','BARBER GROUND','LE MAJESTIC','PEOPLE COIFF','R ZEN COIFFURE',
  "SALON DE L'HORLOGE",'JEEVEE.TECH','KRYS','VISION UNIK','MEDALIN CHOC',
  'A LA BELLE EPOQUE','CLUB 121',"L'AVANT-SCENE",'LA RAFFINERIE','MAISON SAVEUR',
  'NINKASI','PORTUGALIA','LA DEMI LUNE',
  'LE COURT CIRCUIT','MAISON TEDD','CAMILLE ALBANE','CAFE NOUSCH'
])
const review = process.argv.includes('--review')
const candidates = JSON.parse(readFileSync(join(folder,'candidates.json')))
  .filter(row=>review || approved.has(row[5]))
  .sort(([x,z],[a,b])=>tileId(x,z)-tileId(a,b) || x-a || z-b)
const stats = {candidates:candidates.length,tiles:0,measured:0,commercial:0}
const fitted = []
const result = {}
for (const row of candidates) {
  const [x,z] = row
  const tile = terrain(x,z)
  if (!tile) continue
  evict(x,z)
  const near = []
  for (let i=-1;i<=1;i++) for (let j=-1;j<=1;j++) {
    const t = terrain(tile.x0+i*240,tile.z0+j*240)
    if (!t || Math.abs(x-t.x0-120)>186 || Math.abs(z-t.z0-120)>186) continue
    near.push(t)
    if (!t.fronts) {
      architecture(t,{prop(){},face(){}},materials)
      if (++stats.tiles%100===0) console.log(stats)
    }
  }
  const fronts = near.flatMap(t=>t.fronts)
  const bay = merchantBay(row,fronts,fitted,shopBay)
  if (!bay) continue
  const prior = near.flatMap(t=>shopLocations(t,false))
  if (prior.some(s=>Math.hypot(s.x-bay.x,s.z-bay.z)<s.half+bay.half+.1)) continue
  fitted.push(bay)
  if (bay.opening) stats.measured++
  else stats.commercial++
  ;(result[tile.key]??=[]).push([...row,round(bay.x),round(bay.z)])
}

console.log(stats)
if (review) {
  writeFileSync(join(folder,'review.json'),JSON.stringify(result))
} else {
  writeFileSync('src/map/commerce.js',
    '// Sirene, PLU-H · Métropole de Lyon, BAN · IGN, © OSM contributors · scripts/commerce.mjs\n' +
    'export default '+JSON.stringify(result,null,1)+'\n')
}
