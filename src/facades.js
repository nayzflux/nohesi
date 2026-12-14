import * as T from 'three'
import { dressElevation } from './facade-relief.js'
import { entranceProfiles, entranceFaces } from './opening-relief.js'
import { bandTable } from './apertures.js'
import { measuredShader } from './facade-pattern.js'
import { texture } from './graphics.js'
import { nearest, road } from './road.js'
import { supportedSpans } from './storefronts.js'
import { inBuilding } from './placement.js'

// Offline tools listen here to enumerate the walls exactly as they are built.
export const probe = {}
// Walls large enough to carry at least one opening get a survey record.
export const surveyable = wall => wall.right - wall.left >= 2 && wall.top - wall.base >= 2.5
export { footprintKey } from './volume-profile.js'

// Surveyed facades are drawn by one shader from a few numbers per wall: the
// real count and position of the bays and storeys, the size of the windows,
// the render colour and the kind of ground floor. Nothing is photographic.
const lin = hex => {
  const c = new T.Color(hex)
  return `vec3(${c.r.toFixed(4)}, ${c.g.toFixed(4)}, ${c.b.toFixed(4)})`
}
const facadeShader = /* glsl */`
flat varying float facadeRow;
float facadeHash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}
float facadeBox(vec2 p, vec2 extent) {
  vec2 q = abs(p) - extent;
  return max(q.x, q.y);
}
// p: metres from the left end and above the base of the wall.
vec4 surveyAt(highp sampler2D tableMap, int index) {
  return texelFetch(tableMap, ivec2(index % 1024,index / 1024),0);
}
${measuredShader(lin)}
void facade(vec2 p, vec4 fa, vec4 fb, vec4 fc, vec4 fd, highp sampler2D tableMap, inout vec3 colour, out vec3 glow) {
  glow = vec3(0.0);
  float pitch = max(fa.x, 0.05), first = fa.y, storey = max(fa.z, 0.05), sill = fa.w;
  float ww = fb.x, wh = fb.y, bays = fb.z, floors = fb.w;
  float street = fc.x, groundKind = fc.y, style = fc.z, seed = fc.w;
  vec3 trim = fd.rgb;
  float px = clamp(max(fwidth(p.x), fwidth(p.y)), 0.0005, 2.0);
  float classic = step(style, 0.5);
  float loft = step(0.5, style) * step(style, 1.5);
  float modern = step(2.5, style);
  float glazed = step(3.5, style);
  float old = classic + loft;
  float foot = p.y - street;
  // Damp at the foot of the wall, then a stone plinth.
  vec3 wall = colour * (0.9 + 0.1 * smoothstep(0.0, 2.6, foot));
  // Grain of the render, up close only.
  wall *= 1.0 + (facadeHash(floor(p * 22.0)) - 0.5) * 0.07 * (1.0 - smoothstep(0.012, 0.05, px)) * (1.0 - glazed);
  wall = mix(wall, wall * vec3(0.8, 0.79, 0.78), smoothstep(px, -px, foot - 0.62) * (1.0 - glazed));
  colour = wall;
  if (bays < 0.5) return;

  float col = clamp(floor((p.x - first) / pitch + 0.5), 0.0, bays - 1.0);
  int address=int(fd.w + 0.5);
  vec4 bay = surveyAt(tableMap,address+int(col));
  float du = p.x - first - col * pitch - bay.x;
  ww = bay.y;
  float era = bay.z;
  float house = bay.w;
  float zoneTop = sill - 0.42;
  float zone = zoneTop - street;
  bool lower = p.y < zoneTop || floors < 0.5;
  float lev = clamp(floor((p.y - zoneTop) / storey), 0.0, max(floors - 1.0, 0.0));
  float dv = p.y - sill - lev * storey;
  float hw = wh;
  float pierced = 1.0;
  float railed = old * step(1.75, wh) * step(wh, 3.3);
  float shop = 0.0;
  float shopTop = street + min(zone - 0.12, 3.45);
  if (lower) {
    railed = 0.0;
    lev = -1.0;
    pierced = 0.0;
    if (groundKind > 1.5 && zone > 2.6) {
      shop = 1.0;
      // An entresol looks out above the tallest shopfronts.
      hw = zoneTop - shopTop - 0.8;
      dv = p.y - shopTop - 0.45;
      pierced = step(0.7, hw);
    } else if (groundKind > 0.5 && zone > 2.3) {
      hw = clamp(zone - 1.55, 0.7, min(wh, 1.9));
      dv = p.y - street - 1.1;
      pierced = 1.0;
    }
  } else {
    vec4 floorInfo = surveyAt(tableMap,address+int(bays)+int(lev));
    dv -= floorInfo.x;
    hw = floorInfo.y;
    // Bits mark unsupported openings (gable slopes, archways, real voids).
    float holes = col < 24.0 ? floorInfo.z : floorInfo.w;
    if(col<48.0 && mod(floor(holes / exp2(mod(col,24.0))),2.0) > 0.5) pierced=0.0;
    railed *= step(1.7, hw);
    // String course at each floor of a stone front.
    float line = p.y - zoneTop - lev * storey;
    colour = mix(colour, wall * 1.12 + 0.03, classic * smoothstep(px, -px, abs(line - 0.09) - 0.075));
    colour = mix(colour, wall * 0.78, classic * 0.6 * smoothstep(px, -px, abs(line + 0.02) - 0.035));
  }

  if (pierced > 0.5 && ww > 0.3) {
    vec2 extent = vec2(ww, hw) * 0.5;
    // Low segmental heads on a share of the older stone façades.
    float arch = classic * step(0.5,era) * step(era,3.5) * step(0.48,house) * step(1.55,hw);
    float rise = clamp(abs(du)/extent.x,0.0,1.0);
    float intrados = arch * min(0.23,ww*.14) * rise*rise;
    float d = max(facadeBox(vec2(du, dv - extent.y), extent),dv+intrados-hw);
    float id = facadeHash(vec2(col + seed, lev * 7.0 + seed * 0.37));
    float id2 = fract(id * 57.31);
    float border = classic * 0.15 + loft * 0.05;
    // Mineral jambs and shadow on the inner reveal. Across both axes
    // architectural details fade once smaller than their pixel footprint.
    float detail = 1.0 - smoothstep(.042,.16,px);
    float shadow = facadeBox(vec2(du-.04, dv - extent.y+.055),extent+border);
    colour *= 1.0 - .18 * old * detail * smoothstep(px,-px,shadow);
    colour = mix(colour, wall * 1.1 + 0.05, step(0.01, border) * smoothstep(px, -px, d - border));
    float voussoir = facadeBox(vec2(du,dv-hw-.066),vec2(.115,.118));
    colour = mix(colour,wall*1.14+.09,arch*detail*smoothstep(px,-px,voussoir));
    float reveal = smoothstep(px,-px,d-.046) * smoothstep(-px,px,d+.01);
    colour *= 1.0 - .32 * detail * reveal;
    // Folded, louvred wooden shutters need a wide pier between bays.
    float shutters = old*step(.33,house)*step(house,.70)*step(1.0,pitch-ww);
    if(shutters>0.5 && detail>0.0){
      float halfWing=min(.3*ww,(pitch-ww)*.22);
      float wing=facadeBox(vec2(abs(du)-extent.x-halfWing-.025,dv-extent.y),vec2(halfWing,extent.y));
      float ribs=.87+.13*smoothstep(.15,.55,fract(dv*11.0));
      vec3 wood=mix(${lin(0x546765)},${lin(0x784c39)},step(.54,house));
      colour=mix(colour,wood*mix(1.12,ribs,smoothstep(px,-px,wing+.045)),shutters*detail*smoothstep(px,-px,wing));
    }
    float ledge = facadeBox(vec2(du, dv + 0.06), vec2(extent.x + 0.14, 0.06));
    colour = mix(colour, wall * 1.12 + 0.06, (1.0 - glazed) * smoothstep(px, -px, ledge));
    float shade = facadeBox(vec2(du, dv + 0.16), vec2(extent.x + 0.14, 0.04));
    colour = mix(colour, wall * 0.74, (1.0 - glazed) * 0.7 * smoothstep(px, -px, shade));

    float inside = smoothstep(px, -px, d);
    float thick = mix(0.065, 0.045, modern);
    float pane = smoothstep(px, -px, d + thick);
    vec3 frame = mix(${lin(0xf1ebdd)}, ${lin(0x2d3238)}, modern);
    float t = clamp(dv / hw, 0.0, 1.0);
    float sweep = du / ww + 0.5 - (1.0 - t) * 0.34;
    vec3 glass = mix(${lin(0x1b2530)}, ${lin(0x6b8494)}, id * id * 0.8 + glazed * 0.2);
    glass = mix(glass, ${lin(0x9db8c9)}, 0.42 * smoothstep(0.04, 0.07, sweep) * smoothstep(0.24, 0.21, sweep));
    glass *= 0.78 + 0.34 * t;
    glass *= 1.0 - 0.45 * smoothstep(0.1, 0.0, hw - dv - thick);
    glass *= 1.0 - 0.3 * smoothstep(0.06, 0.0, du + extent.x - thick);

    float bars = (1.0 - modern) * step(0.85, ww) * step(ww, 2.6) * smoothstep(px, -px, abs(du) - 0.028);
    float mullion = step(0.5,era) * step(era,1.5) * old * step(.88,ww);
    bars = max(bars, mullion * smoothstep(px,-px, abs(du)-.071));
    bars = max(bars, old * step(1.6, hw) * smoothstep(px, -px, abs(dv - hw * 0.7) - 0.028));
    bars = max(bars, loft * smoothstep(px, -px, abs(dv - hw * 0.36) - 0.02));
    float panes = max(1.0, floor(ww / 1.15 + 0.5));
    float post = abs(fract((du / ww + 0.5) * panes + 0.5) - 0.5) * ww / panes;
    bars = max(bars, modern * step(1.5, panes) * smoothstep(px, -px, post - 0.022));

    // Blinds drawn part of the way down, wooden jalousies on the canut lofts.
    float drawn = step(id2, 0.45) * (0.2 + 0.6 * fract(id2 * 9.7));
    float blind = smoothstep(-px,px,dv-(1.0-drawn)*hw)*step(.01,drawn);
    float slat = mix(0.9 + 0.1 * step(0.5, fract(dv / 0.1)), 0.95, clamp(px / 0.05, 0.0, 1.0));
    vec3 opening = mix(mix(glass, frame, bars), trim * slat, blind);
    colour = mix(colour, frame, inside);
    colour = mix(colour, opening, pane);
    // Lyon's horizontal blind pelmets, painted and pierced above the glass.
    float pelmet=old*step(1.6,hw)*step(.27,house)*detail;
    float edge=hw-.125+.035*cos(du*37.0);
    float lace=smoothstep(-px,px,dv-edge)*inside;
    colour=mix(colour,trim*(.72+.11*cos(du*37.0)),pelmet*lace);

    // Wrought-iron guard in front of the tall windows.
    float rail = railed * step(0.0, dv) * step(dv, 0.97) * smoothstep(px, -px, abs(du) - extent.x - 0.05);
    float iron = max(smoothstep(px, -px, abs(dv - 0.93) - 0.03), smoothstep(px, -px, abs(dv - 0.09) - 0.025));
    float picket = smoothstep(px, -px, abs(fract(du / 0.13 + 0.5) - 0.5) * 0.13 - 0.014);
    picket = mix(picket, 0.24, clamp(px / 0.045, 0.0, 1.0));
    colour = mix(colour, ${lin(0x24262b)}, rail * max(iron, picket));

    float lit = step(fract(id * 31.7), 0.34);
    vec3 lamp = mix(${lin(0xffc98a)}, ${lin(0xb9cbe0)}, step(0.86, fract(id * 91.3)));
    glow = lamp * pane * (1.0 - bars) * lit * (1.0 - 0.85 * blind) * (0.55 + 0.45 * (1.0 - t)) * (1.0-pelmet*lace);
  }

  if (shop > 0.5 && foot > 0.0) {
    // Two bays to a shop: painted timber front, stall riser, fascia.
    float reach = bays > 1.5 ? pitch * 0.5 - 0.27 : ww * 0.5 + 0.5;
    float unit = facadeHash(vec2(floor(col * 0.5) + seed, 3.0));
    vec3 paint = unit < 0.16 ? ${lin(0x6f3029)} : unit < 0.32 ? ${lin(0x25473f)} : unit < 0.48 ? ${lin(0x26374a)} :
      unit < 0.64 ? ${lin(0x2c2d31)} : unit < 0.8 ? ${lin(0x7a4a26)} : ${lin(0xd8d0bd)};
    float height = shopTop - street;
    float body = facadeBox(vec2(du, foot - height * 0.5), vec2(reach + 0.07, height * 0.5));
    float glassTop = height - 0.62;
    float window = facadeBox(vec2(du, foot - (0.46 + glassTop) * 0.5), vec2(reach - 0.08, (glassTop - 0.46) * 0.5));
    float inShop = smoothstep(px, -px, body);
    float inGlass = smoothstep(px, -px, window);
    colour = mix(colour, paint, inShop);
    // Sign board on the fascia, moulding above it.
    float board = facadeBox(vec2(du, foot - height + 0.33), vec2(reach - 0.22, 0.17));
    colour = mix(colour, mix(paint, vec3(0.9, 0.86, 0.74), 0.82), inShop * smoothstep(px, -px, board) * step(0.5, fract(unit * 5.3)));
    colour = mix(colour, paint * 1.6 + 0.04, inShop * smoothstep(px, -px, abs(foot - height + 0.04) - 0.04));
    float t = clamp((foot - 0.46) / (glassTop - 0.46), 0.0, 1.0);
    vec3 glass = mix(${lin(0x1a232c)}, ${lin(0x55697a)}, 0.25 + 0.5 * t);
    glass = mix(glass, ${lin(0x9db8c9)}, 0.3 * smoothstep(0.0, 0.03, du / reach + t * 0.5 - 0.2) * smoothstep(0.33, 0.3, du / reach + t * 0.5 - 0.2));
    float post = smoothstep(px, -px, abs(du) - 0.035) * step(1.1, reach);
    post = max(post, smoothstep(px, -px, abs(foot - glassTop + 0.5) - 0.03) * step(2.9, height));
    colour = mix(colour, mix(glass, paint, post), inGlass);
    glow += ${lin(0xffe2b0)} * inGlass * (1.0 - post) * step(fract(unit * 13.7), 0.5) * (0.4 + 0.5 * (1.0 - t));
  }
}
`

