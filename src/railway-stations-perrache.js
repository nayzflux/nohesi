// Lyon-Perrache. 19_GARE_PERRACHE.gml gives the 173.665 m track datum,
// 174.38 m platforms, the pavilion and its bays. Use the 2023 survey for
// the refurbished sheds and south entrance after removal of the rotunda.
import { chalk, steel, glass, stone } from './railway-stations-kit.js'

const zinc=0x9ca5ab,iron=0x536666,coping=0xeee4d0

function pavilion({wall,face,block,far,pane}) {
  const l=84.7,r=122.1,n=-41.75,s=-21.8,eaves=187.36
  const front=wall(r,n,l,n),back=wall(l,s,r,s)
  for(const w of [front,back,wall(l,n,l,s),wall(r,s,r,n)]) {
    const width=w.width,bays=width>30?5:3
    w.panel(0,width,172.5,174.66,0,0x958875)
    w.panel(0,width,174.66,184.4,0,stone,'arcade',bays)
    w.panel(0,width,184.4,eaves,0,stone)
    if(far)continue
    for(let i=0;i<=bays;i++) {
      const u=i*width/bays
      w.trim(u,180.22,.25,.68,11.44,.55,coping)
      w.trim(u,174.75,.31,.89,1.05,.69,stone)
      w.trim(u,185.8,.31,.95,.53,.73,0xd4c29f)
    }
    for(let i=0;i<2*bays;i++){
      const t=(i+.5)*width/(2*bays)
      w.trim(t,185.32,.08,1.54,.99,.14,iron)
      w.trim(t,185.32,.15,.058,.99,.065,coping)
      const light=pane(w.pt(t,185.32,.16))
      w.panel(t-.68,t-.032,184.9,185.74,.16,glass,light)
      w.panel(t+.032,t+.68,184.9,185.74,.16,glass,light)
    }
    w.trim(width/2,186.88,.18,width+.9,.64,.79,coping)
    w.trim(width/2,186.52,.35,width+.7,.15,.89,0xb6a98e)
    w.trim(width/2,184.4,.18,width+.7,.36,.63,coping)
  }
  const ridgeA=[94.55,191.84,-31.7],ridgeB=[112.3,191.84,-31.7]
  face([l,eaves,n],[r,eaves,n],ridgeB,ridgeA,zinc)
  face([l,eaves,s],[r,eaves,s],ridgeB,ridgeA,zinc)
  for(const [x,p] of [[l,ridgeA],[r,ridgeB]])face([x,eaves,n],[x,eaves,s],p,null,zinc)
  block(103.4,191.9,-31.7,18,.21,.33,iron)
  // The passenger link to the interchange approaches between the two
  // end bays. Keep lettering above the link and steps under the doors.
  front.label(1,18.7,184.87,13.2,1.25,.78,0xfffcf4)
  front.trim(18.7,184.89,.55,13.58,1.48,.37,steel)
  for(const pos of [3.74,33.66]){
    front.entry(pos,174.38,4)
    for(let i=0;i<4;i++)front.trim(pos,173.83-i*.18,.28+i*.27,4.6,1.1,.29,stone)
  }
  front.time(18.7,187.31,3.41,.96)
}

