// The same indices as pigment() in facade_joinery.py. Use a short enamel
// and wood palette for consistent values in sun and rain.
const lacquer=[0,0xd4cbb9,0xc3a475,0x714338,0x97644c,0x743c41,0xa5533c,0xaf8054,
  0x303137,0x41474c,0x768fa4,0x3e5976,0x294e44,0x78907c,0x326063,0x798083]

// Metric facade patterns for the observed openings, from a single float
// table and a shared shader per block. No image sampler, baked shadows,
// unsafe reversed smoothsteps or procedural cut-outs in the wall mesh.
export const measuredShader = lin => /* glsl */`
flat varying float facadeMode;
float edgeMask(float d,float px) { return 1.0-smoothstep(-px,px,d); }
float mould(float p,float radius,float px) { return edgeMask(abs(p)-radius,px); }
float headDistance(vec2 p,vec2 size,float rise) {
  float arch = abs(p.x)/size.x;
  float top=1.-sqrt(max(0.,1.-arch*arch));
  return max(facadeBox(p,size),p.y-size.y+rise*top);
}
// The UVs are metres in the plane of the real wall. Recover the tangent
// frame from the projected triangle. A return inside a recessed opening
// stays on the correct side even when the face winding is reversed.
vec2 revealRay(vec2 p,vec3 eye){
  vec2 a=dFdx(p), b=dFdy(p);
  vec3 u=-dFdx(eye),v=-dFdy(eye);
  float s=sign(a.x*b.y-a.y*b.x);
  vec3 tx=(u*b.y-v*a.y)*s, ty=(v*a.x-u*b.x)*s;
  tx/=max(length(tx),1.e-10);
  ty/=max(length(ty),1.e-10);
  vec3 ray=normalize(eye);
  return vec2(dot(ray,tx),dot(ray,ty))/max(.26,abs(dot(ray,cross(tx,ty))));
}

vec3 paintedWood(int colour) {
  const vec3 paint[16]=vec3[16](${lacquer.map(lin).join(',')});
  return paint[colour];
}

vec3 panelDoor(vec3 paint,vec2 g,float w,float h,float top,float px,float classic,float nearView) {
  // A solid stile on the centre line of a double door, and two or
  // three recessed fields per leaf. All moulding widths are metric.
  float leaves=1.+step(1.48,w);
  float span=w/leaves;
  float x=g.x+span*.5*sign(-g.x)*(leaves-1.);
  float y=g.y+h*.5;
  float base=min(.31,top*.108),head=top-.105;
  float belt=clamp(.318*top,.55,1.04);
  float tier=step(3.21,top)*classic;
  float last=mix(head,head-.216*top,tier);
  float lo=y<belt?base:y<last?belt:last;
  float hi=y<belt?belt:y<last?last:head;
  vec2 p=vec2(x,y-(lo+hi)*.5);
  vec2 size=vec2(.5*span-min(.135,span*.133),max(.04,(hi-lo)*.5-.076));
  float d=facadeBox(p,size);
  float inner=facadeBox(p,size-vec2(.065));
  float relief=1.-.33*edgeMask(d,px)+.19*edgeMask(inner,px);
  float outer=facadeBox(p+vec2(.0,.017),size);
  relief+=.42*mould(outer-.012,.018,px)-.36*mould(d+.048,.018,px);
  relief+=.32*mould(inner+.028,.011,px)-.42*mould(y-belt+.057,.012,px);
  relief+=.24*mould(abs(x)-span*.5+.086,.015,px);
  relief-=.58*mould(g.x,.014,px)*(leaves-1.);
  vec3 c=paint*mix(.9,relief,nearView);
  vec3 brass=${lin(0xd0a25e)};
  float handle=g.x-mix(span*.39,.068,leaves-1.);
  vec2 key=vec2(handle,y-min(1.045,top*.57));
  float plate=facadeBox(key,vec2(.03,.126));
  float lever=facadeBox(key-vec2(.048,.038),vec2(.086,.016));
  float metal=max(edgeMask(plate,px),edgeMask(lever,px));
  c=mix(c,brass*(.64+.29*step(.029,key.y)),metal*nearView);
  c*=1.-.77*edgeMask(length(key+vec2(0.,.048))-.012,px);
  c=mix(c,brass*.42,mould(y-.122,.052,px)*step(1.84,w));
  return c;
}

vec3 shopDisplay(vec3 glass,vec3 frame,vec2 g,vec2 ray,float h,float px,float id) {
  // View dependent shelving at two depths behind a real display window.
  // Never look through a solid wall. Merge sub-pixel details at a distance.
  float y=g.y+.5*h;
  vec2 back=vec2(g.x,y)-ray*1.35;
  vec2 counter=vec2(g.x,y)-ray*.46;
  float light=step(.4,fract(id*27.43));
  vec3 shade=mix(${lin(0x665145)},${lin(0x465964)},step(.62,id));
  vec3 timber=mix(shade,frame,.53);
  float cell=floor((back.x+id)/.25);
  float slot=fract((back.x+id)/.25);
  float shelves=(back.y-.44)/.49;
  float product=facadeHash(vec2(cell,floor(shelves)+id));
  float row=fract(shelves);
  float height=.25+.60*product;
  float visible=step(.046,row)*step(row,height)*step(.096,slot)*step(slot,.87);
  float display=edgeMask(abs(back.y-1.42)-.98,px);
  vec3 c=shade*(.31+.46*light);
  vec3 stock=mix(${lin(0xa3704a)},${lin(0xbcbba7)},product);
  c=mix(c,stock*(.32+.34*light),visible*display);
  c=mix(c,timber,display*mould((row-.044)*.49,.029,px));
  float lamp=length(vec2((fract(back.x*.57+.5)-.5)*1.76,back.y-min(2.57,h*.77)));
  c+=vec3(.48,.33,.15)*light*edgeMask(lamp-.099,px);
  c=mix(c,timber*.61,edgeMask(counter.y-.63,px));
  c+=timber*.7*mould(counter.y-.61,.034,px);
  return mix(glass,c,.54);
}

int bayIndex(highp sampler2D tab,int root,vec4 band,float x) {
  int addr=root+int(band.y+.5);
  int lo=0,hi=int(band.z)-1;
  for(int n=0;n<8;n++) {
    if(lo>=hi)break;
    int m=(lo+hi)/2;
    if(x>surveyAt(tab,addr+2*m+1).x)lo=m+1;else hi=m;
  }
  return addr+2*lo;
}
float boxDistance(vec2 p,vec4 b){
  return max(abs(p.x-b.x)-b.z*.5,abs(p.y-b.y-b.w*.5)-b.w*.5);
}
void measuredFront(vec2 p,vec4 grid,vec4 size,vec4 meta,vec4 detail,highp sampler2D tab,
                   vec3 eye,inout vec3 colour,out vec3 glow) {
  glow=vec3(0.);
  float px=clamp(max(fwidth(p.x),fwidth(p.y)),.001,2.);
  float nearView=1.-smoothstep(.032,.16,px);
  float style=meta.z, era=facadeMode-1., seed=meta.w;
  float classic=step(style,1.5);
  float early=step(.5,era)*step(era,2.5);
  float moderne=step(2.5,style), curtainWall=step(3.5,style);
  float foot=p.y-meta.x;
  vec3 stone=detail.rgb;
  vec3 wall=colour;
  int root=int(detail.w+.5);
  vec4 base=surveyAt(tab,root);
  // A floor may contain a dozen narrow lights next to one shop. The two
  // monotone tables use the actual gap centres instead of a uniform grid.
  int lo=0, hi=int(size.w)-1;
  for(int n=0;n<7;n++) {
    if(lo>=hi)break;
    int m=(lo+hi)/2;
    if(p.y>surveyAt(tab,root+1+m).x)lo=m+1;else hi=m;
  }
  int row=lo;
  vec4 band=surveyAt(tab,root+1+row);
  int at=bayIndex(tab,root,band,p.x);
  vec4 box=surveyAt(tab,at);
  // A porte cochere or double-height shop can cross a neighbouring
  // floor's separator. Look on both sides only in the overlap region.
  float delta=boxDistance(p,box);
  if(delta>.001 && row>0){
    vec4 prev=surveyAt(tab,root+row);
    if(p.y-prev.x<2.8) {
      int other=bayIndex(tab,root,prev,p.x);
      vec4 b=surveyAt(tab,other);
      float d=boxDistance(p,b);
      if(d<min(delta,.25)){box=b;at=other;lo=row-1;delta=d;}
    }
  }
  if(delta>.001 && band.x-p.y<2.8 && row+1<int(size.w)){
    vec4 next=surveyAt(tab,root+2+row);
    int other=bayIndex(tab,root,next,p.x);
    vec4 b=surveyAt(tab,other);
    if(boxDistance(p,b)<min(delta,.25)){box=b;at=other;lo=row+1;}
  }
  float level=float(lo);
  vec4 opt=surveyAt(tab,at+1);
  int shape=int(opt.z+.5)>>8;
  int flags=int(opt.y+.5), depth=int(opt.z+.5)&255, kind=flags&3;
  int panel=int(opt.w+.5);
  int motif=(panel>>8)&255;
  float number=float(panel&255);
  float house=facadeHash(vec2(seed,14.7)),id=facadeHash(vec2(seed+number,level+seed*.041));
  float shadow=1.-.24*(1.-smoothstep(0.,2.2,foot));
  vec2 slope=revealRay(p,eye)*nearView;
  // The foot of a Lyon townhouse is generally stone (or a shop surround).
  // Break joints above each other every other course.
  float plinth=.67+.18*classic;
  float pedestal=edgeMask(foot-plinth,px)*(1.-curtainWall);
  colour=mix(wall,base.rgb,pedestal);
  float rust=classic*step(.23,house)*edgeMask(foot-min(4.0,grid.z+.33),px);
  float courseY=foot/.48;
  float joint=min(abs(fract(courseY+.5)-.5)*.48,
    abs(fract((p.x+.65*mod(floor(courseY),2.))/1.3+.5)-.5)*1.3);
  colour=mix(colour,mix(base.rgb,wall,.46),rust*.55);
  colour*=shadow*(1.-.17*rust*mould(joint,.011,px)*nearView);
  colour=mix(colour,stone*.91,mould(foot-plinth,.048,px)*nearView);
  // A shallow relief band shared by the windows on this storey.
  float course=p.y-band.w;
  float belt=classic*step(.25,house)*step(2.5,band.w-meta.x);
  colour=mix(colour,stone,belt*mould(course+.21,.066,px));
  colour*=1.-.22*belt*mould(course+.314,.045,px);
  colour*=1.-.09*nearView*edgeMask(min(p.x,base.w-p.x)-.13,px);
  // Bridges and cellar returns below a painted ground floor stay solid.
  if(box.w<.38 || box.z<.3 || foot<-.13)return;
  float door=kind==1?1.:0., shop=kind==2?1.:0.;
  float entry=max(door,shop);
  vec2 halfSize=box.zw*.5;
  vec2 q=p-box.xy-vec2(0.,halfSize.y);
  float w=box.z,h=box.w;
  float rise=min(float(shape&15)*.1,min(.53*w,.46*h));
  float arch=step(.02,rise);
  float d=headDistance(q,halfSize,rise);
  float raised=(shape&64)!=0?classic*(1.-arch):0.;
  float border=mix(.081+.072*classic,.15,entry)*(1.-curtainWall);
  float shadowD=headDistance(q+vec2(-.034,.09),halfSize,rise);
  float jamb=edgeMask(d-border,px);
  // Simple, crisp bands read as a carved surround at driving distances.
  colour*=1.-.29*nearView*edgeMask(shadowD-border-.008,px);
  colour=mix(colour,stone,jamb*(1.-curtainWall));
  colour*=1.-.18*mould(d-border+.034,.011,px)*nearView;
  float lintel=facadeBox(q-vec2(0.,halfSize.y+.136),vec2(halfSize.x+.202,.065));
  colour=mix(colour,stone*1.065,raised*edgeMask(lintel,px));
  float sill=facadeBox(q+vec2(0.,halfSize.y+.063),vec2(halfSize.x+.155,.069));
  colour*=1.-.28*edgeMask(sill-.065,px)*nearView*(1.-curtainWall);
  colour=mix(colour,stone*1.083,edgeMask(sill,px)*(1.-curtainWall));
  float keystone=facadeBox(q-vec2(0.,halfSize.y+.12),vec2(.11+.03*q.y,.123));
  colour=mix(colour,stone*1.095,arch*edgeMask(keystone,px));
  // Offset the glass along the view ray inside a fixed, opaque opening.
  float inset=(depth&15)>0 ? float(depth&15)*.05 : mix(.132,.066,moderne);
  if((depth&128)!=0)inset=.016;
  vec2 g=q-slope*inset;
  float gd=headDistance(g,halfSize,rise);
  float opening=edgeMask(d,px);
  float lip=max(d+.012,gd);
  float glazing=edgeMask(lip,px);
  float revealShade=.67+.17*step(-.02,q.x)-.26*step(halfSize.y-.14,q.y);
  colour=mix(colour,stone*revealShade,opening);
  if(lip>px)return;
  float t=clamp(g.y/h+.5,0.,1.);
  float horizontal=clamp(g.x/w+.5,0.,1.);
  float frameWidth=mix(.065,.046,moderne)+entry*.035;
  float pane=edgeMask(lip+frameWidth,px);
  vec3 frame=mix(${lin(0xf2eee3)},${lin(0x30363b)},max(moderne,step(.88,house)));
  vec3 joinery=house<.22?${lin(0x425856)}:house<.48?${lin(0x774632)}:
               house<.71?${lin(0x345169)}:${lin(0x533932)};
  if((motif&15)!=0)joinery=paintedWood(motif&15);
  frame=mix(frame,joinery,entry);
  float brightness=float((flags>>5)&3)/3.;
  if((flags&128)!=0)brightness=id*.62;
  float sash=moderne>.5?floor(w/1.04+.48):1.+step(.88,w)+step(2.28,w);
  if(shop>.5 && arch>.5 && h>3.9) sash=3.;
  if((motif&48)!=0)sash=float((motif>>4)&3);
  sash=max(1.,sash);
  float post=(fract(horizontal*sash+.5)-.5)*w/sash;
  float bars=mould(post,mix(.026,.054,early),px)*step(1.5,sash);
  float crossbar=mix(.69,.78,entry);
  if((motif&192)!=0)crossbar=(motif&192)==64?.5:(motif&192)==128?.673:.77;
  if(shop>.5 && h>3.9)crossbar=clamp(3.2/h,.46,.74);
  if(door>.5 && arch>.5 && h>3.25)crossbar=clamp(1.-(rise+.155)/h,.61,.834);
  bars=max(bars,mould((t-crossbar)*h,.032,px)*step(1.53,h)*(1.-curtainWall));
  bars=max(bars,mould((t-.35)*h,.019,px)*classic*step(1.8,h)*step(.48,house));
  if(entry>.5 && arch>.5 && h>3.9) {
    // Radial glazing bars in the fanlight, independent of the lower doors.
    float spring=halfSize.y-rise;
    if(g.y>spring){
      float fan=atan(g.y-spring,g.x)/3.14159265;
      float radius=length(vec2(g.x,g.y-spring));
      bars=mould((fract(fan*6.+.5)-.5)*.51*radius,.024,px);
      bars=max(bars,mould(radius-.37*rise,.023,px));
    }
    bars=max(bars,mould(g.y-spring,.045,px));
  }
  // Lighter sky and dark opposite cornices meet across the continuous
  // facade, while the curtain and interior move with a deeper parallax.
  vec3 glass=mix(${lin(0x1d2b37)},${lin(0x8197a6)},.16*id+.71*brightness+.13*curtainWall);
  float reflected=smoothstep(.43,.58,t+.17*clamp(slope.y,-1.,1.)+.05*fract(p.x*.095));
  glass=mix(glass,${lin(0xa6c0cd)},reflected*(.09+.19*curtainWall));
  glass*=.64+.42*t;
  float shine=fract(.38*p.x-.108*p.y+.05*slope.x);
  glass+=vec3(.039,.046,.054)*edgeMask(abs(shine-.31)-.043,px*.3)*nearView;
  if(shop>.5 && nearView>.01)
    glass=mix(glass,shopDisplay(glass,frame,g,slope,h,px,id),nearView);
  float clothUv=horizontal-.18*slope.x;
  float fold=abs(clothUv-.5)-(.27+.085*sin(t*3.1));
  float sheer=smoothstep(-.04,.04,fold)*step(.53,id)*(1.-entry)*(1.-moderne);
  glass=mix(glass,stone*(.41+.09*cos(g.x*34.)),.43*sheer*nearView);
  glass*=1.-nearView*(.36*mould(g.y-halfSize.y+.085,.054,px)+.16*mould(g.x+halfSize.x-.09,.055,px));
  float down=float((flags>>2)&7)/6.;
  float closed=smoothstep(-px,px,(t-1.+down)*h)*step(.02,down);
  float slats=.9+.1*step(.44,fract(g.y*10.0))*nearView;
  vec3 blind=mix(stone*.85,${lin(0x868783)},.33+.21*id);
  vec3 fill=mix(mix(glass,frame,bars),blind*slats,closed);
  // Shop and porte cochère panels, solid below a glazed transom.
  if(door>.5 && t<crossbar) {
    fill=panelDoor(joinery,g,w,h,h*crossbar,px,classic,nearView);
  } else if(shop>.5) {
    float wide=step(2.15,w);
    float below=edgeMask(t*h-min(.33,h*.126),px);
    float fascia=mould((t-crossbar)*h-.16,.19,px);
    float light=mould((t-crossbar)*h-.3,.019,px);
    fill=mix(fill,frame*(1.15+.46*light),max(below,fascia));
    float pull=facadeBox(g-vec2(w*.15,1.08-halfSize.y),vec2(.016,.265));
    fill=mix(fill,${lin(0xb9afa1)},wide*edgeMask(pull,px)*nearView);
  }
  colour=mix(colour,frame,glazing);
  colour=mix(colour,fill,pane);
  float pelmet=classic*step(.23,house)*(1.-entry)*mould(g.y-halfSize.y+.088,.062+.018*cos(38.*g.x),px);
  colour=mix(colour,blind*.77,pelmet*nearView*glazing);
  // Ironwork at windows opening to floor level. Keep the top rail crisp.
  float Juliet=step(2.3,box.y-meta.x)*step(1.79,h)*(1.-entry)*(1.-curtainWall)*max(classic,step(2.16,h));
  if((panel&65536)!=0 || (depth&112)>=48)Juliet=0.;
  float gy=g.y+halfSize.y;
  float vertical=mould((fract(g.x/.145+.5)-.5)*.145,.014,px)*step(.045,gy)*step(gy,.94);
  float iron=max(mould(gy-.93,.032,px),max(mould(gy-.095,.022,px),vertical));
  float rail=Juliet*iron*nearView;
  colour=mix(colour,${lin(0x24282e)},rail);
  float lit=step(fract(id*61.7),.34+.32*shop);
  vec3 lamp=mix(${lin(0xffc789)},${lin(0xbdd7e0)},step(.85,fract(id*47.81)));
  float clear=door>.5?step(crossbar,t):shop>.5?step(.13,t)*step(t,crossbar):1.;
  glow=lamp*lit*pane*(1.-bars)*(1.-rail)*(1.-.88*closed)*clear*(.9-.38*t);
}
`
