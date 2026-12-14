import * as T from 'three'
import { texture } from './graphics.js'
import { backlight, litPane } from './window-light.js'

export const steel=0x45535b, glass=0x527485, chalk=0xe6e5dc, stone=0xd8c6a9
const names=['LYON PART-DIEU','LYON PERRACHE','G A L E R I E   B É R A U D I E R','G A L E R I E   V I L L E T T E',
  'ACCÈS AUX TRAINS','SNCF','HALL 2    ›','GARE  DE  SAINT  PAUL']
let labels,clock,historic,shell
const materials={}

function lettering(){
  const map=texture(1024,1024,ctx=>{
    ctx.fillStyle='#fff'
    ctx.textAlign='center'
    ctx.textBaseline='middle'
    names.forEach((s,i)=>{
      ctx.font=i===5?'italic 900 126px Arial':'bold 114px Arial'
      ctx.fillText(s,512,64+i*128+5,i===5?338:1000)
    })
  })
  return new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide,alphaTest:.4})
}

function dial(roman=false){
  const map=texture(256,256,c=>{
    c.translate(128,128)
    c.fillStyle=roman?'#685039':'#283244'
    c.beginPath(); c.arc(0,0,126,0,2*Math.PI); c.fill()
    c.fillStyle='#f6f1dc'
    c.beginPath(); c.arc(0,0,116,0,2*Math.PI); c.fill()
    c.fillStyle='#192439'
    for(let i=0;i<60;i++){
      if(i%5===0)c.fillRect(-4,-108,8,roman?9:22)
      else c.fillRect(-1,-108,2,9)
      c.rotate(Math.PI/30)
    }
    if(roman){
      c.font='bold 22px Georgia'
      c.textAlign='center'
      c.textBaseline='middle'
      for(const hour of ['XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI']){
        c.fillText(hour,0,-84)
        c.rotate(Math.PI/6)
      }
    }
    c.rotate(-Math.PI*.27)
    c.fillRect(-6,-62,12,70)
    c.rotate(Math.PI*.6)
    c.fillRect(-4,-85,8,93)
    c.fillStyle='#ac2f35'
    c.beginPath(); c.arc(0,0,7,0,2*Math.PI); c.fill()
  })
  return new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide,alphaTest:.4})
}

// One repeat is one bay. Structural ribs, lintels and mullions are solid at
// close range. The finer divisions of the glazing stay in three tiny maps.
function finish(kind){
  if(materials[kind])return materials[kind]
  // Use one layout for colour and emission. Expand the opaque mask by a
  // texel so filtering at the edges cannot light up the metalwork.
  function draw(c,mask){
    const stone=kind==='arcade'
    const pad=mask?1:0
    c.fillStyle=mask?'#000':stone?'#e7d4b8':'#354550'
    c.fillRect(0,0,256,256)
    if(stone){
      if(!mask){
        c.fillStyle='#b9a489'
        for(let y=0;y<256;y+=16)c.fillRect(0,y,256,1)
      }
      c.beginPath()
      c.moveTo(46+pad,244-pad)
      c.lineTo(46+pad,110)
      c.arc(128,110,82-pad,Math.PI,2*Math.PI)
      c.lineTo(210-pad,244-pad)
      c.closePath()
      if(!mask){
        c.lineWidth=18
        c.strokeStyle='#fff2dd'; c.stroke()
        c.lineWidth=7
        c.strokeStyle='#574736'; c.stroke()
      }
      c.clip()
    }
    if(mask){
      c.fillStyle='#fff'
      c.fillRect(1,1,254,254)
    }else{
      const panes=c.createLinearGradient(0,0,0,256)
      panes.addColorStop(0,stone?'#34383f':'#7994a2')
      panes.addColorStop(.5,stone?'#56584e':'#587583')
      panes.addColorStop(.54,stone?'#41494b':'#415762')
      panes.addColorStop(1,stone?'#273039':'#34414e')
      c.fillStyle=panes
      c.fillRect(0,0,256,256)
      c.fillStyle='rgba(232,246,255,.10)'
      c.beginPath();c.moveTo(0,85);c.lineTo(125,0);c.lineTo(220,0);c.lineTo(0,152);c.fill()
    }
    c.fillStyle=mask?'#000':stone?'#d1b894':'#303e44'
    for(let x=0;x<256;x+=kind==='roof'?32:64)c.fillRect(x-pad,0,(stone?6:4)+2*pad,256)
    for(let y=0;y<256;y+=kind==='roof'?64:128)c.fillRect(0,y-pad,256,(stone?7:4)+2*pad)
    if(stone){
      c.fillRect(0,108-pad,256,6+2*pad)
      for(let k=1;k<6;k++){
        c.save();c.translate(128,110);c.rotate(k*Math.PI/6)
        c.fillRect(-84,-2-pad,84,4+2*pad);c.restore()
      }
    }else if(kind==='panes'&&!mask){
      // The broken reflection of the illuminated concourse soffit and the
      // second edge of the extrusions distinguish glass from platform zinc.
      c.fillStyle='rgba(236,245,251,.22)'
      for(let x=0;x<256;x+=64)c.fillRect(x+4,0,2,256)
      c.fillStyle='rgba(255,235,195,.25)'
      for(let y=0;y<256;y+=128)for(let x=14;x<256;x+=64)c.fillRect(x,y+21,33,3)
    }
  }
  const map=texture(256,256,c=>draw(c,false))
  const mask=texture(256,256,c=>draw(c,true))
  mask.colorSpace=T.NoColorSpace
  map.wrapS=map.wrapT=mask.wrapS=mask.wrapT=T.RepeatWrapping
  const material=new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide})
  material.userData.wall=true
  // The glass strips high above the platforms receive less light than
  // the entrance walls. Solid zinc and fabric panels never call finish.
  return materials[kind]=backlight(material,mask,'hall',0,kind==='roof'?.38:1)
}

