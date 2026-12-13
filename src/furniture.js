import * as T from 'three'
import { nearest,road,roadTiles } from './road.js'
import { ground } from './terrain.js'
import { texture } from './graphics.js'

function lettering(labels) {
  const map=texture(1024,1024,ctx=>{
    for(let i=0;i<labels.length;i++){
      const [text,color]=labels[i],x=(i%4)*256,y=Math.floor(i/4)*64
      ctx.fillStyle=color
      ctx.fillRect(x,y,256,64)
      ctx.fillStyle='#fffae5'
      ctx.font='bold 32px Barlow, sans-serif'
      ctx.textAlign='center'
      ctx.fillText(text,x+128,y+43,232)
    }
  })
  return new T.MeshBasicMaterial({map,side:T.FrontSide,vertexColors:true})
}

export function furniture(tile,batch) {
  const {prop,face}=batch
  const metal=0x445462, silver=0x939fa1,white=0xf2eee3,red=0xc93530,wood=0xb47642
  const labels=[],boards=[]
  function board(text,color,x,y,z,yaw,w,h){
    if(labels.length>=64)return
    labels.push([text,color])
    boards.push([x,y,z,yaw,w,h])
  }
  function lamp(x,y,z,yaw,side,h){
    prop(x,y+h/2-.16,z,.13,h+.35,.13,metal,yaw,'drum')
    prop(x,y+.43,z,.27,.9,.27,metal,yaw,'drum')
    const dx=Math.cos(yaw)*side,dz=Math.sin(yaw)*side
    prop(x-dx*.79,y+h,z-dz*.79,1.72,.1,.12,silver,yaw)
    prop(x-1.6*dx,y+h,z-1.6*dz,.91,.2,.39,metal,yaw)
    prop(x-1.6*dx,y+h-.115,z-1.6*dz,.72,.07,.29,0xffedb0,yaw)
    ;(batch.lamps??=[]).push(x-1.6*dx,y+h-.2,z-1.6*dz)
  }
  for(const q of roadTiles.get(tile.key)||[]) {
    if(!q.fast||q.tunnel)continue
    for(let s=Math.ceil(q.s/44)*44;s<q.s+q.len;s+=44){
      const p=road(s,q.width+.54)
      lamp(p.x,p.y,p.z,q.yaw,1,9.3)
      if(s%440===0){
        const center=road(s)
        prop(p.x,p.y+3.45,p.z,.23,7,.25,metal,q.yaw)
        prop(center.x,center.y+7,center.z,q.width*2+1,.25,.25,metal,q.yaw)
        board(q.name.replace('Boulevard ','').slice(0,22)+'  ↓','#1754a2',center.x,center.y+6.26,center.z,q.yaw,5.8,1.44)
      }
    }
  }
  for(const [kind,X,Z,extra,d] of tile.points) {
    let x=X/10,z=Z/10
    const base=ground(x,z)
    const p=nearest(x,z,-1,kind==='shop'?30:16,-1,undefined,q=>!q.tunnel && (!q.bridge||Math.abs(q.a.y-base)<3))
    const yaw=p?.yaw||0
    const side=p?.offset<0?-1:1
    const across=side*Math.cos(yaw),along=side*Math.sin(yaw)
    const edge=p?.segment.width||0
    let y=base
    if(kind==='crossing'){
      if(!p||p.distance>edge+1||p.segment.fast)continue
      const center=road(p.s)
      for(let o=-edge+.56;o<edge-.1;o+=.94) {
        prop(center.x+o*Math.cos(yaw),center.y+.043,center.z+o*Math.sin(yaw),.47,.018,2.95,white,yaw,'box',Math.atan(center.grade))
      }
      continue
    }
    if(kind==='shop'){
      if(!p||!extra||p.distance>24||p.distance<edge+.4)continue
      const b=road(p.s,side*(edge+1.6))
      const facing=yaw+side*Math.PI/2
      const index=Math.abs(X+Z)%4
      const c=[0x963c34,0x236b67,0x374458,0xaf7030][index]
      prop(b.x+across*.47,b.y+1.51,b.z+along*.47,.35,3.08,3.85,0x32424b,yaw)
      for(const t of [-1.85,-.45,.45,1.85])prop(b.x+across*.26+Math.sin(yaw)*t,b.y+1.38,b.z+along*.26-Math.cos(yaw)*t,.15,2.8,.11,c,yaw)
      prop(b.x,b.y+2.9,b.z,1.08,.17,3.8,c,yaw,'box',0,side*.21)
      for(let t=-1.7;t<1.9;t+=.44)prop(b.x+Math.sin(yaw)*t,b.y+2.994,b.z-Math.cos(yaw)*t,1.07,.03,.13,white,yaw,'box',0,side*.21)
      board(extra,['#963c34','#236b67','#374458','#af7030'][index],b.x-across*.21,b.y+2.62,b.z-along*.21,facing,3.78,.53)
      continue
    }
    if (kind==='wood' && p && p.distance<edge+2)continue
    if(p && p.distance<edge+.46) {
      if(kind==='tree'&&p.distance<edge-1.25)continue
      const b=road(p.s,side*(edge+.52))
      x=b.x;z=b.z;y=b.y+.1
      const junction=nearest(x,z,p.segment.id,10,-1,y)
      if(junction&&junction.distance<junction.segment.width) continue
    }
    const add=(o,h,l,w,v,depth,c,shape='box')=>prop(x+Math.cos(yaw)*o+Math.sin(yaw)*l,y+h,z+Math.sin(yaw)*o-Math.cos(yaw)*l,w,v,depth,c,yaw,shape)
    if(kind==='tree'||kind==='wood'){
      const h=Number(extra)||6+(Math.abs(X)%50)/10
      const diameter=Math.min(h*.78,Math.max(d||h*.56,2))
      const seed=Math.abs(X+Z)
      const tint=[0x70863d,0x597c47,0x567546,0x849747,0x547860][seed%5]
      add(0,h*.27-.35,0,.14+h*.023,h*.55+.85,.15+h*.024,0x77604e,'drum')
      add(0,h*.71,0,diameter,h*.59,diameter,tint,'crown')
      for(const s of [-1,1]) {
        prop(x+s*diameter*.11,y+h*.47,z,.12+h*.008,h*.29,.16,0x77604e,0,'drum',0,-s*.54)
        add(s*diameter*.29,h*(s>0?.59:.7),s*diameter*.12,diameter*.68,h*.39,diameter*.69,s>0?0x476637:0x8eaa4d,'crown')
      }
    } else if(kind==='street_lamp') lamp(x,y,z,yaw,side,6.6)
    else if(kind==='bench'){
      for(const s of [-.68,.68]){
        add(0,.22,s,.49,.5,.09,metal)
        add(side*.22,.68,s,.07,.58,.07,metal)
      }
      for(let i=0;i<4;i++)add(i*.14-.21,.48,0,.12,.064,1.9,wood)
      for(let i=0;i<2;i++)add(.215*side,.72+i*.16,0,.066,.12,1.9,wood)
    } else if(kind==='waste_basket'){
      add(0,.42,0,.48,.86,.48,metal,'drum')
      add(0,.86,0,.52,.06,.52,silver,'drum')
      add(0,.9,0,.36,.04,.36,0x25282b,'drum')
    } else if(kind==='bollard'||kind==='drinking_water'){
      add(0,.47,0,.15,.98,.15,metal,'drum')
      add(0,.87,0,.16,.13,.16,white,'drum')
    } else if(kind==='bicycle_parking'){
      for(const t of [-.6,0,.6]){
        for(const s of [-.34,.34])add(s,.4,t,.055,.8,.055,silver)
        add(0,.8,t,.74,.055,.055,silver)
      }
    } else if(kind==='bus_stop'||kind==='tram_stop'||kind==='subway_entrance'){
      add(0,1.35,0,.12,2.72,.12,metal)
      add(0,2.58,0,.56,.58,.15,red)
      board(kind==='subway_entrance'?'M':kind==='tram_stop'?'T':'BUS','#c62830',x, y+2.6,z+.09,yaw,.58,.42)
      if(kind!=='subway_entrance'){
        for(const t of [-1.4,1.4])add(side*.23,1.14,t,.09,2.3,.09,metal)
        add(0,2.3,0,1.35,.13,3.25,metal)
        add(side*.28,.51,0,.48,.14,2.65,silver)
        board(extra||'TCL','#ad2528',x-across*.7,y+2.22,z-along*.7,yaw+side*Math.PI/2,3.2,.36)
      }
    } else if(kind==='traffic_signals'){
      add(0,1.55,0,.105,3.3,.105,metal,'drum')
      add(0,2.87,0,.41,1.07,.3,0x202734)
      for(let i=0;i<3;i++) {
        add(0,3.22-i*.34,-.16,.245,.245,.1,[0x3b1719,0x3d2a14,0x143a22][i],'dome')
        add(0,3.37-i*.34,-.19,.33,.045,.23,metal)
        ;(batch.signals??=[]).push(x-Math.sin(yaw)*.24,y+3.22-i*.34,z+Math.cos(yaw)*.24)
      }
      ;(batch.signalKeys??=[]).push(X+','+Z)
    } else {
      add(0,1.15,0,.08,2.38,.08,silver,'drum')
      if(kind==='stop')add(0,2.25,.04,.69,.66,.08,white)
      if(kind==='stop') board('STOP','#bd2625',x-.09*Math.sin(yaw),y+2.26,z+.09*Math.cos(yaw),yaw,.65,.6)
      else if(kind==='give_way') {
        const a=t=>[x+t*Math.cos(yaw),2.6+y,z+t*Math.sin(yaw)]
        face(a(-.43),a(.43),[x,y+1.85,z],null,red)
      } else add(0,2.25,0,.71,.58,.09,0x2764a1)
    }
  }
  if(boards.length){
    const material=lettering(labels)
    material.userData.local=true
    boards.forEach(([x,y,z,yaw,w,h],i)=>{
      const p=(s,t)=>[x+w*s*Math.cos(yaw)/2,y+h*t/2,z+w*s*Math.sin(yaw)/2]
      // Opaque metal back, so reverse traffic never sees mirrored lettering.
      prop(x+.045*Math.sin(yaw),y,z-.045*Math.cos(yaw),w,h,.075,metal,yaw)
      const u=i%4/4,v=1-(Math.floor(i/4)+1)/16
      face(p(-1,-1),p(1,-1),p(1,1),p(-1,1),white,material,1,1,[u,v,u+.25,v,u+.25,v+.0625,u,v+.0625])
    })
  }
}