function compile(shader) {
  shader.vertexShader = 'attribute vec2 photoUV;\nflat varying float facadeMode;\nflat varying float facadeRow;\n' +
    shader.vertexShader.replace('#include <uv_vertex>', '#include <uv_vertex>\nfacadeRow = photoUV.x; facadeMode = photoUV.y;')
  shader.fragmentShader = facadeShader + shader.fragmentShader
    .replace('#include <map_fragment>', '')
    .replace('#include <color_fragment>', `
      #include <color_fragment>
      int facadeIndex = int(facadeRow + 0.5);
      ivec2 facadeAt = ivec2((facadeIndex % 256) * 4, facadeIndex / 256);
      vec3 facadeGlow;
      if (facadeMode > .5) {
        measuredFront(vMapUv,texelFetch(map,facadeAt,0),texelFetch(map,facadeAt+ivec2(1,0),0),
          texelFetch(map,facadeAt+ivec2(2,0),0),texelFetch(map,facadeAt+ivec2(3,0),0),
          map,vViewPosition,diffuseColor.rgb,facadeGlow);
      } else facade(vMapUv, texelFetch(map, facadeAt, 0), texelFetch(map, facadeAt + ivec2(1, 0), 0),
        texelFetch(map, facadeAt + ivec2(2, 0), 0), texelFetch(map, facadeAt + ivec2(3, 0), 0),
        map, diffuseColor.rgb, facadeGlow);`)
    .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance *= facadeGlow;')
}

