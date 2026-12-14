// Glazing only. The modelling tools identify the panes, the clock supplies
// daylight, and one shared set of materials handles rooms at every residence.
// Nothing here needs a point light per window or a texture per room.
import { Color, DoubleSide, MeshLambertMaterial } from 'three'

const dusk={value:0}
const stock=new Map()
const palette={
  home:    [0xffd69a,0xffe9c2,.39,1.58],
  office:  [0xffe8c2,0xecf5ff,.37,1.32],
  hall:    [0xffdeb0,0xfff0d7,.91,1.44],
  shop:    [0xffd997,0xfff3dd,.86,1.7],
  stained: [0xffe3bd,0xffebce,1,1.74]
}

export function lightWindows(value){
  dusk.value=Math.max(0,Math.min(1,value))
}

// The alpha channel of an opaque landmark atlas is a linear mask. Station
// maps supply a separate monochrome texture, using the same UVs as the paint.
// MeshLambertMaterial keeps the normal daylight, fog and shadow passes.
export function backlight(mat,mask,kind='home',variant=0,strength=1){
  const [warm,cool,,power]=palette[kind]
  const tint=new Color(variant?cool:warm).multiplyScalar(power*strength)
  const mode=mask==='alpha'?'atlas':mask?'map':'solid'
  const opacity=mode==='map'?'texture2D(roomMask,vMapUv).r':
    mode==='atlas'?'roomGlass':'1.0'
  mat.userData.glazing=kind
  mat.userData.variant=variant
  mat.userData.transmission=strength
  mat.customProgramCacheKey=()=> 'city-window-v1/'+mode
  mat.onBeforeCompile=shader=>{
    shader.uniforms.roomDusk=dusk
    shader.uniforms.roomColour={value:tint}
    shader.uniforms.roomStained={value:kind==='stained'?1:0}
    if(mode==='map')shader.uniforms.roomMask={value:mask}
    shader.fragmentShader=[
      'uniform float roomDusk, roomStained;',
      'uniform vec3 roomColour;',
      mode==='map'?'uniform sampler2D roomMask;':'',
      shader.fragmentShader
    ].join('\n')
    if(mode==='atlas')shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`
      #include <map_fragment>
      float roomGlass=diffuseColor.a;
      diffuseColor.a=opacity;`)
    shader.fragmentShader=shader.fragmentShader.replace('#include <emissivemap_fragment>',`
      #include <emissivemap_fragment>
      vec3 glassTint=diffuseColor.rgb / max(.06,max(diffuseColor.r,max(diffuseColor.g,diffuseColor.b)));
      totalEmissiveRadiance+=roomColour * roomDusk * ${opacity} * mix(vec3(1.),glassTint,roomStained*.92);`)
  }
  return mat
}

// A bay can contain triangle fans and disconnected panes. Use a single
// anchor in metres for the whole bay so neither clipping nor re-streaming
// a tile changes the occupancy, including for negative world coordinates.
export function litPane(base,kind='home'){
  const [x,y,z]=base
  let n=Math.imul(Math.round(10*x),73856093)^Math.imul(Math.round(10*y),19349663)^Math.imul(Math.round(10*z),83492791)
  n=Math.imul(n^(n>>>16),0x7feb352d)
  n=Math.imul(n^(n>>>15),0x846ca68b)
  n^=n>>>16
  const on=(n&65535)<palette[kind][2]*65536
  const variant=kind!=='stained'&&((n>>>16)&7)<3?1:0
  const strength=!on?0:((n>>>19)&7)<2?.57:1
  const key=kind+'/'+(on?variant:0)+'/'+strength
  let mat=stock.get(key)
  if(mat)return mat
  mat=backlight(new MeshLambertMaterial({vertexColors:true,side:DoubleSide,flatShading:true}),null,kind,variant,strength)
  stock.set(key,mat)
  return mat
}
