// Métropole road surface families and OSM footway surfacing. One repeat
// spans 3 m in world space so there are no tile borders or UV restarts at
// a junction. Worn rounded stones, dressed setts and sawn pavers have
// different joints, colours, proportions and weathering.
import * as T from 'three'
import { texture } from './graphics.js'

export const stoneSpan=3
function surface(kind){
  const round=kind==='cobble',cut=kind==='pavers'
  const map=texture(512,512,(ctx,w,h)=>{
    let state=2014237
    const random=()=>((state=Math.imul(state,1664525)+1013904223>>>0)>>>8)/16777216
    const rows=round?16:cut?9:19,cols=round?25:cut?6:15
    ctx.fillStyle=round?'#797168':cut?'#9c9284':'#665f58'
    ctx.fillRect(0,0,w,h)
    // Periodic metre-scaled bond with individually chipped corners.
    for(let j=0;j<rows;j++){
      const n=cols+(round?Math.floor(random()*4)-2:0)
      const phase=((j%2)*.5+(cut?0:random()*.23))/n
      let left=phase
      for(let i=0;i<n;i++){
        const right=phase+(i+1+(i===n-1||cut?0:(random()-.5)*.24))/n
        const x=left*w,y=j*h/rows,W=(right-left)*w,H=h/rows
        const r=(round?.39+random()*.11:cut?.032:.09+random()*.11)*Math.min(W,H)
        const tint=(cut?196:round?157:147)+(random()-.5)*(cut?18:round?78:39)
        const warm=(random()-.2)*(cut?5:21)
        const body='rgb('+Math.round(tint+warm)+','+Math.round(tint)+','+Math.round(tint-warm-5)+')'
        for(const shift of [0,-w]){
          if(x+shift+W<0)continue
          ctx.beginPath()
          const rim=round?.55:cut?.61:.84
          ctx.roundRect(x+shift+rim,y+rim,W-2*rim,H-2*rim,r)
          ctx.fillStyle=body
          ctx.fill()
          ctx.strokeStyle='rgba(28,27,24,0.2)'
          ctx.lineWidth=.85
          ctx.stroke()
          ctx.beginPath()
          ctx.moveTo(x+shift+1.5,y+H*.55)
          ctx.quadraticCurveTo(x+shift+1,y+1.2,x+shift+r+1,y+1.3)
          ctx.lineTo(x+shift+W*.74,y+1.3)
          ctx.strokeStyle='rgba(255,244,218,.32)'
          ctx.lineWidth=1.1
          ctx.stroke()
        }
        left=right
      }
    }
    const pixels=ctx.getImageData(0,0,w,h)
    for(let i=0;i<pixels.data.length;i+=4){
      const noise=(random()-.5)*(cut?8:18)
      for(let j=0;j<3;j++)pixels.data[i+j]+=noise
    }
    ctx.putImageData(pixels,0,0)
  })
  map.wrapS=map.wrapT=T.RepeatWrapping
  const material=new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide})
  material.name='Lyon/'+kind
  return material
}

// Keep the order append-only. The first six entries of the street pack
// palette already have assigned IDs.
export const dressed=surface('sett'),pebbles=surface('cobble'),pavers=surface('pavers')
export const pavingMaterial=kind=>kind==='sett'?dressed:kind==='cobble'?pebbles:kind==='pavers'?pavers:null
