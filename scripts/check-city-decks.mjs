// Report the geometric decision for every survey bridge, independently of
// tile load order. --json also includes ambiguous and unmatched shells.
import models from '../src/map/models.js'
import { unpack } from '../src/lyon.js'
import { matchDeck, duplicateDeck } from '../src/deck-match.js'

const shells=[]
for(const [tile,data] of Object.entries(models)) {
  for(const [id,[bridge,xyz,indices]] of unpack(data).entries()){
    if(!bridge)continue
    const points=[]
    for(let i=0;i<xyz.length;i+=3)points.push(xyz.slice(i,i+3).map(v=>v/10))
    const evidence=matchDeck(points,indices)
    const reason=!duplicateDeck(evidence)?'retain':evidence.flush>.98?'coincident':'clearance'
    shells.push({tile:Number(tile),id,reason,...evidence})
  }
}
const count=reason=>shells.filter(s=>s.reason===reason).length
const counts={survey:shells.length,coincident:count('coincident'),clearance:count('clearance'),retain:count('retain')}
if(process.argv.includes('--json'))console.log(JSON.stringify({counts,shells}))
else{
  console.table(shells.filter(s=>s.reason!=='retain').map(s=>({
    tile:s.tile,id:s.id,reason:s.reason,'area m²':Math.round(s.area),
    'coverage %':Math.round(s.support*100),'on bridge %':Math.round(s.span*100),
    'clearance conflict %':Math.round(s.conflict*100)
  })))
  console.log(counts)
}
