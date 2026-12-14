import { polygon } from './map-mesh.js'
import { pan } from './roof-material.js'
import { adorn, ridge } from './roof-detail.js'

// Same plane families as roof_geometry.families(). The lower envelope is a
// continuous roof. Work on one triangle of the original footprint at a time:
// no convex hull or bounding rectangle ever covers the street or a courtyard.
function planes(ring,kind,angle,rise,colour,style,profile) {
  const x=Math.cos(angle), z=Math.sin(angle)
  let u0=Infinity, v0=Infinity, u1=-Infinity, v1=-Infinity
  for (let i=0;i<ring.length;i+=2) {
    const u=(ring[i]*x+ring[i+1]*z)/10, v=(ring[i+1]*x-ring[i]*z)/10
    u0=Math.min(u0,u)
    u1=Math.max(u1,u)
    v0=Math.min(v0,v)
    v1=Math.max(v1,v)
  }
  const w=u1-u0, d=v1-v0, short=Math.min(w,d)
  const facet=(dx,dz,b) => {
    const slope=Math.hypot(dx,dz)
    const axis=slope ? Math.atan2(-dx,dz) : angle
    return {height:p=>p.x*dx+p.y*dz+b, draw:pan(colour,style,axis,slope)}
  }
  const side=(a,b,start,len,sign,scale) => {
    const k=sign*scale*rise
    return facet(a*k,b*k,-(sign<0?start+len:start)*k)
  }
  const U=(s,n=2/w)=>side(x,z,u0,w,s,n)
  const V=(s,n=2/d)=>side(-z,x,v0,d,s,n)
  switch (kind) {
    case 1:return [V(1),V(-1)]
    case 2:return [U(1),U(-1)]
    case 3:return [U(1,2/short),U(-1,2/short),V(1,2/short),V(-1,2/short)]
    case 4:return [U(1),U(-1),V(1),V(-1)]
    case 5:return [V(1,1/d)]
    case 6:return [V(-1,1/d)]
    case 7:return [U(1,1/w)]
    case 8:return [U(-1,1/w)]
    case 9:return [V(1,1/(.38*d)),V(-1,1/(.62*d))]
    case 10:return [V(1,1/(.62*d)),V(-1,1/(.38*d))]
    case 11:return [U(1,4/short),U(-1,4/short),V(1),V(-1)]
    case 253: {
      // Separate measured falls to the two eaves of an offset gable.
      const {fraction,left,right}=profile
      const max=Math.max(left,right)
      const face=(sign,fall,span)=> {
        const sheet=V(sign,fall/(max*span*d))
        return {height:p=>sheet.height(p)+rise*(1-fall/max),draw:sheet.draw}
      }
      return [face(1,left,fraction),face(-1,right,1-fraction)]
    }
    default:return [facet(0,0,rise)]
  }
}

const lerp=(a,b,t)=>({x:a.x+(b.x-a.x)*t,y:a.y+(b.y-a.y)*t})
const eps=1e-7
function clip(vertices,distance) {
  const part=[]
  let a=vertices[vertices.length-1], fa=distance(a)
  for (const b of vertices) {
    const fb=distance(b)
    if ((fa>eps && fb<-eps) || (fa<-eps && fb>eps)) part.push(lerp(a,b,fa/(fa-fb)))
    if (fb<=eps) part.push(b)
    a=b
    fa=fb
  }
  return part
}

