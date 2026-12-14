import { unpack } from './lyon.js'
import encoded from './map/shop-search.js'

const fold = text => text.toLowerCase().normalize('NFD')
  .replace(/[\u0300-\u036f]/g,'').replace(/œ/g,'oe').replace(/[^a-z0-9]+/g,' ').trim()
let shops

// The second half of a query can identify a street, e.g. "Ninkasi Gerland".
// Require at least one match on the sign itself to keep street searches useful.
export function searchShops(query,car,limit=6) {
  const match=fold(query)
  if(match.length<3||!/[a-z]/.test(match)||limit<=0)return []
  if(!shops){
    const [streets,rows]=unpack(encoded)
    shops=rows.map(([name,id,number,x,z])=>{
      const street=streets[id], address=number?number+' '+street:street
      return {name,key:fold(name),address:fold(address),label:name+' · '+address,street,x:x/10,z:z/10}
    })
  }
  const tokens=match.split(' ')
  const hits=[]
  for(const shop of shops){
    const {key,address,x,z}=shop
    const exact=key===match
    const prefix=key.startsWith(match)
    if(!prefix && (!tokens.some(t=>t.length>=2 && key.includes(t)) ||
       !tokens.every(t=>key.includes(t)||address.startsWith(t)||address.includes(' '+t))))continue
    hits.push({shop,rank:exact?0:prefix?1:key.includes(match)?2:3,d:(x-car.x)**2+(z-car.z)**2})
  }
  hits.sort((a,b)=>a.rank-b.rank||a.d-b.d)
  return hits.slice(0,limit).map(({shop:{label,x,z,street},rank})=>({label,x,z,street,exact:rank===0}))
}