// The first four texels for each wall describe its regular grid. A pointer
// in the last one addresses the irregular bays and rows that follow.
export function ledger() {
  const rows = []
  const details = []
  let material
  return {
    get material() {
      if (!material) {
        const map = new T.DataTexture(new Float32Array(16), 4, 1, T.RGBAFormat, T.FloatType)
        material = new T.MeshLambertMaterial({ map, vertexColors: true, side: T.DoubleSide, flatShading: true,
          emissive: 0xffffff, emissiveIntensity: 0 })
        Object.assign(material.userData, { wall: true, local: true, survey: true })
        material.onBeforeCompile = compile
      }
      return material
    },
    add(values, axes=[]) {
      values[15]=details.length/4
      details.push(...axes)
      rows.push(values)
      return rows.length - 1
    },
    finish() {
      if (!material) return
      const start = rows.length*16
      const height = Math.ceil((start+details.length)/4096)
      const data = new Float32Array(4096 * height)
      rows.forEach((row, i) => {
        data.set(row,i*16)
        data[i*16+15]+=start/4
      })
      data.set(details,start)
      material.map.image = { data, width: 1024, height }
      material.map.needsUpdate = true
    }
  }
}

const jalousies = [0x8d7b68, 0xa7a08c, 0x7f8a80, 0xb5ab95]
const blinds = [0xd6d1c2, 0xcfc9b8, 0xdedbd2, 0xc4c7c8]

