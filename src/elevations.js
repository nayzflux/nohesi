// CityGML is quantised to decimetres. When a roof corner is not directly
// over a foundation corner, the two halves of one facade can quantise to
// different plane IDs. Keep the original IDs for the survey and topology,
// but use one elevation and one doorway / window table across the diagonal.
// Never join across a vertical joint between neighbouring houses.
export function stitchWalls(layout, points, indices) {
  const edges=new Map(), joined=new Map()
  const key=p=> (Math.round(p[0]*10)*131072+Math.round(p[2]*10))*8192+Math.round(p[1]*10)
  const root=g=>joined.has(g)?root(joined.get(g)):g
  const toFrame=(from,to,u)=>u*(to.dx*from.dx+to.dz*from.dz)+from.plane*(from.dx*to.dz-from.dz*to.dx)
  function flush(a,b,g) {
    if(Math.abs(a[1]-b[1])<.52 || Math.abs((a[0]-b[0])*g.dx+(a[2]-b[2])*g.dz)<.7)return
    const u=key(a),v=key(b),id=u<v?u+':'+v:v+':'+u
    const prev=edges.get(id)
    if(!prev){edges.set(id,g);return}
    if(g===prev)return
    // Thin triangles on a stepped facade may have a poor estimated
    // normal even though all their vertices lie near the same plane.
    // Retain these adjacencies for the procedural UV pass only.
    if(!prev.record&&!g.record&&Math.abs(prev.dx*g.dx+prev.dz*g.dz)>.985)
      (layout.diagonals??=[]).push([prev,g,a,b])
    const h=root(prev),f=root(g)
    if(h===f||Math.abs(h.dx*f.dx+h.dz*f.dz)<.99935)return
    // Reject nearby return walls, setbacks and sloped mansards. The
    // common edge by itself is not evidence that the full span is flat.
    const delta=u=>u*(h.dx*f.dz-h.dz*f.dx)+f.plane*(f.dx*h.dx+f.dz*h.dz)-h.plane
    if(Math.max(Math.abs(delta(f.left)),Math.abs(delta(f.right)))>.21)return
    joined.set(f,h)
  }
  for(let i=0;i<layout.faces.length;i++){
    const g=layout.faces[i]
    if(!g||g.right-g.left<.8)continue
    const a=points[indices[i*3]],b=points[indices[i*3+1]],c=points[indices[i*3+2]]
    flush(a,b,g);flush(b,c,g);flush(c,a,g)
  }
  if(!joined.size)return
  const sets=new Map()
  for(const g of layout.groups.values()){
    const key=root(g)
    if(!sets.has(key))sets.set(key,[])
    sets.get(key).push(g)
  }
  const surfaces=new Map()
  for(const members of sets.values()){
    if(members.length<2)continue
    // Use the axis of the best observed and most complete of the two.
    // Rebase U and Y into the common extent before testing wall support.
    let best,score=-Infinity
    for(const g of members){
      const scan=g.record?.scan
      const bays=scan?.rows.reduce((s,r)=>s+r.length,0)??0
      const rank=(g.right-g.left)*(g.top-g.base)*(scan?3:g.record?2:1)+bays
      if(rank>score){best=g;score=rank}
    }
    const {dx,dz,plane}=best
    const surface={dx,dz,plane,left:Infinity,right:-Infinity,base:Infinity,top:-Infinity,
      triangles:[],record:best.record,street:best.street,reading:best.reading}
    let flat=true
    for(const g of members){
      const u=toFrame(g,best,g.left),v=toFrame(g,best,g.right)
      surface.left=Math.min(surface.left,u,v)
      surface.right=Math.max(surface.right,u,v)
      surface.base=Math.min(surface.base,g.base)
      surface.top=Math.max(surface.top,g.top)
      surfaces.set(g,surface)
    }
    for(const g of members){
      if(Math.abs(g.base-best.base)>.46 || Math.abs(g.top-best.top)>.46)flat=false
    }
    if(!flat || best.right-best.left < (surface.right-surface.left)*.8){
      for(const g of members)surfaces.delete(g)
      continue
    }
    if(surface.reading?.slope)surface.reading={...surface.reading,
      depth:surface.reading.depth+surface.reading.slope*(surface.left+surface.right-best.left-best.right)*.5}
    if(surface.record){
      const delta=best.left-surface.left
      const scan=best.record.scan
      surface.record={...best.record,first:best.record.first+delta,
        sill:best.record.sill+best.base-surface.base}
      if(scan)surface.record.scan={...scan,width:surface.right-surface.left,
        slabs:scan.slabs?.map(q=>({...q,x:q.x+delta})),
        members:scan.members.map(a=>a.ledge?a:{...a,at:a.at+delta}),
        rows:scan.rows.map(r=>r.map(b=>({...b,x:b.x+delta})))}
    }
  }
  for(let i=0;i<layout.faces.length;i++){
    const g=layout.faces[i],s=surfaces.get(g)
    if(!s || s.invalid)continue
    const tri=[points[indices[i*3]],points[indices[i*3+1]],points[indices[i*3+2]]]
    if(tri.some(p=>Math.abs(p[2]*s.dx-p[0]*s.dz-s.plane)>.21))s.invalid=true
    else s.triangles.push(tri)
  }
  for(const [g,s] of surfaces)if(!s.invalid)g.surface=s
}

