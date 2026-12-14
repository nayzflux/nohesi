// The official GTFS does not contain shapes. Download the directional
// variants separately, including metro, funicular, river and airport links.
import { createHash } from 'node:crypto'
import { mkdir, rename, writeFile } from 'node:fs/promises'
import { join } from 'node:path'

const out = process.env.LYON_TIMETABLES || 'F:/lyon-work/timetables'
const base = 'https://data.grandlyon.com/fr/geoserv/ogc/features/v1/collections/sytral:'
const layers = {
  bus: 'tcl_sytral.tcllignebus_2_0_0',
  tram: 'tcl_sytral.tcllignetram_2_0_0',
  metro: 'tcl_sytral.tcllignemf_2_0_0',
  river: 'tcl_sytral.tcllignefluv',
  express: 'rx_rhonexpress.rxligne_2_0_0'
}

await mkdir(out, {recursive:true})
for (const [mode,layer] of Object.entries(layers)) {
  const url = base+layer+'/items?f=application/geo%2Bjson&limit=5000&sortby=gid&crs=EPSG:4171'
  const response = await fetch(url,{redirect:'error',signal:AbortSignal.timeout(60000)})
  if (!response.ok) throw Error(layer+' HTTP '+response.status)
  const bytes = Buffer.from(await response.arrayBuffer())
  const {features, numberMatched, timeStamp} = JSON.parse(bytes.toString())
  if (!features.length || features.length !== Number(numberMatched))
    throw Error('Incomplete collection '+layer)
  const source = {url, sha256:createHash('sha256').update(bytes).digest('hex'),
    fetched:timeStamp, bytes:bytes.length, count:features.length}
  const file = join(out, mode+'.json')
  await writeFile(file+'.tmp', bytes)
  await rename(file+'.tmp', file)
  await writeFile(file+'.source', JSON.stringify(source)+'\n')
  console.log(mode, source.count, source.bytes)
}