// Signed 5 cm displacement from the regular city survey. The same offsets
// position the shader, the stone door surround and the wrought iron balcony.
function offset(record,i) {
  const b=record.profile?.[i*2]??0
  return (b>=128?b-256:b)*.05
}
function bayAt(record,i) {
  return record.first+i*record.pitch+offset(record,i)
}
function sillAt(record,i) {
  return record.sill+i*record.storey+offset(record,record.n+i)
}

export function openingsFor(wall,record) {
  const {left,right,base,top}=wall
  const {n,m,ww,wh,pitch,storey,profile}=record
  if(!n)return []
  const house=(record.seed??Math.floor(Math.abs(left))%997)/997
  const data=[]
  for(let i=0;i<n;i++){
    const centre=bayAt(record,i)
    const measured=(profile?.[i*2+1]||0)*.05||ww
    // Rounding and a very irregular grid can otherwise split a window at
    // the edge of the wall or print the same pane across two grid cells.
    const limit=n>1 ? pitch-2*Math.abs(offset(record,i))-.12 : Infinity
    const size=Math.max(0,Math.min(measured,limit,2*(Math.min(centre,right-left-centre)-.10)))
    data.push(offset(record,i),size,record.era??0,house)
  }
  for(let j=0;j<m;j++) {
    const sill=sillAt(record,j)
    const measured=(profile?.[2*(n+j)+1]||0)*.05||wh
    const height=Math.max(.35,Math.min(measured,storey-.48-offset(record,n+j)))
    const low=base+sill-.04,high=base+sill+height+.07
    // The full opening must fit the actual masonry at every height. On
    // a gable, unsupported columns disappear rather than being sliced.
    const spans=wall.triangles ? supportedSpans(wall,low,high,.32) : null
    let a=0,b=0
    for(let i=0;i<Math.min(n,48);i++) {
      const u=left+bayAt(record,i), half=data[i*4+1]/2
      if(high<=top && low>=base && (!spans || spans.some(([l,r])=>u-half>=l && u+half<=r)))continue
      if(i<24)a+=2**i
      else b+=2**(i-24)
    }
    data.push(offset(record,n+j),height,a,b)
  }
  return data
}
// The record is in the frame of the wall. `street` is the pavement level
// and `fronts` tells whether the wall looks onto a street, where shops are.
export function dress(batch, sheet, points, wall, record, street, fronts) {
  const { left, base, dx, dz } = wall
  if (wall.row === undefined) {
    if(wall.bands)wall.entrances=entranceProfiles(wall,inBuilding)
    const seed = Math.abs(Math.round(left * 7 + base * 13 + wall.plane * 3)) % 997
    const trim = new T.Color(record.scan?.trim ?? (record.style === 1 ? jalousies : blinds)[seed % 4])
    const ground = record.ground >= 2 ? (fronts ? 2 : 1) : record.ground
    wall.row = sheet.add([record.pitch, record.first, record.storey, record.sill,
      record.ww, record.wh, record.n, wall.bands?.length??record.m, Math.max(0, street - base), ground, record.style, seed,
      trim.r, trim.g, trim.b, 0],wall.bands?bandTable(wall.bands,wall.right-left,new T.Color(record.scan.plinth)):openingsFor(wall,record))
  }
  function surface(face) {
    const uv = [], row = []
    for (const p of face) {
      uv.push(p[0] * dx + p[2] * dz - left, p[1] - base)
      row.push(wall.row, wall.bands?record.era+1:0)
    }
    batch.face(face[0], face[1], face[2], face[3] ?? null, record.tint, sheet.material, 1, 1, uv, row)
  }
  if(wall.entrances?.length) {
    entranceFaces(wall,points,surface,(a,b,c,d)=>batch.face(a,b,c,d,record.scan.trim))
  } else surface(points)
}