function paint(batch,outline,sheets,eave,colour) {
  for (let i=0;i<sheets.length;i++) {
    const sheet=sheets[i]
    let part=outline
    for (const other of sheets) {
      if (sheet===other) continue
      part=clip(part,p=>sheet.height(p)-other.height(p))
      if (part.length<3) break
    }
    if (part.length<3) continue
    // A diagonal through three collinear footprint vertices occasionally
    // survives triangulation as a zero-area face. Don't put a ridge on it.
    const a=part[0]
    let area=0
    for (let j=2;j<part.length;j++) {
      const b=part[j-1], c=part[j]
      area+=(b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x)
    }
    if (Math.abs(area)<1e-10) continue
    const vertices=part.map(p=>[p.x,eave+sheet.height(p),p.y])
    for (let j=2;j<vertices.length;j++)
      sheet.draw(batch,vertices[0],vertices[j-1],vertices[j])
    // Only the first of the two adjoining planes owns a folded seam.
    for (let j=0;j<part.length;j++) {
      const k=(j+1)%part.length
      for (let n=i+1;n<sheets.length;n++) {
        const other=sheets[n]
        if (Math.abs(other.height(part[j])-sheet.height(part[j]))<eps &&
            Math.abs(other.height(part[k])-sheet.height(part[k]))<eps)
          ridge(batch,vertices[j],vertices[k],sheet.colour??colour)
      }
    }
  }
}

function edge(ring,i) {
  return {x:ring[i]/10,y:ring[i+1]/10}
}

// Continue a wall to the exact sloping gable, or close the vertical step
// between two wings. Cut only where a roof plane actually changes ownership.
const level=[{height:()=>0}]
function curtain(batch,a,b,lower,upper,eave,tint) {
  const lines=lower.concat(upper)
  const cuts=[0,1]
  for (let i=0;i<lines.length;i++) for (let j=0;j<i;j++) {
    const u=lines[i].height(a)-lines[j].height(a)
    const v=lines[i].height(b)-lines[j].height(b)
    if (u>eps && v<-eps || u<-eps && v>eps) {
      const t=u/(u-v)
      const p=lerp(a,b,t), h=lines[i].height(p)
      if (lower.some(s=>s===lines[i]||s===lines[j]) && lower.some(s=>s.height(p)<h-eps)) continue
      if (upper.some(s=>s===lines[i]||s===lines[j]) && upper.some(s=>s.height(p)<h-eps)) continue
      cuts.push(t)
    }
  }
  cuts.sort((a,b)=>a-b)
  const heights=p=>[lower,upper].map(side=>eave+Math.min(...side.map(s=>s.height(p))))
  let p=a,[h,k]=heights(a)
  for (let i=1;i<cuts.length;i++) {
    if (cuts[i]-cuts[i-1]<eps) continue
    const q=lerp(a,b,cuts[i]), [y,z]=heights(q)
    if (Math.abs(h-k)>eps || Math.abs(y-z)>eps) {
      const A=[p.x,h,p.y], B=[q.x,y,q.y], C=[q.x,z,q.y], D=[p.x,k,p.y]
      if (Math.abs(y-z)<eps) batch.face(A,B,D,null,tint)
      else batch.face(A,B,C,Math.abs(h-k)<eps?null:D,tint)
    }
    p=q
    h=y
    k=z
  }
}

function inside(rings,x,z) {
  let yes=false
  for (const ring of rings) for (let i=0,j=ring.length-2;i<ring.length;j=i,i+=2) {
    const u=ring[i+1]/10, v=ring[j+1]/10
    if ((u>z)!==(v>z) && x<(ring[i]+(ring[j]-ring[i])*(z-u)/(v-u))/10) yes=!yes
  }
  return yes
}

export { clip, paint, edge, level, curtain, inside, lerp }

export function fittings(batch,rings,details,colour,height) {
  const support=(x,z)=>inside(rings,x,z) ? height({x,y:z}) : undefined
  for (const d of details) adorn(batch,d,support,colour)
}

