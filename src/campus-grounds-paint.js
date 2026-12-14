import { grounds } from './map/campus-grounds.js'

// Draw into the *existing* land-cover canvas in metre coordinates. No
// additional mesh, depth bias or draw call. This also covers the terrain
// triangles trimmed against roads, without painting over paths or kerbs.
function touches(g,x,z,span) {
  const c=Math.abs(Math.cos(g.yaw)), s=Math.abs(Math.sin(g.yaw))
  const dx=(c*g.w+s*g.l)/2+1, dz=(s*g.w+c*g.l)/2+1
  return x<=g.x+dx && x+span>=g.x-dx && z<=g.z+dz && z+span>=g.z-dz
}

export function campusResolution(x,z,span) {
  if(x>3990||z> -2300||x+span<2100||z+span< -3270)return 0
  let resolution=0
  for(const g of grounds)if(touches(g,x,z,span)) {
    if(g.kind!=='forecourt'&&g.kind!=='courtGarden')return 1024
    resolution=512
  }
  return resolution
}

// Align the raster to the playing lines rather than map north. The UV
// transform mirrors the canvas transform (Three flips V). Anchor to integer
// texels in a common frame so a line split across two tiles stays continuous.
export function campusFrame(ctx,x,z,span) {
  const angle=17.8*Math.PI/180, c=Math.cos(angle), s=Math.sin(angle)
  const res=ctx.canvas.width, scale=(res-4)/(span*(c+s))
  const u=(c*(x+span/2)-s*(z+span/2))*scale
  const v=(s*(x+span/2)+c*(z+span/2))*scale
  ctx.translate(res/2-Math.round(u),res/2-Math.round(v))
  ctx.scale(scale,scale)
  ctx.rotate(angle)
  return texture=>{
    texture.rotation=angle
    texture.center.set(.5,.5)
    texture.repeat.setScalar(span*scale/res)
    texture.offset.set((u-Math.round(u))/res,(Math.round(v)-v)/res)
    texture.anisotropy=4
  }
}

const pi=Math.PI
const white='#efeedd'

// The source garden polygons have been clipped on tile boundaries. The
// rotated raster needs a short bleed at a cut, or mip filtering samples
// unpainted texels in the neighbouring half of the same lawn.
export function bleedCampusEdges(c,rings,x,z,span) {
  c.strokeStyle=c.fillStyle
  c.lineWidth=2
  c.beginPath()
  for(const r of rings)for(let i=0,j=r.length-2;i<r.length;j=i,i+=2) {
    const u=r[i]/10,v=r[i+1]/10
    if((r[i]===r[j]&&(u===x||u===x+span))||(r[i+1]===r[j+1]&&(v===z||v===z+span))) {
      c.moveTo(u,v)
      c.lineTo(r[j]/10,r[j+1]/10)
    }
  }
  c.stroke()
}

