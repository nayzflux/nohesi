import { terrain, streetBorders, evict } from '../src/terrain.js'
import { fixtures } from '../src/placement.js'
import { treeProfile } from '../src/tree.js'
import { guardPanels } from '../src/guards.js'
import { roadTiles } from '../src/road.js'
import { size } from '../src/lyon.js'
import { inventoryShape } from '../src/inventory.js'

// Clients send a tile and a stable object ID, never a mesh, billboard,
// position or tree dimensions. Look up the canonical object on the map.
export function resolveDamage(id,key,pose){
  const u=Math.round(key/1000),v=key-u*1000
  const x=(u+.5)*size,z=(v+.5)*size
  if(Math.abs(x-pose.x)>size/2+170||Math.abs(z-pose.z)>size/2+170)return
  if(id.startsWith('guard:')){
    const s=Number(id.split(':')[1])
    const q=roadTiles.get(key)?.find(q=>q.s===s)
    const panel=q && guardPanels(q).find(p=>p.id===id)
    if(!panel)return
    const {p,r,yaw}=panel
    return {id,key,kind:'guard',len:panel.len,yaw,x:(p[0]+r[0])/2,y:(p[1]+r[1])/2,z:(p[2]+r[2])/2}
  }
  evict(x,z)
  const tile=terrain(x,z)
  if(!tile)return
  streetBorders(tile)
  const item=fixtures(tile).find(f=>f.id===id)
  if(!item||item.platform||item.kind==='drinking_water'||item.kind==='bus_stop'&&!item.compact)return
  if(inventoryShape(item.point)?.[3]===Infinity)return
  const {kind,y,yaw,point}=item
  const tree=kind==='tree'||kind==='wood'?treeProfile(point):undefined
  return {id,key,kind,x:item.x,y,z:item.z,yaw,tree}
}