// Scenery tells the facades when a tile enters or leaves the scene, so that
// the night lighting reaches its material and forgets it afterwards.
export function retainPhotos(group) {
  const own = group.children.map(mesh => mesh.material).filter(material => material.userData?.survey)
  group.userData.facades = own
  walls.push(...own)
}

export function releasePhotos(group) {
  for (const material of group.userData.facades ?? []) walls.splice(walls.indexOf(material), 1)
}

export const photosPending = () => false
export const photosReady = () => Promise.resolve()

// Each design has four different bays and four storeys. Runtime UVs fit
// integer numbers of these modules to the measured extent of each wall.
export const walls=[]
export function facade(kind,variant=0) {
  const map=texture(512,512,ctx=>{
    const rect=(color,x,y,w,h)=>{ctx.fillStyle=color;ctx.fillRect(x,y,w,h)}
    function glazing(pane, x, y, width, height, index) {
      const reflection = ctx.createLinearGradient(x, y, x + width * 0.32, y + height)
      reflection.addColorStop(0, '#18232f')
      reflection.addColorStop(0.11, '#7692a5')
      reflection.addColorStop(0.43, pane)
      reflection.addColorStop(0.46, '#37444f')
      reflection.addColorStop(1, '#202732')
      rect(reflection, x, y, width, height)
      rect('#03091880', x, y, 4, height)
      rect('#050c1f87', x, y, width, 5)
      const blind = (index * 17 + variant * 7) % 11
      if (blind < 4) {
        const extent = Math.floor(height * (blind + 1) / 6)
        rect('#c2c0acbe', x + 3, y, width - 5, extent)
        for (let j = 3; j < extent; j += 4) rect('#29334052', x + 3, y + j, width - 5, 1)
      } else {
        for (let j = 0; j < 5; j++) {
          const left = index % 2 ? x + j * 2 + 5 : x + width - 6 - j * 2
          rect('#dce2dd37', left, y + 5, 1.5, height - 6)
        }
      }
      rect('#ffffff42', x + width - 3, y, 2, height)
    }
    const loft = kind === 'canut'
    const mullion = kind === 'renaissance'
    const modern = kind === 'glass' || kind === 'quays'
    const church = kind === 'church'
    const hall = kind === 'hall'
    rect(modern?'#b5ced7':'#fff7e6',0,0,512,512)
    for(let i=0;i<16;i++){
      const y=Math.floor(i/4)*128,x=i%4*128
      const pane=['#344759','#7991a0','#536275','#354457','#617483','#455967','#97a6a1'][(i*19+variant*3)%7]
      if(modern){
        glazing(pane, x + 4, y + 3, 120, 112, i)
        rect('#d0e5fa32',x+5,y+5,118,46)
        rect('#22344599',x+5,y+95,118,19)
        rect('#c2d6dc',x+67,y+3,3,111)
        if (kind === 'quays') {
          rect('#dae1e2', x, y, 128, 12)
          rect('#252f3c', x, y + 12, 128, 5)
          rect('#677687', x, y + 100, 128, 3)
          for (let j = 0; j < 5; j++) {
            rect('#ecede6', x + 7 + j * 7, y + 15, 3, 106)
          }
        }
        if(variant%2)rect('#19293f',x+2,y+2,4,125)
        continue
      }
      rect('#a98b7566',x,y,128,6)
      rect('#fffaed',x,y+6,128,4)
      if(church||hall){
        const radius=church?16:31
        rect('#d7bda0',x+6,y,6,128)
        rect('#fffdf3',x+12,y,5,128)
        for(const center of church?[x+44,x+84]:[x+64]){
          for(const [color,r] of [['#fffef2',radius+4],['#968472',radius+1],[church?'#3c5965':pane,radius-3]]){
            ctx.beginPath()
            ctx.arc(center,y+49,r,Math.PI,0)
            ctx.lineTo(center+r,y+106)
            ctx.lineTo(center-r,y+106)
            ctx.fillStyle=color
            ctx.fill()
          }
          rect('#dcc6a6',center-1,y+50-radius,3,56+radius)
          rect('#dcc6a6',center-radius,y+54,2*radius,3)
        }
        rect('#b49e81',x+18,y+107,94,5)
        continue
      }
      if (loft || mullion) {
        const half = loft ? 34 : 37
        const left = x + 64 - half
        const top = y + (loft ? 14 : 22)
        const height = loft ? 99 : 84
        rect('#af947d', left - 7, top - 4, half * 2 + 14, height + 12)
        rect('#f1e0c6', left - 7, top - 6, half * 2 + 14, height + 10)
        glazing(pane, left, top, half * 2, height, i)
        rect('#15273660', left, top, half * 2, 8)
        rect('#b4cced34', left + 3, top + 8, half * 2 - 6, 24)
        if (loft) {
          for (const offset of [22, 45]) rect('#f0e2c8', left + offset, top, 3, height)
          for (const offset of [25, 50, 75]) rect('#eee2cb', left, top + offset, 68, 3)
          rect('#353b3b', left - 4, top + 79, 76, 4)
          for (let n = 0; n < 8; n++) rect('#353b3b', left + n * 9, top + 82, 2, 18)
        } else {
          rect('#eed4ab', x + 60, top, 8, height)
          rect('#eed4ab', left, top + 28, half * 2, 7)
          rect('#bf986c', left - 9, top + height + 4, half * 2 + 18, 4)
        }
        rect('#fff6de', left - 9, top + height, half * 2 + 18, 4)
        continue
      }
      const half=[31,26,34,29][variant],left=x+64-half
      rect('#967c6570',left-6,y+21,half*2+15,96)
      rect('#fffdf1',left-5,y+17,half*2+10,96)
      glazing(pane, left, y + 22, half * 2, 87, i)
      rect('#d7e7ef30',left+2,y+24,half*2-4,19)
      rect('#f3e7d3',x+62,y+22,5,87)
      rect('#f3e7d3',left,y+46,half*2,4)
      if(variant!==2){
        for(const side of [-1,1]){
          const xx=side>0?x+70+half:left-25
          rect(['#7b8985','#536d73','#95816e','#855c50'][variant],xx,y+19,19,91)
          for(let j=25;j<108;j+=6)rect('#38313a57',xx,y+j,19,2)
        }
      }
      rect('#442c2355', left - 6, y + 115, half * 2 + 15, 5)
      rect('#faf1d8',left-7,y+109,half*2+14,6)
      if((i+variant)%3!==1){
        rect('#292b33',left-8,y+83,half*2+16,4)
        for(let j=-5;j<half*2+8;j+=8)rect('#292b33',left+j,y+86,2.6,25)
        rect('#292b33',left-8,y+110,half*2+16,3)
      }
    }
    // Uneven mineral render, baked once into each repeating facade.
    const image = ctx.getImageData(0, 0, 512, 512)
    let seed = 113 + variant
    for (let i = 0; i < image.data.length; i += 4) {
      seed = seed * 16807 % 2147483647
      const grit = (seed / 2147483647 - 0.5) * 18
      for (let channel = 0; channel < 3; channel++) image.data[i + channel] += grit
    }
    ctx.putImageData(image, 0, 0)
  })
  map.wrapS=map.wrapT=T.RepeatWrapping
  // Same grid at night: a share of the panes is lit from inside.
  const lit=texture(512,512,ctx=>{
    ctx.fillStyle='#000'
    ctx.fillRect(0,0,512,512)
    for(let i=0;i<16;i++){
      const y=Math.floor(i/4)*128,x=i%4*128
      const on=(i*7+variant*5+(kind==='glass'?3:0))%5
      if(on>1)continue
      const lamp = ctx.createLinearGradient(0, y + 16, 0, y + 114)
      const cool = (i + variant) % 5 === 0
      lamp.addColorStop(0, cool ? '#b7ccde' : on ? '#ffb265' : '#ffe5ae')
      lamp.addColorStop(0.36, cool ? '#94a6c1' : '#ffcc8a')
      lamp.addColorStop(1, cool ? '#3d495b' : '#8b5330')
      ctx.fillStyle = lamp
      ctx.globalAlpha = 0.53 + ((i * 3 + variant) % 5) * 0.11
      if (kind === 'canut' || kind === 'renaissance') {
        const loft = kind === 'canut'
        ctx.fillRect(x + 30, y + (loft ? 14 : 22), 68, loft ? 99 : 84)
        ctx.fillStyle = '#000'
        const bars = loft ? [52, 75] : [60]
        for (const u of bars) ctx.fillRect(x + u, y + 12, loft ? 3 : 8, 102)
        const rows = loft ? [39, 64, 89] : [50]
        for (const v of rows) ctx.fillRect(x + 30, y + v, 68, loft ? 3 : 7)
        continue
      }
      if (kind === 'glass' || kind === 'quays') {
        ctx.fillRect(x + 4, y + 6, 120, 108)
        ctx.fillStyle = '#000'
        ctx.fillRect(x + 67, y + 6, 4, 108)
        ctx.fillRect(x + 4, y + 94, 120, 20)
        if (kind === 'quays') ctx.fillRect(x + 4, y + 6, 40, 108)
      }
      else if(kind==='church'||kind==='hall')ctx.fillRect(x+34,y+36,60,68)
      else{
        const half=[31,26,34,29][variant]
        const left = x + 64 - half
        ctx.fillRect(left + 3, y + 25, half * 2 - 5, 84)
        ctx.globalAlpha = 1
        ctx.fillStyle = '#000'
        ctx.fillRect(x + 62, y + 22, 5, 87)
        ctx.fillRect(left, y + 46, half * 2, 4)
        if ((i + variant) % 3 !== 1) {
          ctx.fillRect(left, y + 83, half * 2, 4)
          for (let j = 3; j < half * 2; j += 8) ctx.fillRect(left + j, y + 86, 3, 24)
        }
        ctx.fillStyle = '#00000066'
        ctx.fillRect(left, y + 22, half * 2, (i % 4) * 8)
      }
    }
  })
  lit.wrapS=lit.wrapT=T.RepeatWrapping
  const mat=new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide,flatShading:true,emissive:0xffffff,emissiveMap:lit,emissiveIntensity:0})
  mat.userData.wall=true
  mat.userData.storey = kind === 'canut' ? 3.95 : undefined
  walls.push(mat)
  return mat
}