// A measured change of height, eave direction or pitch splits the exterior
// into two parts. Keep the polygon's own triangles across the cut, even on
// a U-shaped block where the same line crosses multiple disjoint sections.
export function wings({rings,top,base,tint,edgeColour},angle,distance,parts) {
  const ring=rings[0], outline=[]
  for (let i=0;i<ring.length;i+=2) outline.push(edge(ring,i))
  const x=Math.cos(angle), z=Math.sin(angle)
  const cut=p=>(p.x-outline[0].x)*x+(p.y-outline[0].y)*z-distance
  const eave=top-Math.max(...parts.map(p=>p.offset+p.rise))
  if (eave<base+2 || rings.length!==1) return null
  const sections=parts.map(({angle,kind,rise,offset,colour,style},i)=>{
    const side=i ? p=>-cut(p) : cut
    const bound=clip(outline,side).flatMap(p=>[p.x*10,p.y*10])
    if (bound.length<6) return null
    const sheets=planes(bound,kind,angle,rise,colour,style)
    if (offset) for (const sheet of sheets) {
      const height=sheet.height
      sheet.height=p=>height(p)+offset
    }
    return {side,sheets,colour}
  })
  if (sections.includes(null)) return null
  return {
    eave,
    draw(batch) {
      polygon(rings,(a,b,c)=>{
        for (const {side,sheets,colour} of sections) {
          const part=clip([a,b,c],side)
          if (part.length>=3) paint(batch,part,sheets,eave,colour)
        }
      })
      const joins=[]
      const [left,right]=sections.map(s=>s.sheets)
      for (let i=0;i<outline.length;i++) {
        const colour=edgeColour?.(i)??tint
        const wall=(a,b,sheets)=>curtain(batch,a,b,level,sheets,eave,colour)
        const a=outline[i], b=outline[(i+1)%outline.length]
        const u=cut(a), v=cut(b)
        if (Math.abs(u)<eps) joins.push(a)
        if ((u>eps)!==(v>eps)) {
          const p=Math.abs(u)<eps?a:Math.abs(v)<eps?b:lerp(a,b,u/(u-v))
          if (a!==p && b!==p) joins.push(p)
          if (a!==p) wall(a,p,u>eps?right:left)
          if (b!==p) wall(p,b,v>eps?right:left)
        } else if (Math.abs(u)<eps && Math.abs(v)<eps) {
          const mid=lerp(a,b,.5)
          wall(a,b,inside(rings,mid.x+.001*x,mid.y+.001*z)?right:left)
        } else wall(a,b,u>eps?right:left)
      }
      joins.sort((a,b)=>(a.y-b.y)*x-(a.x-b.x)*z)
      for (let i=1;i<joins.length;i++) {
        const a=joins[i-1], b=joins[i], mid=lerp(a,b,.5)
        if (a===b || !inside(rings,mid.x+.001*x,mid.y+.001*z) ||
                    !inside(rings,mid.x-.001*x,mid.y-.001*z)) continue
        curtain(batch,a,b,left,right,eave,tint)
      }
    }
  }
}

export function shell({rings,original,top,base,tint,edgeColour},
                      {colour,style,angle,kind,rise,details=[],profile}) {
  if (kind===255) {
    // Keep the previous small pitched cap if one existed. Otherwise carry
    // the facade to the roof, avoiding a strip of tiles high on a wall.
    kind=original<top && rings.length===1 && rings[0].length===8 ? 4 : 0
    rise=kind ? top-original : 0
  } else {
    // Keep the existing maximum altitude and the road opening below it.
    rise=Math.min(rise,Math.max(0,top-base-2))
    if (rise<.1) { kind=0; rise=0 }
  }
  const eave=top-rise
  const sheets=planes(rings[0],kind,angle,rise,colour,style,profile)
  return {
    eave,
    draw(batch) {
      polygon(rings,(a,b,c)=>{
        if (!kind) {
          sheets[0].draw(batch,[a.x,top,a.y],[b.x,top,b.y],[c.x,top,c.y])
          return
        }
        paint(batch,[a,b,c],sheets,eave,colour)
      })
      let n=0
      if (rise>0) for (const ring of rings) for (let i=0;i<ring.length;i+=2)
        curtain(batch,edge(ring,i),edge(ring,(i+2)%ring.length),level,sheets,eave,edgeColour?.(n++)??tint)
      if (details.length) fittings(batch,rings,details,colour,
        p=>eave+Math.min(...sheets.map(s=>s.height(p))))
    }
  }
}
