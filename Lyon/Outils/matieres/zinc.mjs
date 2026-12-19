// Periodic technical material. Output is a stream of four raw maps, no file access.
// 640 mm sheet, nominal grain pitch 10 mm, one texel every 312.5 micrometres.
// Geometry and optical responses are artist parameters, not a local field survey.
import { stdout } from 'node:process';

const size = 2048, count = size * size, grains = 64;
const pixels = Buffer.alloc(count*16);
const rgb = pixels.subarray(0,3*count);
const rough = pixels.subarray(3*count,4*count);
const dxMap = pixels.subarray(4*count,10*count);
const glMap = pixels.subarray(10*count);
const height = new Float32Array(count);
const clamp = (x,lo=0,hi=1) => Math.min(hi,Math.max(lo,x));
const wrap = (i,n) => ((i%n)+n)%n;
const mix = (a,b,t) => a+(b-a)*t;
const ease = t => t*t*(3-2*t);
function hash(i,j,k) {
  let h = Math.imul(i,0x4bc5d53d) ^ Math.imul(j,0x5b8264e7) ^ Math.imul(k,0x62552d39);
  h = Math.imul(h^(h>>>16),0x7feb352d);
  h = Math.imul(h^(h>>>15),0x846ca68b);
  return ((h^(h>>>16))>>>0)/4294967296;
}
function noise(x,y,nx,ny,s){
  x*=nx; y*=ny;
  const i=Math.floor(x), j=Math.floor(y), u=ease(x-i), v=ease(y-j);
  const a=wrap(i,nx), b=wrap(j,ny), c=(a+1)%nx, d=(b+1)%ny;
  return 2*mix(mix(hash(a,b,s),hash(c,b,s),u),mix(hash(a,d,s),hash(c,d,s),u),v)-1;
}
const entries = [];
for(let iy=0;iy<grains;iy++) for(let ix=0;ix<grains;ix++){
  const rand = n => hash(ix,iy,n+510);
  const a = rand(12)*2*Math.PI;
  entries.push({x:.04+.92*rand(1),y:.04+.92*rand(2),
    c:Math.cos(a),s:Math.sin(a),bias:.89+.22*rand(5),
    tint:rand(3)*2-1, haze:rand(4)*2-1, relief:rand(6)*2-1, growth:20+rand(7)*18});
}
for(let j=0;j<size;j++) for(let i=0;i<size;i++){
  const x=(i+.5)/size, y=(j+.5)/size, idx=j*size+i;
  const broad=noise(x,y,5,5,11)*.68+noise(x,y,17,17,12)*.32;
  const oxide=ease(clamp((broad*.78+noise(x,y,37,29,53)*.29+noise(x,y,122,144,16)*.16+.1)*1.25));
  const streak=noise(x,y,110,4,36)*.65+noise(x,y,440,13,39)*.35;
  const fine=noise(x,y,660,660,44);
  const grain=2*hash(i,j,137)-1;
  const xx=grains*x+.14*noise(x,y,26,26,31)+.052*noise(x,y,171,172,32)+.03*fine;
  const yy=grains*y+.14*noise(x,y,26,26,33)+.052*noise(x,y,173,170,34)+.03*noise(x,y,626,645,46);
  const ii=Math.floor(xx), jj=Math.floor(yy);
  let nearest=Infinity, second=Infinity, basis, rx, ry;
  for(let b=jj-1;b<=jj+1;b++) for(let a=ii-1;a<=ii+1;a++){
    const site=entries[(a&(grains-1))+grains*(b&(grains-1))];
    const px=xx-(a+site.x), py=yy-(b+site.y);
    const u=px*site.c-py*site.s, v=px*site.s+py*site.c;
    const r2=u*u+v*v;
    // Six growth directions per crystal, rotated independently for each nucleus.
    const cos3=u*(u*u-3*v*v);
    const six=2*cos3*cos3/(r2*r2*r2+1e-10)-1;
    const dist=(r2+.12*v*v)*site.bias*(1-.085*six);
    if(dist<nearest){
      second=nearest; nearest=dist; basis=site; rx=u; ry=v;
    } else if(dist<second) second=dist;
  }
  const boundary=1-ease(clamp((Math.sqrt(second)-Math.sqrt(nearest))*13));
  const axial=Math.min(Math.abs(ry),Math.abs(.5*ry+.8660254*rx),Math.abs(.5*ry-.8660254*rx));
  const rib=Math.exp(-axial*30);
  const branch=Math.sin(basis.growth*(Math.sqrt(nearest)-.85*axial)+.55*fine)*Math.exp(-axial*6);
  const tilt=(.36*rx-.2*ry)*basis.haze;
  const tone=13*basis.tint+3.1*branch+2.9*rib-4.1*boundary+2.4*streak+2*fine+1.15*grain+8*tilt;
  const metal=201+tone*(1-.46*oxide)-11*oxide+2.2*broad;
  rgb[idx*3]=clamp(Math.round(metal-3.5+1.5*oxide),0,255);
  rgb[idx*3+1]=clamp(Math.round(metal+.7),0,255);
  rgb[idx*3+2]=clamp(Math.round(metal+4.4-2.6*oxide),0,255);
  rough[idx]=Math.round(255*clamp(.321+.112*oxide+.058*basis.haze-.026*basis.tint+
    .027*boundary-.017*branch+.023*streak+.02*fine+.011*grain,.16,.56));
  // Shallow crystal boundaries in micrometres. No fictitious deep engraving.
  height[idx]=5.6*basis.relief+12*tilt-6.4*boundary+2.1*rib+1.8*branch+2.1*fine+
    1.35*grain+6*streak+12*oxide+21*broad;
}
for(let j=0;j<size;j++) for(let i=0;i<size;i++){
  const idx=j*size+i;
  const sx=(height[j*size+wrap(i-1,size)]-height[j*size+wrap(i+1,size)])/625;
  const sy=(height[wrap(j-1,size)*size+i]-height[wrap(j+1,size)*size+i])/625;
  const nz=1/Math.sqrt(1+sx*sx+sy*sy);
  const px=Math.round(32767.5*(1+sx*nz)), py=Math.round(32767.5*(1+sy*nz));
  const pz=Math.round(32767.5*(1+nz));
  for (const map of [dxMap,glMap]){
    map.writeUInt16BE(px,6*idx);
    map.writeUInt16BE(map===dxMap?py:65535-py,6*idx+2);
    map.writeUInt16BE(pz,6*idx+4);
  }
}
stdout.write(pixels);
