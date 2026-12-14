// Campus grid of LyonTech La Doua. All plan dimensions below are in metres
// along the street grid and all heights are IGN69, matching the terrain.
// scripts/geo/campus_survey.py aligns the 2018 and 2023 observations.
import * as T from 'three'
import { litPane } from './window-light.js'
import { texture } from './graphics.js'

export const concrete = 0xe7e2d6, chalk = 0xf3f0e9, shadow = 0x929798
export const frame = 0x39464d, glass = 0x354e60, zinc = 0x9ca6ae, gravel = 0x8c8a83
const angle = -Math.atan(.319), c = Math.cos(angle), s = Math.sin(angle)
const pane = [0x476479, 0x476478, 0x48677a, 0x3e596b, 0x365466, 0x425f74, 0x567388]
const rows = ['BU', 'CPE', 'I-FACTORY', 'BIBLIOTHÈQUE MARIE CURIE', 'INSA DE LYON', 'IRÈNE JOLIOT-CURIE',
  'LA ROTONDE','QUAI 43','ATRIUM','CONDORCET','DOUBLE MIXTE','GALILÉE','MDE','LE PATIO',
  'INSA LYON','DÉAMBULATOIRE']
const widths = [.22, .39, 1, 1, 1, 1, 1, 1, .72, 1, 1, .76, .36, 1, 1, 1]
let lettering, shellMaterial

export function localPlan(dx,dz) {
  return [dx*c+dz*s,dz*c-dx*s]
}

function signs() {
  const map = texture(1024, rows.length*128, ctx => {
    ctx.fillStyle = '#fff'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    rows.forEach((text, i) => {
      const y = 64 + i * 128
      if (text === 'CPE') {
        // Rounded open C, mirrored P bowl and E of the sign on the auditorium.
        ctx.save()
        ctx.translate(356, y - 46)
        ctx.strokeStyle = '#fff'
        ctx.lineWidth = 12
        ctx.lineCap = 'round'
        for (const [x, mirror] of [[37, false], [148, true], [262, false]]) {
          ctx.beginPath()
          const sign = mirror ? -1 : 1
          ctx.moveTo(x + 45*sign, 0)
          ctx.lineTo(x, 0)
          ctx.bezierCurveTo(x-45*sign, 0, x-45*sign, 65, x, 65)
          ctx.lineTo(x+45*sign, 65)
          if (mirror) ctx.lineTo(x+45*sign, 95)
          ctx.stroke()
        }
        ctx.fillRect(262, 28, 47, 10)
        ctx.font = 'bold 25px Arial'
        ctx.fillText('LYON', 229, 94)
        ctx.restore()
        return
      }
      ctx.font = 'bold 115px Arial'
      if (text === 'I-FACTORY') {
        // One letter per bay, so none disappear behind the concrete Ys.
        const step = 1024 / text.length
        for (let j=0;j<text.length;j++)ctx.fillText(text[j], (j+.5)*step, y+5, step*.78)
        return
      }
      ctx.fillText(text, 512, y + 6, 998 * widths[i])
    })
  })
  return new T.MeshLambertMaterial({ map, vertexColors: true, side: T.DoubleSide, alphaTest: .38 })
}

