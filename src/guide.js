import * as T from 'three'
import { projectRoute } from './gps.js'
import { guidePath, spacing } from './guide-path.js'

// Anti-aliased in screen space, animated in road metres. Beyond the point
// where the chevrons would alias, only the continuous centre remains.
function ribbonMaterial() {
  return new T.ShaderMaterial({
    uniforms:{cursor:{value:0},phase:{value:0}},
    transparent:true,depthWrite:false,side:T.DoubleSide,forceSinglePass:true,
    polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-4,
    vertexShader:`
      varying vec2 station;
      void main(){
        station=uv;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec2 station;
      uniform float cursor,phase;
      void main(){
        float side=abs(station.x), d=station.y-cursor;
        float aa=clamp(fwidth(station.x),.006,.25);
        float edge=1.-smoothstep(.76-aa,.76+aa,side);
        float rail=1.-smoothstep(.038,.038+aa,abs(side-.72));
        float glow=1.-smoothstep(.7,1.,side);
        float along=station.y-phase;
        float dy=max(.02,fwidth(along));
        float dist=abs(mod(along+.90*side+2.35,4.7)-2.35);
        float arrow=(1.-smoothstep(.15,.15+dy,dist))*(1.-smoothstep(.46,.51+aa,side));
        arrow*=1.-smoothstep(.22,1.3,dy);
        float pulse=.5+.5*cos(along*1.33685);
        vec3 base=vec3(.65,1.,.026);
        vec3 ink=mix(base,vec3(.95,1.,.67),arrow);
        float alpha=.14*glow+(.20+.09*pulse)*edge+.48*rail+.66*arrow;
        alpha*=smoothstep(-15.,-4.,d)*(1.-smoothstep(185.,248.,d));
        gl_FragColor=vec4(ink,clamp(alpha,0.,.95));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
}

// The GPS line painted on the road ahead and the beacon over the destination.
export function guidance(scene) {
  const block=32, blocks=10
  const count=block*blocks/spacing+1
  const geometry = new T.BufferGeometry()
  const position = new Float32Array(count*9)
  const uv = new Float32Array(count*6)
  const index = []
  for(let i=0;i<count-1;i++){
    for(let k=i*3;k<i*3+2;k++)index.push(k,k+1,k+3,k+1,k+4,k+3)
  }
  geometry.setAttribute('position', new T.BufferAttribute(position, 3))
  geometry.setAttribute('uv', new T.BufferAttribute(uv, 2))
  geometry.setIndex(index)
  const line = new T.Mesh(geometry, ribbonMaterial())
  line.frustumCulled = false
  line.renderOrder = 3
  line.visible = false
  scene.add(line)

  const beacon = new T.Group()
  const beam = new T.Mesh(
    new T.CylinderGeometry(1.5, 1.5, 150, 16, 1, true),
    new T.MeshBasicMaterial({ color: 0xd3ff39, transparent: true, opacity: 0.3, depthWrite: false, side: T.DoubleSide, fog: false })
  )
  beam.position.y = 75
  const ring = new T.Mesh(
    new T.TorusGeometry(4.2, 0.28, 8, 32),
    new T.MeshBasicMaterial({ color: 0xd3ff39, fog: false })
  )
  ring.rotation.x = Math.PI / 2
  ring.position.y = 0.5
  beacon.add(beam, ring)
  beacon.visible = false
  scene.add(beacon)

  // Only rebuild the newly visible block. Keep all geometry anchored while
  // the GPS cursor updates at 4 Hz, including during rewind and recovery.
  let source, start, previousTime
  const cache=new Map()
  const {cursor,phase}=line.material.uniforms
  return (route, time=0, car) => {
    line.visible = beacon.visible = Boolean(route)
    if (!route) {
      source=undefined
      cache.clear()
      return
    }
    beacon.position.set(route.x, route.y, route.z)
    ring.scale.setScalar(1 + 0.12 * Math.sin(time * 4))
    const { points } = route
    if (points.length < 2) { line.visible=false; return }
    // The HUD can refresh at 4 Hz. Fade the tail against the continuous
    // projected distance every frame, without advancing the route twice.
    const here=car ? projectRoute(route,car.x,car.z,car.y).here : (points[route.index]?.at??0)
    const dt=time-previousTime
    previousTime=time
    if(source!==points||dt<0||Math.abs(here-cursor.value)>35)cursor.value=here
    else cursor.value+=(here-cursor.value)*(1-Math.exp(-dt*12))
    phase.value=time*3.1%4.7
    const next=Math.max(0,Math.floor(cursor.value/block)-1)*block
    if(source===points&&start===next)return
    if(source!==points)cache.clear()
    start=next
    source=points
    const end=start+block*blocks
    for(const d of cache.keys())if(d<start||d>=end)cache.delete(d)
    let rows=0
    for(let d=start;d<end && d<points.at(-1).at;d+=block){
      if(!cache.has(d))cache.set(d,guidePath(points,d,d+block))
      for(const row of cache.get(d)){
        if(rows&&row.at===d)continue
        position.set(row.left,rows*9)
        position.set(row.middle,rows*9+3)
        position.set(row.right,rows*9+6)
        uv.set([-1,row.at,0,row.at,1,row.at],rows*6)
        rows++
      }
    }
    geometry.setDrawRange(0, Math.max(0,rows-1)*12)
    geometry.attributes.position.needsUpdate = true
    geometry.attributes.uv.needsUpdate = true
  }
}