// A frame stores a signed 1-based reference to the first face in the
// plane. Negative faces share texture coordinates but cannot support trim.
// Rebuild fresh wall objects each time, as the survey mutates them.
export function wallPlan(points,indices) {
  const out=new Array(indices.length/3).fill(0)
  wallLayout(points,indices,null,out)
  return out
}

export function wallLayout(points,indices,plan,write) {
  const groups=new Map(), faces=[]
  const first=write && new Map()
  if(plan?.length!==indices.length/3)plan=null
  for(let i=0;i<indices.length;i+=3) {
    const index=i/3, code=plan?.[index]
    if(code===0)continue
    const a=points[indices[i]],b=points[indices[i+1]],c=points[indices[i+2]]
    let wall=code && faces[Math.abs(code)-1]
    let upright=code>0
    if(!wall){
      const abx=b[0]-a[0],aby=b[1]-a[1],abz=b[2]-a[2]
      const acx=c[0]-a[0],acy=c[1]-a[1],acz=c[2]-a[2]
      const nx=aby*acz-abz*acy,ny=abz*acx-abx*acz,nz=abx*acy-aby*acx
      const h=Math.hypot(nx,nz)
      if(Math.abs(ny)>=h*.38)continue
      // Canonical plane equation independent of face winding.
      const sign=(Math.abs(nx)>Math.abs(nz)?nx:nz)<0?-1:1
      const dx=nz/h*sign,dz=-nx/h*sign
      const plane=a[2]*dx-a[0]*dz
      const key=Math.round(dx*200)+'/'+Math.round(dz*200)+'/'+Math.round(plane*4)
      if(!groups.has(key)){
        groups.set(key,{dx,dz,plane,left:Infinity,right:-Infinity,base:Infinity,top:-Infinity})
        first?.set(groups.get(key),index+1)
      }
      wall=groups.get(key)
      // Quantisation can put inclined faces into the same group.
      if(!plan)upright=Math.abs(ny)<h*.012 && [a,b,c].every(p=>
        Math.abs(p[2]*wall.dx-p[0]*wall.dz-wall.plane)<.075)
      if(write)write[index]=first.get(wall)*(upright?1:-1)
    }
    if(upright){
      wall.triangles ??= []
      wall.triangles.push([a,b,c])
    } else wall.inclined=true
    for(const p of [a,b,c]){
      const u=p[0]*wall.dx+p[2]*wall.dz
      wall.left=Math.min(wall.left,u)
      wall.right=Math.max(wall.right,u)
      wall.base=Math.min(wall.base,p[1])
      wall.top=Math.max(wall.top,p[1])
    }
    faces[i/3]=wall
  }
  return {faces,groups}
}