function pitch(c,{kind,w,l,a,b,name}) {
  const line=(x,y,u,v)=>{
    c.beginPath()
    c.moveTo(x,y)
    c.lineTo(u,v)
    c.stroke()
  }
  const arc=(x,y,r,start=0,end=2*pi)=>{
    c.beginPath()
    c.arc(x,y,r,start,end)
    c.stroke()
  }
  const fill=(ink,x=-w/2,y=-l/2,width=w,length=l)=>{
    c.fillStyle=ink
    c.fillRect(x,y,width,length)
  }
  const both=draw=>{
    for(let i=0;i<2;i++) {
      c.save()
      if(i)c.rotate(pi)
      draw()
      c.restore()
    }
  }
  c.strokeStyle=white
  // Keep the main markings slightly over one texel wide at this scale.
  c.lineWidth=.302
  if(kind==='forecourt') {
    fill('#b6aea2')
    for(let i=0;i<8;i++)for(let j=0;j<5;j++) {
      fill(['#c4beb1','#cbc4b7','#c7c1b6'][(i*7+j*11)%3],-w/2+i*w/8+.05,-l/2+j*l/5+.05,w/8-.1,l/5-.1)
    }
    fill('#ad9074',-1.74,.26,3.48,3.48)
    return
  }
  if(kind==='courtGarden') {
    fill('#baa890')
    fill('#7c9259',-w/2+.24,-l/2+.24,w-.48,l-.48)
    return
  }
  if(kind==='track250'||kind==='track400') {
    // Inside edges inferred from the surveyed bends. Radius and separation
    // determine the lap distance, independent of the width of the runoff.
    const blue=kind==='track250', r=blue?23.6:39.8
    const d=((blue?250:400)-2*pi*r)/4
    const lanes=blue?4:6, step=1.22
    const oval=(radius,ink,width)=>{
      c.beginPath()
      c.arc(0,-d,radius,pi,2*pi)
      c.arc(0,d,radius,0,pi)
      c.closePath()
      if(ink) {
        c.fillStyle=ink
        c.fill()
      }
      if(width) {
        c.lineWidth=width
        c.stroke()
      }
    }
    if(!blue) {
      // The gorrhe stadium has a long, wider straight on the street side.
      fill('#bf9069',-w/2,-67.5,10,135)
      c.strokeStyle='#d5ad87'
      for(let i=0;i<=8;i++)line(-w/2+i*step,-67.5,-w/2+i*step,67.5)
    }
    for(let i=lanes;i>0;i--) {
      oval(r+i*step,blue?(i%2?'#7794b2':'#879fbb'):(i%2?'#c29872':'#c9a07c'))
    }
    c.strokeStyle=blue?'#cfd9dd':'#e0c3a0'
    for(let i=lanes;i>0;i--)oval(r+i*step,null,blue?.127:.1)
    c.strokeStyle=blue?'#ced8dc':'#8c8963'
    oval(r,blue?'#879659':'#c8a47f',blue?.23:.7)
    c.lineWidth=.21
    both(()=>{
      for(let i=0;i<lanes;i++) {
        const x=r+i*step
        line(x,-d,x+step,-d)
        line(x,d-i*2.7,x+step,d-i*2.7)
      }
    })
    return
  }
  if(kind==='longJump'||kind==='sprint'||kind==='javelin') {
    const jump=kind==='longJump', red=kind==='javelin'
    const v=l-(jump?20:0), n=jump?4:red?2:8
    fill(jump?'#dfc99d':red?'#bc7a67':'#889db8')
    const width=jump?5.1:red?5.4:w
    c.strokeStyle='#e2e4dd'
    for(let i=0;i<n;i++) {
      const x=-width/2+i*width/n
      if(!red)fill(i%2?'#899fbc':'#7a94b4',x,-v/2,width/n,v)
      if(!red||i>0)line(x,-v/2,x,v/2)
    }
    if(!red)line(width/2,-v/2,width/2,v/2)
    for(const y of [-v/2+3,v/2-3])line(-width/2,y,width/2,y)
    return
  }
  if(kind==='run'||kind==='shot') {
    fill('#b4b1a3')
    if(kind==='shot')for(let i=-7.5;i<10;i+=5)arc(3.55,i,.87)
    return
  }
  if(kind==='football'||kind==='dirt'||kind==='rugby'||kind==='gridiron') {
    if(kind!=='dirt' && kind!=='gridiron') {
      const light=name==='guillermet'
      fill(light?'#608855':kind==='rugby'?'#47755a':'#476f53')
      for(let i=0;i<16;i+=2)fill('#d1dfa413',-w/2,-l/2+i*l/16,w,l/16)
    }
    if(kind==='gridiron') {
      // Seasonal American football markings on the northern practice lawn.
      c.strokeStyle='#e3e3b985'
      c.strokeRect(-a/2,-b/2,a,b)
      for(let i=1;i<19;i++) {
        const y=-b/2+b*i/19
        if(i%2)line(-a/2,y,a/2,y)
        else for(const x of [-10,10])line(x-.5,y,x+.5,y)
      }
      return
    }
    if(kind==='rugby') {
      c.strokeStyle='#d4dfcb'
      c.lineWidth=.283
      c.strokeRect(-a/2,-l/2+2,a,l-4)
      line(-a/2,0,a/2,0)
      both(()=>{
        for(const y of [b/2,b/2-22])line(-a/2,y,a/2,y)
        c.setLineDash([4.5,4.7])
        for(const y of [10,b/2-5])line(-a/2,y,a/2,y)
        for(const u of [a/2-5,a/2-15])line(u,-b/2,u,b/2)
      })
      return
    }
    if(kind==='dirt')c.strokeStyle='#efdec369'
    c.strokeRect(-a/2,-b/2,a,b)
    line(-a/2,0,a/2,0)
    arc(0,0,9.15)
    arc(0,0,.19)
    both(()=>{
      c.strokeRect(-20.16,b/2-16.5,40.32,16.5)
      c.strokeRect(-9.16,b/2-5.5,18.32,5.5)
      arc(0,b/2-11,9.15,pi*1.206,pi*1.794)
      arc(0,b/2-11,.15)
      arc(a/2,b/2,1,pi,1.5*pi)
      arc(-a/2,b/2,1,1.5*pi,2*pi)
    })
    return
  }
  if(kind==='tennis'||kind==='beach') {
    const turf=kind==='tennis'
    fill(turf?'#708d78':'#dcc697')
    c.lineWidth=turf?.257:.28
    if(!turf)c.strokeStyle='#516a83'
    for(let i=0;i<a;i++) {
      const x=(i-(a-1)/2)*b
      if(turf) {
        fill('#527973',x-5.49,-11.89,10.98,23.78)
        c.strokeRect(x-5.49,-11.89,10.98,23.78)
        c.strokeRect(x-4.115,-11.89,8.23,23.78)
        c.strokeRect(x-4.115,-6.4,8.23,12.8)
        line(x,-6.4,x,6.4)
      } else c.strokeRect(x-4,-8,8,16)
    }
    return
  }
  if(kind==='basketball') {
    fill('#8b8981')
    fill('#647d8b',-a/2,-b/2,a,b)
    c.strokeRect(-a/2,-b/2,a,b)
    line(-a/2,0,a/2,0)
    arc(0,0,1.8)
    both(()=>{
      fill('#be7455',-2.45,b/2-5.8,4.9,5.8)
      c.strokeRect(-2.45,b/2-5.8,4.9,5.8)
      arc(0,b/2-5.8,1.8)
      arc(0,b/2-1.6,6.3,pi,2*pi)
      for(const x of [-6.3,6.3])line(x,b/2-1.6,x,b/2)
    })
    return
  }
  if(kind==='pelota') {
    fill('#9c9886')
    for(let i=0;i<4;i++)line(-w/2,-l/2+3+i*4,w/2,-l/2+3+i*4)
  } else if(kind==='allotment') {
    fill('#9c9b6b')
    for(let i=0;i<10;i++)for(const dz of [-2,1.9]) {
      const x=-w/2+.6+i*3.74
      fill('#8c6844',x,dz-1.38,2.95,2.66)
      for(let j=0;j<3;j++)fill((i+j)%3?'#71883e':'#8fa449',x+.21+j*.91,dz-1.17,.73,2.18)
    }
  } else fill('#deca9e')
}

export function paintCampus(ctx,x,z,span) {
  for(const g of grounds)if(touches(g,x,z,span)) {
    ctx.save()
    ctx.translate(g.x,g.z)
    ctx.rotate(g.yaw)
    pitch(ctx,g)
    ctx.restore()
  }
}