// The local x axis runs to the east along Jean Capelle. A wall runs from
// viewer-left to viewer-right. Positive offsets always project towards them.
export function studio(batch, far, x0, z0) {
  const at = (u, y, v) => [x0 + c*u - s*v, y, z0 + s*u + c*v]
  function solid(points,low,top) {
    if (!batch.solid) return
    const ring=points.flatMap(([u,v])=>{
      const [x,,z]=at(u,0,v)
      return [x*10,z*10]
    })
    batch.solid([ring],low,top)
  }
  function face(a, b, d, e, color, mat, ...rest) {
    if (!far && !mat) {
      if (!shellMaterial) {
        shellMaterial = new T.MeshLambertMaterial({
          side: T.DoubleSide, vertexColors: true, flatShading: true
        })
        shellMaterial.userData.wall = true
      }
      mat = shellMaterial
    }
    batch.face(a, b, d, e, color, mat, ...rest)
  }
  function block(x, y, z, w, h, depth, colour, yaw=0, roll=0, shape='box') {
    if (!far) batch.prop(...at(x,y,z), w,h,depth,colour,angle+yaw,shape,0,roll)
  }
  function wall(x, z, u, v) {
    const w = Math.hypot(u-x,v-z)
    const a = (u-x)/w, b = (v-z)/w, heading = Math.atan2(b,a)
    const plan = (t,d=0) => [x+a*t-b*d,z+b*t+a*d]
    const point = (t,y,d=0) => at(x + a*t - b*d, y, z + b*t + a*d)
    function pier(t,length,depth,low,top) {
      if (!batch.solid) return
      solid([plan(t-length/2,-depth/2),plan(t+length/2,-depth/2),
        plan(t+length/2,depth/2),plan(t-length/2,depth/2)],low,top)
    }
    const panel = (l, low, r, high, d, tint, mat, ...rest) =>
      face(point(l,low,d),point(r,low,d),point(r,high,d),point(l,high,d),tint,mat,...rest)
    function trim(t, y, d, length, h, depth, tint, roll=0) {
      block(x+a*t-b*d, y, z+b*t+a*d, length,h,depth,tint,heading,roll)
    }
    function brace(t, y, end, top, d, size, depth, tint) {
      trim((t+end)/2, (y+top)/2, d, Math.hypot(end-t,top-y),size,depth,tint,Math.atan2(top-y,end-t))
    }
    function sign(name, t, y, width, height, d, tint=0xffffff) {
      if (far) return
      const i = rows.indexOf(name), a = (1-widths[i])/2, b = 1-(i+1)/rows.length
      panel(t-width/2,y-height/2,t+width/2,y+height/2,d,tint,lettering ??= signs(),1,1,
        [a,b,1-a,b,1-a,b+1/rows.length,a,b+1/rows.length])
    }
    function lights(l, r, low, high, n, d=.015, colour=frame) {
      if (far) return
      const bay = (r-l)/n
      panel(l,low,r,high,d,colour)
      for (let i=0;i<n;i++) {
        const start = l+i*bay+.046, end = l+(i+1)*bay-.046
        const shade = Math.abs(Math.round(x*37+z*13+low*11+i*17))
        // Adjacent glazing separated by a narrow post belongs to the same office.
        const group=Math.max(1,Math.round(2.9/bay))
        const room=point(l+(Math.floor(i/group)+.5)*group*bay,low,d)
        panel(start,low+.058,end,high-.054,d+.012,pane[shade%pane.length],litPane(room,'office'))
        if (bay > 1.22 && shade%7 === 0)
          panel(start,high-(high-low)*.37,end,high-.06,d+.022,0x89979b)
      }
    }
    function doors(t, y, d, width=3, h=2.86) {
      trim(t,y+h/2,d,width,h,.13,zinc)
      for (const side of [-1,1]) {
        const middle=t+side*width/4
        trim(middle,y+h/2,d+.081,width/2-.16,h-.18,.058,glass)
        if(!far)panel(middle-width/4+.084,y+.1,middle+width/4-.084,y+h-.1,d+.114,glass,
          litPane(point(t,y,d),'hall'))
        trim(t+side*.19,y+h*.42,d+.15,.05,h*.36,.08,concrete)
      }
    }
    // Buttress in the wall-normal plane, from the column out to the soffit.
    function corbel(t, y, top, overhang, size, thickness, tint) {
      block(x+a*t-b*overhang/2,(y+top)/2,z+b*t+a*overhang/2,
        Math.hypot(overhang,top-y),size,thickness,tint,
        heading+Math.PI/2,Math.atan2(top-y,overhang))
    }
    return { point, panel, trim, brace, sign, lights, doors, corbel, pier, w }
  }
  // S, W, N, E; start at the viewer's left corner of each elevation.
  function sides(l,t,r,b) {
    return [wall(l,b,r,b), wall(l,t,l,b), wall(r,t,l,t), wall(r,b,r,t)]
  }
  function box(l,t,r,b,low,top,color,roof=color,floor=shadow) {
    const walls = sides(l,t,r,b)
    if (batch.solid) {
      solid([[l,t],[l,b],[r,b],[r,t]],low,top)
      return walls
    }
    for (const w of walls) w.panel(0,low,w.w,top,0,color)
    face(at(l,top,t),at(l,top,b),at(r,top,b),at(r,top,t),roof)
    if (!far && low > 169)
      face(at(l,low,t),at(r,low,t),at(r,low,b),at(l,low,b),floor)
    return walls
  }
  // Walk the perimeter from viewer-left to right, as for the box walls.
  // Use the very same unsimplified outline in the collision grid.
  function prism(outline,low,top,tint,roof=gravel) {
    if (batch.solid) {
      solid(outline,low,top)
      return []
    }
    const walls=[]
    for(let i=0;i<outline.length;i++) {
      const w=wall(...outline[i],...outline[(i+1)%outline.length])
      w.panel(0,low,w.w,top,0,tint)
      walls.push(w)
    }
    const p=(i,y)=>at(outline[i][0],y,outline[i][1])
    for(const [a,b,c] of T.ShapeUtils.triangulateShape(outline.map(([x,z])=>new T.Vector2(x,z)),[])) {
      face(p(c,top),p(b,top),p(a,top),null,roof)
      if(!far && low>169)face(p(a,low),p(b,low),p(c,low),null,shadow)
    }
    return walls
  }
  return { at, face, box, block, sides, wall, solid, prism, far }
}

export function arc(x,z,r,a,b,n) {
  return Array.from({length:n+1},(_,i)=>{
    const t=(a+(b-a)*i/n)*Math.PI/180
    return [x+r*Math.sin(t),z+r*Math.cos(t)]
  })
}