// All model dimensions are in the survey's local plan and IGN69 heights.
// Facades run from viewer-left to right, their positive depth points out.
export function stationKit(batch,far,x,z,degrees){
  const angle=degrees*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle)
  const point=([u,y,v])=>[x+c*u-s*v,y,z+s*u+c*v]
  const pane=anchor=>far?undefined:litPane(point(anchor),'hall')
  function solid(low,high,...points) {
    if(!batch.solid)return
    const ring=[]
    for(const [u,v] of points){
      const [X,,Z]=point([u,low,v])
      ring.push(10*X,10*Z)
    }
    batch.solid([ring],low,high)
  }
  function box(x,z,X,Z,low,high){
    solid(low,high,[x,z],[X,z],[X,Z],[x,Z])
  }
  function face(a,b,d,e,color,kind,n=1,m=1,uv){
    let mat
    if(!far){
      if(typeof kind==='string')mat=finish(kind)
      else if(kind)mat=kind
      else {
        shell??=new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide,flatShading:true})
        shell.userData.wall=true
        mat=shell
      }
    }
    batch.face(point(a),point(b),point(d),e?point(e):null, !far&&typeof kind==='string'?0xffffff:color,mat,n,m,uv)
  }
  function block(u,y,v,w,h,d,color,yaw=0,roll=0) {
    if(!far)batch.prop(...point([u,y,v]),w,h,d,color,angle+yaw,'box',0,roll)
  }
  function beam([u,y,v],[U,Y,V],h,d,color){
    const run=Math.hypot(U-u,V-v)
    block((u+U)/2,(y+Y)/2,(v+V)/2,Math.hypot(run,Y-y),h,d,color,
      Math.atan2(V-v,U-u),Math.atan2(Y-y,run))
  }
  function wall(x,z,X,Z){
    const width=Math.hypot(X-x,Z-z),a=(X-x)/width,b=(Z-z)/width
    const pt=(t,y,d=0)=>[x+a*t-b*d,y,z+b*t+a*d]
    const panel=(l,r,bottom,top,d,col,...rest)=>
      face(pt(l,bottom,d),pt(r,bottom,d),pt(r,top,d),pt(l,top,d),col,...rest)
    function trim(t,y,d,w,h,depth,tint){
      block(...pt(t,y,d),w,h,depth,tint,Math.atan2(b,a))
    }
    function label(i,t,y,w,h,d,tint=0xffffff){
      if(far)return
      const u=i===5?.32:0,v=1-(i+1)/8
      panel(t-w/2,t+w/2,y-h/2,y+h/2,d,tint,labels??=lettering(),1,1,
        [u,v,1-u,v,1-u,v+.125,u,v+.125])
    }
    function time(t,y,size,d,roman=false){
      if(!far)panel(t-size/2,t+size/2,y-size/2,y+size/2,d,0xffffff,
        roman?(historic??=dial(true)):(clock??=dial()))
    }
    function entry(t,y,w,d=.14){
      if(far)return
      panel(t-w/2,t+w/2,y,y+3.45,d,glass,'panes')
      for(const i of [-2,-1,0,1,2])trim(t+i*w/4,y+1.75,d+.05,.086,3.5,.1,steel)
      trim(t,y+3.63,d+.06,w+.25,.58,.21,0x263552)
      trim(t,y+1.36,d+.03,w,.089,.05,0xcacdd1)
      label(4,t,y+3.63,w*.74,.43,d+.18)
    }
    return {width,pt,panel,trim,label,time,entry}
  }
  // Two-sided hanging boards, alternating a station name and an exit.
  function boards(x,v,y,station){
    if(far)return
    const east=station===0
    const point=t=>east?[x+t,v]:[x,v+t]
    block(x,y,v,east?3.9:.19,.74,east?.19:3.9,0x243751)
    for(const side of [-1,1]){
      const [u,z]=point(1.43*side)
      block(u,y+.71,z,.058,.8,.058,steel)
      const w=wall(...point(-1.95*side),...point(1.95*side))
      w.label(station,1.95,y,3.54,.48,.108)
    }
  }
  return {far,face,block,beam,wall,solid,box,boards,pane}
}