export function clad(batch,a,b,c,wall,tint,material,modern, seed, church = false) {
  const {left,right,base,top,dx,dz}=wall
  const width=right-left,height=top-base
  if(width<1.22 || height<2.1)return batch.face(a,b,c,null,tint)
  const bays=Math.max(1,Math.round(width/(church?5.4:modern?2.45:2.8+seed%5*.18)))
  const floors=Math.max(1,Math.round(height / (material.userData.storey ?? (church ? 9.8 : modern ? 3.7 : 3.26))))
  const uv=[]
  for(const p of [a,b,c]){
    uv.push(((p[0]*dx+p[2]*dz-left)/width*bays+seed%4)/4,
      ((p[1]-base)/height*floors+(seed>>2)%4)/4)
  }
  batch.face(a, b, c, null, tint, material, 1, 1, uv)
}

// Shared gables often stand proud of the neighbouring roof. Copying a full
// storey of windows there makes the junction look like a hole in the roof.
// Check both sides along the wall, leaving free-standing street fronts alone.
export function partyWall({left,right,dx,dz,plane},base) {
  for(const t of [.5,.18,.82]) {
    const u=left+(right-left)*t
    for(const v of [plane-.45,plane+.45]) {
      if(!inBuilding(u*dx-v*dz,u*dz+v*dx,base+2,.025,.5))return false
    }
  }
  return true
}

