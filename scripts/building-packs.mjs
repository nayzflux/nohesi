import { stock } from '../src/municipal.js'
import { unpack } from '../src/lyon.js'
import { footprintKey, wallPlan } from '../src/facades.js'
import { readings, observationCounts } from '../src/apertures.js'
import { capTopology, projectShell, meshStamp } from '../src/building-topology.js'
import { hasRoofSurvey } from '../src/roof.js'
import { missingFaces, repairShell } from '../src/shells.js'
import renewals from '../src/map/renewals.js'
import tiles from '../src/map/tiles.js'
import { createHash } from 'node:crypto'
import { deflateSync } from 'node:zlib'
import municipal from '../src/map/municipal.js'
import recess from '../src/map/recess.js'
import roofs from '../src/map/roof.js'
import apertures from '../src/map/apertures.js'
import landmarks, { locations } from '../src/map/landmark.js'

// Same appended, never reordered outlines as terrain(). Avoid loading
// the whole terrain and street mesh during the Vite config pass.
export function buildingTile(key) {
  const buildings=unpack(tiles[key])[3]
  return {key,buildings:renewals[key]?buildings.concat(renewals[key]):buildings}
}

export function preparePanels(xyz,indices) {
  const points=[]
  let low=Infinity
  for(let i=0;i<xyz.length;i+=3) {
    points.push([xyz[i]/10,xyz[i+1]/10,xyz[i+2]/10])
    low=Math.min(low,xyz[i+1]/10)
  }
  const plan=[meshStamp(xyz,indices),wallPlan(points,indices)]
  const {skip,patches,original}=repairShell(points,indices,low,missingFaces)
  if(skip||patches.length){
    const removed=[]
    if(skip)for(let i=0;i<skip.length;i++)if(skip[i])removed.push(i)
    const lookup=new Map(points.map((p,i)=>[p,i]))
    plan.push([removed,patches.map(p=>lookup.get(p)),original])
  }
  return plan
}

// Stable, independent cache keys for terrain/roads and detailed buildings.
// Changes to one house cause only one extra tile to be re-downloaded.
export function buildingPacks() {
  const blocks = new Map()
  const block = key => {
    if (!Number.isInteger(key)) throw Error('Missing building tile')
    if (!blocks.has(key)) blocks.set(key, {key,version:1})
    return blocks.get(key)
  }
  for (const [key,data] of Object.entries(municipal)) block(+key).municipal=data
  for (const [key,data] of Object.entries(recess)) block(+key).recess=data
  for (const [key,roof] of Object.entries(roofs)) block(+key).roof=roof
  for (const [key,data] of Object.entries(apertures)) block(+key).openings=data
  for (const [id,data] of Object.entries(landmarks))
    (block(+locations[id]).monuments??=[]).push([+id,data])
  // Keys and geometry are based on the exact same inventory the client
  // assembles, after municipal replacement of the old OSM outlines.
  for (const k of Object.keys(tiles)) {
    const key=+k, tile=buildingTile(key)
    const {models,footprints=[],first}=stock(tile)
    if(!models.length&&!footprints?.length)continue
    const survey=readings(tile)
    const confidence=[],observations=[],panels=[]
    const offsets=new Set(recess[key]?unpack(recess[key]).map(row=>row[0]):[])
    function evidence(id,kind,roof){
      const counts=observationCounts(survey,id)
      confidence.push(kind|(counts[1]?4:0))
      observations.push([...counts,Number(roof)|(offsets.has(id)?2:0)])
    }
    const hulls=models.map(([bridge,xyz,indices],id)=>{
      // Provenance is per source object. It does not assert that every
      // surface was observed or that a replacement is still displayed.
      const plan=bridge?null:preparePanels(xyz,indices)
      panels.push(plan)
      evidence(id,(id<first?1:2)|(bridge?8:0),!bridge && hasRoofSurvey(tile,id,plan[0]))
      return bridge?null:projectShell(xyz,indices)
    })
    const caps=(footprints??[]).map(([,,,rings])=>{
      const id=footprintKey(rings)
      evidence(0x1000000+id,0,hasRoofSurvey(tile,'f'+id))
      return [id,capTopology(rings).faces]
    })
    block(key).shape={schema:2,hulls,caps,panels,confidence,observations}
  }
  const index={}, files=[]
  for(const [key,value] of blocks) {
    const source=deflateSync(Buffer.from(JSON.stringify(value)),{level:6})
    const hash=createHash('sha256').update(source).digest('hex').slice(0,20)
    index[key]=hash
    files.push({fileName:'buildings/'+hash+'.bin',type:'asset',source})
  }
  return {index,files}
}