function wings({wall,face,block,beam,far}) {
  for(const [x,X,bays] of [[-.08,31.6,3],[175.32,218.9,4]]) {
    const step=(X-x)/bays
    const w=wall(X,-39.96,x,-39.96)
    w.panel(0,X-x,172,174.4,0,0xb09d82)
    w.panel(0,X-x,174.4,182.95,0,stone,'arcade',2*bays)
    w.trim(w.width/2,182.87,.14,w.width+.78,.38,.77,coping)
    for(let j=0;j<bays;j++){
      const l=x+j*step,r=l+step,mid=(l+r)*.5
      for(const v of [-39.96,-18.54]){
        face([l,182.95,v],[r,182.95,v],[mid,184.77,v],null,stone)
        if(!far)for(const edge of [l,r])beam([edge,182.96,v],[mid,184.78,v],.19,.25,coping)
      }
      for(const edge of [l,r])face([edge,182.95,-39.96],[edge,182.95,-18.54],
        [mid,184.77,-18.54],[mid,184.77,-39.96],zinc)
      block(mid,183.54,-40.06,2.4,.54,.11,iron)
    }
    for(const W of [wall(x,-39.96,x,-18.54),wall(X,-18.54,X,-39.96),wall(x,-18.54,X,-18.54)])
      W.panel(0,W.width,172.35,182.95,0,stone,'arcade',Math.round(W.width/5.4))
  }
  for(const [x,X] of [[31.6,84.7],[122.1,175.32]]) {
    const w=wall(X,-38.7,x,-38.7),d=(X-x)/10
    w.panel(0,w.width,172.2,174.42,0,0x938878)
    w.panel(0,w.width,174.42,179.1,0,glass,'panes',10)
    w.trim(w.width/2,178.97,.05,w.width,.29,.8,iron)
    for(let j=0;j<=10;j++)w.trim(j*d,176.33,.16,.29,5.56,.33,coping)
    face([x,179.1,-38.7],[X,179.1,-38.7],[X,179.56,-29.4],[x,179.56,-29.4],glass,'roof',10)
    for(const W of [wall(X,-29.4,x,-29.4),wall(x,-18.54,X,-18.54)])
      W.panel(0,W.width,173.3,183.52,0,stone,'arcade',10)
    for(const v of [-18.54,-29.4])face([x,183.52,v],[X,183.52,v],[X,184.34,-24.3],[x,184.34,-24.3],zinc)
    for(const u of [x,X])face([u,183.52,-29.4],[u,183.52,-18.54],[u,184.34,-24.3],null,stone)
    for(const t of [2.5*d,7.5*d]){
      w.entry(t,174.42,4.35,.32)
      for(let j=0;j<4;j++)w.trim(t,173.87-j*.18,.49+j*.3,4.86,1.1,.31,stone)
    }
  }
}

function shed({face,beam,block,far},x,X,l,r,eaves,ridge,n){
  const peak=(l+r)*.5
  const at=v=>eaves+(ridge-eaves)*(1-Math.abs(2*(v-l)/(r-l)-1))
  for(const side of [l,r]){
    const middle=(peak+side)*.5
    face([x,eaves,side],[X,eaves,side],[X,at(middle),middle],[x,at(middle),middle],0xc1c4c0)
    face([x,at(middle),middle],[X,at(middle),middle],[X,ridge,peak],[x,ridge,peak],0x758790,'roof',n)
    face([x,eaves,side],[X,eaves,side],[X,eaves-.45,side],[x,eaves-.45,side],iron)
  }
  // Open ends below the high metal truss. The district mesh originally
  // sealed every track at either end of each pitched roof.
  for(const u of [x,X]){
    face([u,eaves,l],[u,eaves,r],[u,ridge,peak],null,glass,'roof',5,1,[0,0,5,0,2.5,1])
    if(far)continue
    for(let j=1;j<16;j++){
      const v=l+j*(r-l)/16
      block(u,(at(v)+eaves)*.5,v,.41,at(v)-eaves,.12,iron)
    }
    for(const v of [l,r])beam([u,eaves,v],[u,ridge,peak],.36,.52,chalk)
  }
  if(far)return
  block((x+X)/2,ridge+.08,peak,X-x+.56,.24,.42,iron)
  for(let i=0;i<=n;i++) {
    const u=x+i*(X-x)/n
    block(u,eaves-.2,peak,.28,.45,r-l+.5,iron)
    for(const v of [l,r]){
      beam([u,eaves+.06,v],[u,ridge+.06,peak],.17,.23,iron)
      beam([u,eaves-.35,peak],[u,at((peak+v)*.5),(peak+v)*.5],.14,.16,iron)
    }
    block(u,(eaves+ridge)/2,peak,.22,ridge-eaves,.16,iron)
    for(const v of [l,r])block(u,(eaves+172.4)/2,v,.37,eaves-172.4,.36,iron)
  }
}