// Street the wall looks onto, if any: where doors, plinths and shops belong.
export function frontage(wall) {
  if (wall.frontage !== undefined) return wall.frontage
  const {left,right,base,plane,dx,dz}=wall
  const mid=(left+right)/2
  const x=mid*dx-plane*dz
  const z=mid*dz+plane*dx
  const q=nearest(x,z,-1,17,-1,undefined,s=>!s.tunnel && Math.abs(s.dx*dx+s.dz*dz)>.62)
  wall.frontage=null
  if(!q||q.distance<q.segment.width+.38||Math.abs(q.y-base)>2.6)return null
  const at = road(q.s)
  const normal=(at.z-z)*dx-(at.x-x)*dz
  if(Math.abs(normal)<q.segment.width+.38)return null
  const side = Math.sign(normal)
  return wall.frontage={q,side,x,z}
}

const shade = (hex, gain, lift = 0) => {
  const channel = shift => Math.max(0, Math.min(255, Math.round((hex >> shift & 255) * gain + lift)))
  return channel(16) << 16 | channel(8) << 8 | channel(0)
}

// Physical cornices, balcony slabs and door surrounds on street-facing walls.
// A surveyed wall puts them on its real storeys and bays.
export function trim(batch, wall, seed, modern, material, record) {
  const {left,right,base,top,dx,dz}=wall
  const width=right-left,height=top-base
  if(wall.bands) {
    if(batch.decoration || batch.terrainMesh)dressElevation(batch,wall,frontage(wall))
    return
  }
  if(width<6 || width>75 || height<6 || height>44)return
  const front=frontage(wall)
  if(!front)return
  const {q,side,x,z}=front
  // At party walls the road may still be near enough in plan. A projection
  // into the house next door would stick out of its roof.
  for(const u of [-width*.39,0,width*.39]){
    if(inBuilding(x+dx*u-dz*.45*side,z+dz*u+dx*.45*side,base+2,.08,.45))return
  }
  const yaw=Math.atan2(dz,dx)
  function add(u,y,depth,w,h,d,c){
    batch.prop(x+dx*u-dz*depth*side,y,z+dz*u+dx*depth*side,w,h,d,c,yaw)
  }
  function supported(low,high) {
    return supportedSpans(wall,low,high,width-.12).some(([a, b]) => a <= left + .06 && b >= right - .06)
  }
  const stone=record?shade(record.tint,.93,22):0xddc7ac
  if (supported(top-1.6,top-.17)) {
    add(0,top-.31,.045,width-.18,.21,.32,modern?0x9caab1:stone)
  }
  const floors = record ? record.m : Math.round(height / (material.userData.storey ?? (modern ? 3.7 : 3.26)))
  const balcony = record
    ? record.style === 0 && record.m >= 3 && seed % 3 && base + sillAt(record,record.m>=4?1:0) - 0.13
    : !modern && !material.userData.storey && floors >= 4 && seed % 3 && base + height * 2 / floors
  if (balcony && supported(balcony-.1,balcony+.95)) {
    const y=balcony
    add(0,y,.27,width-.36,.19,.86,record?shade(record.tint,.95,18):0xe7d2b3)
    add(0,y+.87,.64,width-.4,.06,.06,0x39404a)
    for(let u=.35;u<width-.2;u+=.81)add(u-width/2,y+.46,.64,.04,.86,.04,0x39404a)
  }
  const bays=Math.max(2,Math.round(width/(modern?2.45:2.8+seed%5*.18)))
  let u=(seed%bays+.5)*width/bays-width/2
  if (record) {
    if (!record.n) return
    u = bayAt(record,seed%record.n) - width / 2
    if (Math.abs(u) > width / 2 - 1.2) return
  }
  if (!supported(q.y+.5,q.y+3.01)) return
  // A stone threshold and basement bridge the DEM cut along the kerb.
  add(0, q.y - 0.59, 0.025, width, 1.55, 0.095, record ? shade(record.tint, .74) : modern ? 0x7d848a : 0xb7a285)
  add(u, q.y - 0.48, 0.27, 2.15, 1.17, 0.57, 0xc4b295)
  add(u,q.y+1.49,.045,2.14,3.04,.16,record?shade(record.tint,.9,24):0xdac6a8)
  add(u,q.y+1.4,.15,1.77,2.81,.12,modern||record?.style>=2?0x243b4c:0x5c4439)
  add(u,q.y+2.42,.23,1.51,.49,.06,0x344653)
  add(u,q.y+1.09,.24,.055,2.18,.06,0xb38b5c)
}