// Project an unmeasured facade onto the axis of its longest shared
// diagonal. A step at the eaves must not change the texture origin or
// the number of storeys halfway across a window. Leave geometry, physical
// detailing, survey slots and any measured elevations exactly as they are.
export function stitchTextureFrames(layout,points,indices) {
  if(!layout.diagonals)return
  const joins=new Map()
  const available=g=>!g.record&&!g.recess&&!g.station&&!g.party&&!g.bands
  function group(g) {
    let node=joins.get(g)
    if(!node){
      node={members:[g],length:0}
      joins.set(g,node)
    }
    return node
  }
  for(const [left,right,a,b] of layout.diagonals){
    const u=left.surface??left,v=right.surface??right
    if(u===v||left.station||right.station||!available(u)||!available(v))continue
    let h=group(u),k=group(v)
    if(h.length<k.length)[h,k]=[k,h]
    if(h!==k)for(const member of k.members){
      joins.set(member,h)
      h.members.push(member)
    }
    const x=b[0]-a[0],z=b[2]-a[2],length=Math.hypot(x,z)
    if(length>h.length){
      const direction=(x*u.dx+z*u.dz)<0?-1:1
      h.dx=x*direction/length
      h.dz=z*direction/length
      h.plane=a[2]*h.dx-a[0]*h.dz
      h.length=length
    }
  }
  if(!joins.size)return
  for(const node of new Set(joins.values())){
    const {dx,dz,plane,members}=node
    if(members.some(m=>Math.abs(dx*m.dx+dz*m.dz)<.985))continue
    node.frame={dx,dz,plane,left:Infinity,right:-Infinity,base:Infinity,top:-Infinity}
  }
  for(let i=0;i<layout.faces.length;i++){
    const raw=layout.faces[i]
    if(!raw)continue
    const node=joins.get(raw.surface??raw)
    const frame=node?.frame
    if(!frame)continue
    for(let j=3*i;j<3*i+3;j++){
      const [x,y,z]=points[indices[j]]
      if(raw.station||raw.record||Math.abs(z*frame.dx-x*frame.dz-frame.plane)>.3){
        node.frame=null
        break
      }
      const u=x*frame.dx+z*frame.dz
      frame.left=Math.min(frame.left,u)
      frame.right=Math.max(frame.right,u)
      frame.base=Math.min(frame.base,y)
      frame.top=Math.max(frame.top,y)
    }
  }
  for(const [g,node] of joins)if(node.frame)g.textureFrame=node.frame
}