function south({wall,face,block,far}){
  // The glass walkway crosses on top of the second hall. Its rear stair
  // abuts the high retaining face of the Rue Dugas-Montbel, not the road.
  for(const z of [18.5,41.4]){
    face([98.6,180.1,z],[108.1,180.1,z],[108.1,184.21,z],[98.6,184.21,z],glass,'panes',2)
  }
  for(const x of [98.6,108.1]){
    face([x,180.1,18.5],[x,180.1,57.8],[x,184.21,57.8],[x,184.21,18.5],glass,'panes',10)
  }
  for(const y of [180.1,184.21])face([98.6,y,18.5],[108.1,y,18.5],[108.1,y,57.8],[98.6,y,57.8],zinc)
  const front=wall(95.6,57.9,111.1,57.9)
  front.panel(0,15.5,166.4,185.6,0,glass,'panes',3,4)
  wall(111.1,53.35,95.6,53.35).panel(0,15.5,166.4,185.6,0,glass,'panes',3,4)
  for(const x of [95.6,111.1]){
    face([x,166.4,53.35],[x,166.4,57.9],[x,185.6,57.9],[x,185.6,53.35],glass,'panes',1,4)
  }
  face([95.6,185.6,53.35],[111.1,185.6,53.35],[111.1,185.6,57.9],[95.6,185.6,57.9],zinc)
  for(const [x,X,top,z] of [[-1.6,95.6,176.7,55.55],[111.1,199.63,173.42,57.43]]){
    const w=wall(x,z,X,z)
    const n=Math.round(w.width/5)
    w.panel(0,w.width,165.97,170.4,0,0xa09282)
    w.panel(0,w.width,170.4,top,0,glass,'panes',n)
    face([x,top,53.45],[X,top,53.45],[X,top,z+.41],[x,top,z+.41],glass,'roof',n)
    for(const v of [53.45,z+.3])block((x+X)/2,top,v,X-x,.26,.17,iron)
    if(!far)for(let i=0;i<=n;i++)w.trim(i*w.width/n,(top+166.6)/2,.18,.27,top-166.6,.33,iron)
  }
  if(far)return
  for(let i=0;i<=6;i++)front.trim(i*15.5/6,176.4,.19,.22,18.75,.31,0xb27755)
  for(const y of [171.4,174.83,180,185.5])front.trim(7.75,y,.22,16.2,.39,.45,iron)
  front.trim(7.75,178.39,.42,15.92,1.94,.37,0x293449)
  front.label(1,7.75,178.39,14.4,1.49,.62)
  front.entry(7.75,167.52,4.76,.4)
}

export function perrache(kit){
  kit.box(-.08,-39.96,218.9,-18.54,172,182.95)
  kit.box(84.7,-41.75,122.1,-21.8,172.5,191.84)
  kit.box(95.6,53.35,111.1,57.9,166.4,185.6)
  kit.box(-1.6,53.45,95.6,55.55,165.97,176.7)
  kit.box(111.1,53.45,199.63,57.43,165.97,173.42)
  kit.box(98.6,18.5,108.1,57.8,180.1,184.21)
  pavilion(kit)
  wings(kit)
  shed(kit,0,206.55,-18.54,18.45,185.3,194.44,20)
  shed(kit,.12,98.6,18.56,40.3,182.71,187.33,10)
  shed(kit,108.1,206.55,18.56,40.3,182.71,187.33,10)
  south(kit)
  if(kit.far)return
  const {block,boards}=kit
  for(const [z,d] of [[-2.1,5.24],[11.2,4.64],[25.4,5.75],[38.8,4.26]]){
    block(103.3,173.54,z,206.4,1.65,d,0xaea798)
    for(const sign of [-1,1])block(103.3,174.38,z+sign*(d/2-.34),206.3,.04,.16,0xffe6a1)
    for(const x of [19.9,65.1,138.6,184]){
      boards(x,z,178.1,1)
      for(const s of [-1,1]){
        const v=z+s*1.43
        const top=z>18?187.33-Math.abs(v-29.43)*.425:194.44-Math.abs(v+.045)*.494
        block(x,(top+179)/2,v,.055,top-178.94,.055,iron)
      }
      // Opposed waiting benches share a timber back on the island.
      block(x+4.3,174.84,z,3.86,.13,1.04,0xa17653)
      block(x+4.3,175.14,z,3.86,.56,.11,0x956644)
      for(const s of [-1,1])block(x+4.3+s*1.48,174.58,z,.21,.45,.8,iron)
    }
  }
}
