import { dressed, pebbles, pavers } from './setts.js'
import { stitch } from './breaklines.js'
import { unzlibSync } from 'fflate'
import { lamp } from './structures.js'
import { decal } from './map-mesh.js'
import { paint } from './markings.js'

// Fixed-point millimetres, including the cut cells used by ground queries.
// Keep road paint, slabs and tunnel lighting in their normal material batches.
const shapes = ['box', 'drum']
const mm = x => Math.round(x * 1000)
const materials = (road, slabs) => [undefined, road, slabs, decal, lamp, paint, dressed, pebbles, pavers]
const magic = 0x52525331

export function recordStreets(tile, draw) {
  const {edges,cells}=tile.borders.creases??{}
  const words = [magic, tile.key, tile.borders.size-(cells?.size??0)+(edges?1:0)]
  const {h,openings,stride}=tile.tin
  words.push(stride,h.length,openings?.size??0)
  let prev=0
  for(const height of h){
    const y=mm(height)
    words.push(y-prev)
    prev=y
  }
  if(openings) for(const [k,y] of openings)words.push(k,mm(y))
  const point = p => words.push(mm(p[0]), mm(p[1]), mm(p[2]))
  if(edges){
    words.push(-1,edges.length)
    for(const word of edges)words.push(word)
  }
  for (const [k, tris] of tile.borders) {
    if(cells?.has(k))continue
    words.push(k, tris.length)
    for (const p of tris) point(p)
  }
  const road = {}, slabs = {}, palette = materials(road, slabs)
  const batch = {
    slabs,
    face(a,b,c,d,tint,material,u=1,v=1,uv) {
      const id = palette.indexOf(material)
      if (id < 0) throw Error('Unknown road material')
      words.push(d ? 4 : 3, tint, id)
      point(a)
      point(b)
      point(c)
      if (d) point(d)
      if (id === 1 || id === 2 || id >= 5) {
        const tex = uv ?? [0,0,u,0,u,v,0,v]
        for (let i=0; i<(d ? 8 : 6); i++) words.push(Math.round(tex[i]*100000))
      }
    },
    prop(x,y,z,w,h,d,tint,yaw=0,shape='box',pitch=0,roll=0) {
      const id = shapes.indexOf(shape)
      if (id < 0) throw Error('Unknown prop ' + shape)
      words.push(1,mm(x),mm(y),mm(z),mm(w),mm(h),mm(d),tint,id,
        Math.round(yaw*1e5),Math.round(pitch*1e5),Math.round(roll*1e5))
    }
  }
  draw(tile, batch, road)
  if (batch.tubes) words.push(2, batch.tubes.length, ...batch.tubes.map(mm))
  for (const w of words) if ((w|0) !== w) throw Error('Invalid street value ' + w)
  return new Uint8Array(Int32Array.from(words).buffer)
}

export function unpackStreets(bytes, key) {
  const data = unzlibSync(bytes)
  const words = new Int32Array(data.buffer, data.byteOffset, data.byteLength / 4)
  if (words[0] !== magic || words[1] !== key || words.byteLength !== data.byteLength) throw Error('Invalid street tile')
  let i = 6, y = 0
  const stride=words[3], size=words[4], nOpen=words[5]
  if (stride!==2 || size!==121*121 || words.length<i+size+nOpen*2)throw Error('Invalid terrain')
  const h=new Float32Array(size)
  for(let k=0;k<size;k++)h[k]=(y+=words[i++])/1000
  const openings=new Map()
  for(let k=0;k<nOpen;k++)openings.set(words[i++],words[i++]/1000)
  const point = () => [words[i++]/1000,words[i++]/1000,words[i++]/1000]
  const borders = new Map()
  let edges
  for (let j=0; j<words[2]; j++) {
    const k=words[i++], n=words[i++]
    if(k===-1){
      if(edges||n<=0||n%2||i+n>words.length)throw Error('Invalid terrain edges')
      edges=words.slice(i,i+n)
      i+=n
      continue
    }
    if (n<0 || n%3 || i+n*3>words.length) throw Error('Invalid terrain cut')
    borders.set(k,Array.from({length:n}, point))
  }
  if(edges)stitch(key,h,borders,edges)
  const start = i
  function* replay(batch, road) {
    i = start
    const palette = materials(road, batch.slabs)
    let pieces = 0
    while (i<words.length) {
      const op = words[i++]
      if (op === 1) {
        const p=point(), size=point(), tint=words[i++], shape=shapes[words[i++]]
        batch.prop(...p,...size,tint,words[i++]/1e5,shape,words[i++]/1e5,words[i++]/1e5)
      } else if (op === 2) {
        const n = words[i++]
        batch.tubes = Array.from(words.subarray(i,i+n), x=>x/1000)
        i += n
      } else if (op === 3 || op === 4) {
        const tint=words[i++], id=words[i++]
        const a=point(), b=point(), c=point(), d=op===4 ? point() : null
        const uv=id===1 || id===2 || id>=5 ? Array.from({length:op*2},()=>words[i++]/1e5) : undefined
        batch.face(a,b,c,d,tint,palette[id],1,1,uv)
      } else throw Error('Unknown street primitive')
      if (++pieces%1024===0) yield
    }
  }
  return { borders, replay, tin:{stride,h,openings} }
}
