import * as T from 'three'
import { halo } from './effects.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mesh, box, flat, label, bake, shade, texture } from './graphics.js'

const rubber = 0x14141a
const carbon = new T.MeshStandardMaterial({ color: 0x22232b, metalness: 0.26, roughness: 0.38 })
const glass = new T.MeshStandardMaterial({color: 0x233349, metalness: 0.5, roughness: 0.14})
const running = flat(0xfff4d8)

// A cross-section is [longitudinal position, half-width, bottom, crown height].
function body(parent, material, sections, taper = 0.75) {
  const verts = []
  const indices = []
  const profile = [
    [-0.84, 0], [-0.99, 0.15], [-1, 0.55], [-0.97, 0.81], [-0.91, 0.94],
    [-taper, 1], [0, 1.015], [taper, 1], [0.91, 0.94], [0.97, 0.81],
    [1, 0.55], [0.99, 0.15], [0.84, 0]
  ]
  const n = profile.length
  sections.forEach(([z, width, low, high], i) => {
    for (const [x, y] of profile) verts.push(x * width, low + (high - low) * y, z)
    if (i === 0) return
    for (let j = 0; j < n; j++) {
      const a = (i - 1) * n + j
      const b = (i - 1) * n + (j + 1) % n
      indices.push(a, a + n, b, b, a + n, b + n)
    }
  })
  const end = (sections.length - 1) * n
  for (let i = 1; i < n - 1; i++) {
    indices.push(0, i, i + 1, end, end + i + 1, end + i)
  }
  const geo = new T.BufferGeometry()
  geo.setAttribute('position', new T.Float32BufferAttribute(verts, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return mesh(parent, geo, material)
}

// Profile for the player's shell. The cut lines use the same loft as the
// civilian cars so the windscreen, wheel lips and doors meet without overlays.
const coupe = {
  w: [-2.32,.585, -2.29,.715, -2.21,.838, -2.09,.92, -1.94,.964, -1.55,.986, -1.23,.98, -.93,.939, -.66,.913, 0,.902, .42,.932, .82,.996, 1.17,1.033, 1.55,1.034, 1.85,1.005, 2.08,.941, 2.205,.87, 2.275,.78, 2.31,.665],
  yb: [-2.32,.145, -1.85,.136, -1,.154, 1,.155, 1.85,.144, 2.31,.226],
  sh: [-2.32,.395, -2.09,.5, -1.56,.704, -.96,.758, -.24,.732, .38,.748, 1.1,.818, 1.58,.82, 2.08,.765, 2.31,.661],
  belt: [-2.32,.484, -2.21,.55, -2.09,.634, -1.92,.767, -1.59,.841, -1.33,.872, -.96,.84, -.36,.81, .4,.826, .86,.876, 1.28,.943, 1.7,.926, 2.12,.865, 2.31,.828],
  top: [-2.32,.51, -2.21,.56, -1.92,.626, -1.52,.71, -1.13,.778, -.955,.822, -.57,1.097, -.29,1.248, -.10,1.296, .22,1.318, .45,1.308, .7,1.265, 1.01,1.17, 1.44,1.005, 1.79,.922, 2.09,.875, 2.31,.868],
  tw: [-2.32,.46, -2.09,.635, -1.4,.639, -.955,.722, -.57,.666, -.29,.61, .24,.607, .69,.609, 1.26,.592, 1.79,.559, 2.31,.47],
  radius:.35, gap:.046, lip:.039, axles:[-1.39,1.34],
  rear:[.84], front:[.8],
  skin: [
    ['dark',-9,9,0], ['dark',-9,-1.92,1], ['dark',1.87,9,1],
    ['dark',-9,-2.208,2],
    ['dark',-.814,-.804,1,4], ['dark',.513,.525,1,4],
    ['glass',-.955,-.29,7,8], ['dark',-.296,-.265,7,8],
    ['glass',-.814,1.055,5], ['dark',.442,.525,5], ['dark',-.814,-.768,5],
    ['dark',-.265,.54,7,8], ['glass',.54,1.605,7,8],
    ['dark',1.605,2.067,7,8], ['dark',2.08,2.294,2], ['dark',2.09,9,3,4]
  ]
}

// A deep tyre shoulder, twin split spokes and a machined centre lock.
// Only model the exposed side of the wheel. The complete wheel still
// rotates about the axle, separately from the sprung body.
function tire(side) {
  const wheel = new T.Group()
  const turned = (material, points) => {
    const rim = mesh(wheel, new T.LatheGeometry(points.map(([r,x])=>new T.Vector2(r,x)), 32), material)
    rim.rotation.z = -side * Math.PI / 2
  }
  turned(rubber, [[.05,-.147],[.319,-.147],[.35,-.118],[.35,.105],[.344,.133],[.322,.151],[.285,.156],[.268,.15],[.268,.108],[.001,.108]])
  turned(alloy, [[.265,.146],[.265,.155],[.251,.158],[.248,.145],[.248,.122],[.229,.114],[.012,.114]])
  turned(carbon, [[.217,.114],[.217,.119],[.089,.121],[.065,.149],[.001,.149]])
  turned(alloy, [[.05,.146],[.046,.164],[.036,.166],[.028,.16]])
  for (let i=0;i<10;i++) {
    const angle=i*Math.PI/5
    for (const spread of [-1,1]) {
      const centre=angle+spread*.097
      box(wheel, carbon, side*.152, Math.cos(centre)*.152, Math.sin(centre)*.152,
        .025,.219,.018).rotation.x=angle+spread*.144
    }
    for (const r of [.166,.2]) {
      mesh(wheel,new T.CircleGeometry(.009,5),rubber,side*.121,r*Math.cos(angle+.31),r*Math.sin(angle+.31)).rotation.y=side*Math.PI/2
    }
  }
  return bake(wheel)
}

function shadow(group) {
  const patch = mesh(group, new T.PlaneGeometry(3.45, 6.7), shade, 0, 0.024, 0)
  patch.rotation.x = -Math.PI / 2
  return patch
}

export function porsche() {
  const root = new T.Group()
  const shell = new T.Group()
  root.add(shell)
  const yellow = new T.MeshStandardMaterial({ color: 0xffb400, roughness: 0.23, metalness: 0.22, emissive: 0x251000 })
  const brake = flat(0xee1328)
  const { parts } = coachwork(coupe)
  const skins = {paint:yellow, glass, dark:carbon}
  for (const key in parts) mesh(shell,parts[key],skins[key])
  const part=(...args)=>box(shell,...args)
  const rounded = (mat, x, y, z, w, h, d, radius) =>
    mesh(shell, new RoundedBoxGeometry(w,h,d,1,radius), mat, x,y,z)

  // Polyline strips following a bumper, with normals continuous at joints.
  function strip(mat, sections) {
    const positions=[],indices=[]
    for(const [x,y,z,h] of sections) {
      const i=positions.length/3
      positions.push(x,y-h/2,z,x,y+h/2,z)
      if (i) indices.push(i-2,i,i+1,i-2,i+1,i-1)
    }
    const geo=new T.BufferGeometry()
    geo.setAttribute('position',new T.Float32BufferAttribute(positions,3))
    geo.setIndex(indices)
    geo.computeVertexNormals()
    mesh(shell,geo,mat)
  }
  body(shell,rubber,[[-2.2,.52,.139,.41],[-1.85,.62,.13,.559],[-.83,.682,.125,.676],[1.84,.706,.127,.735],[2.25,.618,.188,.603]])

  // Flat floor and longitudinal stiffeners, exposed on a rollover.
  part(carbon,0,.119,-.24,1.22,.024,2.77)
  for(const s of [-1,1]) {
    part(rubber,s*.49,.111,-.13,.052,.044,2.54)
    part(alloy,s*.23,.111,1.46,.064,.065,.87)
    for(const z of [-1.23,1.21])part(carbon,s*.56,.18,z,.39,.069,.085).rotation.y=s*.37
  }
  part(carbon,0,.124,1.47,.36,.065,.63)
  for(let i=-3;i<=3;i++)part(rubber,i*.047,.091,1.47,.019,.02,.56)

  // Splitter and intake vanes, the twin ducts in the bonnet and round
  // headlamps. Each projector has four running-light elements.
  body(shell,carbon,[[-2.399,.608,.087,.126],[-2.348,.788,.083,.144],[-2.205,.953,.082,.148],[-1.831,.99,.09,.158]])
  rounded(rubber,0,.303,-2.32,1.13,.312,.046,.021)
  for(const y of [.196,.245,.294,.343,.392])part(carbon,0,y,-2.348,1.09,.012,.02)
  const plate=registration(0,'LY-992-RS')
  mesh(shell,new T.PlaneGeometry(.5,.105),plate,0,.314,-2.361).rotation.y=Math.PI
  for (const s of [-1,1]) {
    const cheek=(mat,y,z,w,h,d)=>rounded(mat,s*.747,y,z,w,h,d,.025).rotation.y=-s*.51
    cheek(rubber,.332,-2.259,.421,.292,.082)
    for(const y of [.237,.29,.343])cheek(carbon,y,-2.3,.395,.016,.045)
    cheek(running,.414,-2.306,.321,.022,.021)
    const housing=mesh(shell,new T.CylinderGeometry(.179,.171,.129,24),carbon,s*.711,.609,-2.108)
    housing.rotation.x=-.757
    housing.scale.z=1.19
    for (const [radius,depth,mat] of [[.164,0,glass],[.068,.011,alloy],[.057,.015,glass]]) {
      const lens=mesh(shell,new T.CircleGeometry(radius,24),mat,s*.711,.658+.73*depth,-2.155-.684*depth)
      lens.rotation.x=-2.328
      lens.scale.y=1.22
    }
    for(const x of [-.079,.079])for(const offset of [-.088,.088]) {
      part(running,s*.711+x,.671+offset*.687,-2.164+offset*.725,.059,.022,.02).rotation.x=.814
    }
    const scoop=rounded(carbon,s*.303,.721,-1.53,.414,.048,.55,.019)
    scoop.rotation.set(-.19,s*.094,s*.046)
    for(let i=0;i<4;i++) {
      const z=-1.52+.065*i
      part(rubber,s*.303,.756+i*.013,z,.365,.037,.025).rotation.set(-.45,s*.094,s*.046)
    }
    // Carbon fins above each front wheel, mirror on a stalk and door pull.
    for(let i=0;i<5;i++) {
      const z=-1.481+i*.078
      part(carbon,s*.877,along(coupe.belt,z)+.006,z,.152,.025,.048).rotation.z=s*.07
    }
    part(carbon,s*.898,.853,-.557,.265,.045,.089).rotation.z=s*.22
    rounded(carbon,s*1.051,.911,-.553,.237,.136,.214,.06)
    rounded(alloy,s*1.051,.911,-.446,.17,.082,.012,.006)
    rounded(carbon,s*.932,.707,.417,.032,.039,.147,.012).rotation.y=-s*.12
    part(carbon,s*.901,.142,-.02,.111,.084,1.809)
    part(carbon,s*.976,.482,.806,.081,.303,.223).rotation.set(-.304,-s*.134,0)
    part(carbon,s*.971,.334,-.89,.034,.439,.132).rotation.x=-.14

    // Side vents flush with the rounded corners, and a stepped diffuser.
    const rib=(mat,y,z,w,h,d)=>part(mat,s*.798,y,z,w,h,d).rotation.y=s*.61
    rib(rubber,.414,2.231,.287,.312,.106)
    rib(ruby,.553,2.281,.255,.029,.026)
    for(let i=0;i<4;i++)rib(carbon,.301+i*.062,2.291,.236,.018,.045)
    part(carbon,s*.974,.334,1.921,.038,.431,.235).rotation.x=-.258
    for (const x of [.337,.538,.724]) {
      part(carbon,s*x,.174,2.211,.022,.156,.444).rotation.x=-.119
    }
    for(let i=0;i<7;i++) {
      part(carbon,s*(.064+.071*i),.948,1.84,.03,.046,.458).rotation.x=.177
    }
    // Swan-neck uprights, upper foil and short end plates.
    part(carbon,s*.486,1.176,1.763,.043,.561,.087).rotation.x=-.262
    part(carbon,s*.486,1.463,1.85,.051,.056,.373).rotation.x=.196
    rounded(carbon,s*1.009,1.396,2.042,.037,.232,.54,.018).rotation.x=-.205
    part(yellow,s*1.009,1.504,2.027,.04,.011,.504).rotation.x=-.205
    for(const z of [1.874,2.135])mesh(shell,new T.CircleGeometry(.013,8),alloy,s*1.03,1.395,z).rotation.y=s*Math.PI/2
  }
  rounded(carbon,0,1.357,2.017,2.025,.049,.366,.022).rotation.x=-.166
  rounded(carbon,0,1.445,2.238,2.014,.06,.192,.023).rotation.x=-.358
  label(shell,'P O R S C H E',0,1.477,2.332,.75,.054,'#f8f6e8').rotation.x=-.358
  rounded(carbon,0,.913,1.839,1.124,.039,.465,.017).rotation.x=.18
  // The tail light follows the shoulder all the way around both flanks.
  const contour=[[0,.765,2.318],[.602,.765,2.318],[.7,.77,2.305],[.78,.775,2.273],[.86,.774,2.202],[.925,.761,2.084]]
  const lens=(material,y,z,h)=> {
    const half=contour.map(([x,v,d],i)=>[x,v+y,d+z,h*(i===5?.36:i<2?1:1.13)])
    strip(material,[...half.slice(1).reverse().map(([x,...p])=>[-x,...p]),...half])
  }
  lens(carbon,-.018,.001,.131)
  lens(ruby,.015,.006,.054)
  lens(brake,.017,.012,.024)
  label(shell,'P O R S C H E',0,.713,2.321,.65,.056,'#f4f3ef')
  label(shell,'GT3 RS',0,.609,2.314,.392,.082,'#181820',null,'italic 900 106px Arial')
  rounded(carbon,0,.425,2.316,.64,.162,.042,.02)
  mesh(shell,new T.PlaneGeometry(.525,.112),plate,0,.425,2.339)
  body(shell,carbon,[[1.818,.94,.128,.202],[2.094,.972,.126,.245],[2.308,.83,.142,.286],[2.378,.56,.163,.307]])
  for(const x of [-.117,.117]) {
    mesh(shell,new T.TorusGeometry(.081,.011,7,24),alloy,x,.22,2.4)
    mesh(shell,new T.CircleGeometry(.078,24),rubber,x,.22,2.399)
  }
  bake(shell)
  const wheels=[]
  for(const z of coupe.axles)for(const side of [-1,1]) {
    const wheel=tire(side)
    wheel.position.set(side*(z<0 ? .831 : .878),coupe.radius,z)
    root.add(wheel)
    wheels.push(wheel)
  }
  const contactShadow = shadow(root)
  return { root,shell,wheels,brake,contactShadow }
}

// Pitch, roll and heave already describe the sprung body. Only the unsprung
// wheels move relative to it. Suspension travel is measured in world metres.
export function posePlayer({ root, wheels }, car, gradePitch) {
  root.position.set(car.x, car.y, car.z)
  root.rotation.set(car.pitch ?? gradePitch, -car.yaw, car.roll ?? Math.atan(car.bank ?? 0), 'YXZ')
  for (let i = 0; i < wheels.length; i++) {
    const wheel = wheels[i], tyre = car.wheels[i]
    wheel.position.y = coupe.radius + tyre.travel / root.scale.y
    wheel.rotation.set(-tyre.angle / root.scale.y, i < 2 ? -(tyre.steer ?? car.steer) : 0, 0, 'YXZ')
  }
}

// Traffic. Each body is one skin stretched over cross-sections taken along the car, the
// way a low-poly car is modelled by hand. A section is ten points up the right half:
// under the sill, sill, waist, shoulder line, middle of the lamps, window sill, top of
// the side glass, roof rail, roof, centre line. Windows, lamps, pillars and trims are
// cells of that grid painted in another material, so they sit flush with the bodywork.
const alloy = new T.MeshStandardMaterial({ color: 0xc3c7cd, metalness: 0.5, roughness: 0.34 })
const ruby = flat(0xae0e1e)
const lit = color => new T.MeshBasicMaterial({ color, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -6 })
const braking = lit(0xff2a36)
const amber = lit(0xffb515)
const lacquers = new Map()
function lacquer(color) {
  if (!lacquers.has(color)) lacquers.set(color, new T.MeshStandardMaterial({ color, metalness: 0.22, roughness: 0.4 }))
  return lacquers.get(color)
}

// Value at z of a profile written [z, value, z, value…], straight between its points.
function along(profile, z) {
  if (!profile.length) return profile
  let i = 0
  while (i < profile.length - 4 && z > profile[i + 2]) i += 2
  const t = Math.min(1, Math.max(0, (z - profile[i]) / (profile[i + 2] - profile[i])))
  return profile[i + 1] + (profile[i + 3] - profile[i + 1]) * t
}

// Skin entries are [material, from z, to z, first strip, last strip]; strips count from
// the sill (0) to the roof (8), and the flat ends lie just beyond the nose and the tail,
// one centimetre further for each column towards the centre line.
const kinds = [
  { // City hatchback
    w: [-2.08, 0.5, -2.06, 0.64, -1.99, 0.76, -1.87, 0.835, -1.62, 0.872, -1, 0.885, 1.2, 0.885, 1.8, 0.862, 1.91, 0.835, 1.97, 0.78, 2.01, 0.66],
    yb: [-2.08, 0.24, -1.87, 0.2, -1.62, 0.19, 1.7, 0.19, 2.01, 0.25],
    sh: [-2.08, 0.52, -1.87, 0.57, -1.3, 0.72, 1, 0.76, 1.8, 0.8, 2.01, 0.8],
    belt: [-2.08, 0.635, -1.87, 0.705, -1.3, 0.845, -0.98, 0.895, -0.28, 0.915, 1.05, 0.955, 1.5, 0.972, 2.01, 0.972],
    top: [-2.08, 0.655, -1.99, 0.705, -1.87, 0.752, -1.3, 0.9, -0.98, 0.955, -0.28, 1.425, 0.25, 1.452, 1.05, 1.437, 1.5, 1.385, 1.95, 1.035, 2.01, 1],
    tw: [-0.98, 0.76, -0.28, 0.6, 1.05, 0.59, 1.5, 0.575, 1.95, 0.7],
    radius: 0.315, tread: 0.205, gap: 0.05, lip: 0.04, spokes: 5, axles: [-1.3, 1.29], handles: [0.2, 0.9],
    rear: [0.62], screen: [-0.98, -0.28], hatch: [1.5, 1.95], spoiler: true,
    skin: [
      ['dark', -9, -1.87, 0], ['dark', 1.91, 9, 0], ['dark', -9, -2.06, 1], ['dark', -9, -2.08, 3, 4],
      ['alloy', -2.08, -1.84, 4], ['white', -2.08, -1.84, 3], ['blink', -2.06, -1.84, 3],
      ['glass', -0.98, -0.28, 7, 8], ['glass', -0.84, 1.03, 5], ['dark', 0.3, 0.375, 5],
      ['dark', -0.805, -0.795, 1, 4], ['dark', 0.333, 0.343, 1, 4], ['dark', 1.025, 1.035, 1, 4],
      ['glass', 1.53, 1.95, 7, 8],
      ['red', 1.8, 2.025, 3, 4], ['alloy', 2.015, 2.025, 3], ['stop', 1.8, 2.025, 4], ['blink', 1.91, 2.025, 3]
    ]
  },
  { // Crossover
    w: [-2.14, 0.52, -2.12, 0.66, -2.05, 0.78, -1.93, 0.855, -1.7, 0.893, -1, 0.905, 1.3, 0.905, 1.86, 0.885, 1.98, 0.855, 2.06, 0.79, 2.11, 0.66],
    yb: [-2.14, 0.31, -1.93, 0.27, -1.7, 0.26, 1.8, 0.26, 2.11, 0.32],
    sh: [-2.14, 0.66, -1.93, 0.72, -1.33, 0.84, 1, 0.87, 1.86, 0.9, 2.11, 0.9],
    belt: [-2.14, 0.8, -1.93, 0.86, -1.33, 0.99, -0.95, 1.03, -0.3, 1.05, 1.1, 1.09, 1.62, 1.1, 2.11, 1.1],
    top: [-2.14, 0.82, -2.05, 0.875, -1.93, 0.915, -1.33, 1.045, -0.95, 1.09, -0.3, 1.6, 0.3, 1.64, 1.2, 1.63, 1.66, 1.585, 2.03, 1.17, 2.11, 1.13],
    tw: [-0.95, 0.8, -0.3, 0.63, 1.2, 0.62, 1.66, 0.61, 2.03, 0.72],
    radius: 0.355, tread: 0.235, gap: 0.055, lip: 0.05, spokes: 5, axles: [-1.33, 1.3], handles: [0.2, 0.97],
    front: [0.6], rear: [0.6], screen: [-0.95, -0.3], hatch: [1.66, 2.03], spoiler: true, rails: true,
    skin: [
      ['dark', -9, 9, 0], ['dark', -9, -1.79, 1], ['dark', 1.76, 9, 1], ['alloy', -9, -2.155, 0], ['alloy', 2.125, 9, 0],
      ['dark', -9, -2.14, 3, 4], ['alloy', -2.14, -1.86, 4], ['white', -2.14, -1.86, 3], ['blink', -2.12, -1.86, 3],
      ['glass', -0.95, -0.3, 7, 8], ['glass', -0.82, 1.6, 5], ['dark', 0.3, 0.38, 5], ['dark', 1.07, 1.15, 5],
      ['dark', -0.785, -0.775, 1, 4], ['dark', 0.335, 0.345, 1, 4], ['dark', 1.105, 1.115, 1, 4],
      ['glass', 1.69, 2.03, 7, 8],
      ['dark', 2.125, 9, 3, 4], ['red', 1.9, 2.125, 3, 4], ['alloy', 2.115, 2.125, 3], ['stop', 1.9, 2.125, 4], ['blink', 1.98, 2.125, 3]
    ]
  },
  { // Saloon
    w: [-2.16, 0.5, -2.14, 0.64, -2.07, 0.77, -1.95, 0.845, -1.7, 0.885, -1, 0.9, 1.2, 0.9, 1.88, 0.875, 2.02, 0.84, 2.1, 0.77, 2.15, 0.64],
    yb: [-2.16, 0.23, -1.95, 0.19, -1.7, 0.18, 1.8, 0.18, 2.15, 0.25],
    sh: [-2.16, 0.5, -1.95, 0.55, -1.36, 0.7, 1, 0.74, 1.9, 0.79, 2.15, 0.79],
    belt: [-2.16, 0.62, -1.95, 0.69, -1.36, 0.82, -0.92, 0.875, -0.15, 0.895, 1, 0.93, 1.6, 0.96, 2.15, 0.955],
    top: [-2.16, 0.64, -2.07, 0.69, -1.95, 0.735, -1.36, 0.875, -0.92, 0.93, -0.15, 1.385, 0.35, 1.42, 0.95, 1.4, 1.62, 1.025, 2.1, 1, 2.15, 0.985],
    tw: [-0.92, 0.78, -0.15, 0.6, 0.95, 0.585, 1.62, 0.74, 2.15, 0.74],
    radius: 0.33, tread: 0.215, gap: 0.05, lip: 0.04, spokes: 7, axles: [-1.36, 1.31], handles: [0.04, 0.83],
    front: [0.55], rear: [0.55], screen: [-0.92, -0.15], hatch: [0.95, 1.62],
    skin: [
      ['dark', -9, -1.95, 0], ['dark', 2.02, 9, 0], ['dark', -9, -2.14, 1],
      ['alloy', -2.175, -1.84, 4], ['white', -2.175, -1.84, 3], ['blink', -2.14, -1.84, 3],
      ['glass', -0.92, -0.15, 7, 8], ['glass', -0.78, 1.14, 5], ['dark', 0.14, 0.215, 5], ['dark', 0.93, 0.985, 5],
      ['dark', -0.805, -0.795, 1, 4], ['dark', 0.173, 0.183, 1, 4], ['dark', 0.955, 0.965, 1, 4],
      ['glass', 0.98, 1.6, 7, 8],
      ['red', 1.88, 9, 4], ['red', 2.02, 2.165, 3], ['alloy', 2.155, 2.165, 3], ['stop', 1.88, 2.165, 4], ['blink', 2.02, 2.165, 3]
    ]
  },
  { // Small van
    w: [-2.15, 0.54, -2.13, 0.68, -2.06, 0.79, -1.94, 0.86, -1.72, 0.893, -1.1, 0.905, 1.9, 0.905, 2.04, 0.9, 2.1, 0.87, 2.135, 0.8],
    yb: [-2.15, 0.27, -1.94, 0.23, -1.72, 0.22, 1.9, 0.22, 2.135, 0.26],
    sh: [-2.15, 0.66, -1.94, 0.72, -1.36, 0.8, 2.135, 0.8],
    belt: [-2.15, 0.86, -1.94, 0.93, -1.36, 1.03, -1.05, 1.08, 2.135, 1.08],
    top: [-2.15, 0.9, -2.06, 0.955, -1.94, 0.995, -1.36, 1.1, -1.05, 1.15, -0.42, 1.83, 0, 1.9, 1.9, 1.9, 2.06, 1.885, 2.135, 1.85],
    tw: [-1.05, 0.8, -0.42, 0.74, 0, 0.77, 2.135, 0.77],
    cut: [1.9, 0.8, 2.06, 0.5],
    radius: 0.325, tread: 0.205, gap: 0.06, lip: 0.05, spokes: 0, axles: [-1.36, 1.36], handles: [-0.05, 0.2],
    rear: [0.9, 0.8], screen: [-1.05, -0.42], van: true,
    skin: [
      ['dark', -9, 9, 0], ['dark', -9, -1.795, 1, 2], ['dark', 2.04, 9, 1],
      ['dark', -9, -2.15, 3], ['white', -2.15, -1.9, 3], ['alloy', -2.15, -1.9, 4], ['blink', -2.06, -1.9, 3, 4],
      ['glass', -1.05, -0.42, 7, 8], ['glass', -0.93, 0.02, 5],
      ['dark', -0.865, -0.855, 1, 4], ['dark', 0.075, 0.085, 1, 5], ['dark', 0.975, 0.985, 1, 5],
      ['red', 2.06, 2.15, 4, 5], ['alloy', 2.14, 2.15, 4], ['stop', 2.06, 2.15, 5], ['blink', 2.06, 2.15, 4], ['glass', 2.16, 9, 5]
    ]
  }
]

function coachwork(kind) {
  const { w, yb, sh, belt, top, tw, cut = 0.8, radius, gap, lip, axles, skin } = kind
  const nose = w[0]
  const tail = w.at(-2)
  const section = z => {
    const half = along(w, z), low = along(yb, z), line = along(sh, z), sill = along(belt, z)
    const rise = along(top, z) - sill, share = along(cut, z)
    const rail = Math.min(along(tw, z), half - 0.085)
    const ring = [
      [half - 0.085, low], [half - 0.026, low + 0.065], [half, low + (line - low) * 0.55], [half - 0.003, line],
      [half - 0.02, line + (sill - line) * 0.4], [half - 0.04, sill],
      [rail + 0.04, sill + rise * share], [rail - 0.03, sill + rise * (0.75 + share / 4)],
      [rail * 0.5, sill + rise], [0, sill + rise + 0.012]
    ]
    // Wheel arches: the sill climbs over the wheel, its upper edge a little further out.
    for (const axle of axles) {
      const d = Math.abs(z - axle), inner = radius + gap, outer = inner + lip
      if (d > outer - 0.001) continue
      ring[1][1] = Math.max(ring[1][1], radius + Math.sqrt(outer * outer - d * d))
      if (d < inner + 0.001) ring[0] = [half - 0.045, Math.max(low, radius + Math.sqrt(Math.max(0, inner * inner - d * d)))]
      for (let j = 2; j < 6; j++) ring[j][1] = Math.max(ring[j][1], ring[j - 1][1] + 0.012)
    }
    return ring
  }
  // Stations: every bend of a profile, every edge of the skin, and the wheel arches.
  const cuts = []
  for (const profile of [w, yb, sh, belt, top, tw, cut]) {
    for (let i = 0; i < profile.length; i += 2) cuts.push(profile[i])
  }
  for (const [, from, to] of skin) cuts.push(from, to)
  for (const axle of axles) {
    const inner = radius + gap
    for (const d of [inner + lip, inner, inner * 0.866, inner * 0.5]) cuts.push(axle - d, axle + d)
    cuts.push(axle)
  }
  const stations = []
  for (const z of cuts.sort((a, b) => a - b)) {
    if (z >= nose && z <= tail && !(z - stations.at(-1) < 0.002)) stations.push(z)
  }
  const rings = stations.map(z => section(z).map(([x, y]) => [x, y, z]))

  const faces = []
  const quad = (z, j, ...corners) => {
    let key = j < 0 ? 'dark' : 'paint', stop = false, blink = false
    for (const [name, from, to, first, last = first] of skin) {
      if (z < from || z > to || j < first || j > last) continue
      if (name === 'stop') stop = true
      else if (name === 'blink') blink = true
      else key = name
    }
    for (const [a, b, c] of [[0, 1, 2], [0, 2, 3]]) {
      for (const side of [1, -1]) {
        const p = [a, side > 0 ? b : c, side > 0 ? c : b].map(i => new T.Vector3(corners[i][0] * side, corners[i][1], corners[i][2]))
        const normal = p[1].clone().sub(p[0]).cross(p[2].clone().sub(p[0]))
        if (normal.lengthSq() > 1e-12) faces.push({ key, stop, blink, side, p, normal, facing: normal.clone().normalize() })
      }
    }
  }
  for (let i = 1; i < rings.length; i++) {
    const a = rings[i - 1], b = rings[i]
    const z=(a[0][2]+b[0][2])/2
    for (let j = 0; j < 9; j++) quad(z, j, a[j], a[j + 1], b[j + 1], b[j])
    // Close the arch into the tub rather than leaving daylight over the tyre.
    const well = v => [.49,v[1],v[2]]
    quad(z,-1,well(a[0]),a[0],b[0],well(b[0]))
  }
  // Flat ends, in columns from the outline to the centre line.
  for (const [ring, columns = [], end] of [[rings[0], kind.front, -1], [rings.at(-1), kind.rear, 1]]) {
    const edges = [1, ...columns, 0]
    for (let k = 1; k < edges.length; k++) {
      for (let j = 0; j < 9; j++) {
        const [o1, o2, i1, i2] = [[j, k - 1], [j + 1, k - 1], [j, k], [j + 1, k]].map(([j, k]) => [ring[j][0] * edges[k], ring[j][1], ring[j][2]])
        if (end < 0) quad(nose - 0.01 * k, j, i1, i2, o2, o1)
        else quad(tail + 0.01 * k, j, i1, o1, o2, i2)
      }
    }
  }
  // Rounded where the skin bends gently, creased where it folds by more than 50°.
  const meeting = new Map()
  const spot = v => Math.round(v.x * 1e4) + '/' + Math.round(v.y * 1e4) + '/' + Math.round(v.z * 1e4)
  for (const face of faces) {
    for (const v of face.p) meeting.has(spot(v)) ? meeting.get(spot(v)).push(face) : meeting.set(spot(v), [face])
  }
  const parts = {}
  const lamps = { stop: [[], []], '-1': [[], []], 1: [[], []] }
  const normal = new T.Vector3()
  for (const face of faces) {
    const lists = [parts[face.key] ??= [[], []]]
    if (face.stop) lists.push(lamps.stop)
    if (face.blink) lists.push(lamps[face.side])
    for (const v of face.p) {
      normal.set(0, 0, 0)
      for (const other of meeting.get(spot(v))) if (other.facing.dot(face.facing) > 0.64) normal.add(other.normal)
      normal.normalize()
      for (const [positions, normals] of lists) {
        positions.push(v.x, v.y, v.z)
        normals.push(normal.x, normal.y, normal.z)
      }
    }
  }
  const solid = ([positions, normals]) => {
    const geo = new T.BufferGeometry()
    geo.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
    geo.setAttribute('normal', new T.Float32BufferAttribute(normals, 3))
    return geo
  }
  for (const key in parts) parts[key] = solid(parts[key])
  for (const key in lamps) lamps[key] = solid(lamps[key])
  return { parts, lamps, section, nose, tail }
}

// Tyre and wheel turned around the x axis, the outer face towards +x.
function rolling(kind) {
  if (kind.wheel) return kind.wheel
  const { radius, tread, spokes } = kind
  const half = tread / 2
  const seat = radius * 0.65
  const wheel = new T.Group()
  const turned = (material, ...points) => {
    mesh(wheel, new T.LatheGeometry(points.map(([r, y]) => new T.Vector2(r, y)), 14), material).rotation.z = -Math.PI / 2
  }
  turned(rubber, [radius - 0.03, -half], [radius, 0.03 - half], [radius, half - 0.03], [radius - 0.03, half], [seat, half])
  turned(alloy, [seat, half], [seat - 0.014, half - 0.024])
  turned(spokes ? rubber : alloy, [seat - 0.014, half - 0.024], [0.001, half - 0.045])
  for (let i = 0; i < spokes; i++) {
    const a = i * 2 * Math.PI / spokes
    const spoke = mesh(wheel, new T.PlaneGeometry(spokes > 5 ? 0.034 : 0.058, seat - 0.02), alloy, half - 0.022, Math.cos(a) * seat * 0.49, Math.sin(a) * seat * 0.49)
    spoke.rotation.set(a, Math.PI / 2, 0)
  }
  mesh(wheel, new T.CircleGeometry(spokes ? 0.058 : 0.075, 8), spokes ? alloy : rubber, half - 0.019, 0, 0).rotation.y = Math.PI / 2
  return kind.wheel = bake(wheel).children.map(part => part.geometry)
}

// French plate: black on white between the blue European band and the blue local one.
const plates = new Map()
function registration(seed, specific) {
  if (plates.has(seed)) return plates.get(seed)
  let state = seed % 2147483647
  const draw = (set, count) => Array.from({ length: count }, () => {
    state = (state * 16807 + 11) % 2147483647
    return set[state % set.length]
  }).join('')
  const text = specific ?? (draw('ABCDEFGHJKLMNPQRSTVWXYZ', 2) + '-' + draw('0123456789', 3) + '-' + draw('ABCDEFGHJKLMNPQRSTVWXYZ', 2))
  const map = texture(384, 80, ctx => {
    ctx.fillStyle = '#f3f3ec'
    ctx.fillRect(0, 0, 384, 80)
    ctx.fillStyle = '#1c3f9b'
    ctx.fillRect(0, 0, 36, 80)
    ctx.fillRect(348, 0, 36, 80)
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillStyle = '#f3f3ec'
    ctx.font = 'bold 26px Arial'
    ctx.fillText('F', 18, 60)
    ctx.fillText('69', 366, 60)
    ctx.fillStyle = '#f3c92b'
    for (let i = 0; i < 12; i++) ctx.fillRect(17 + 10 * Math.cos(i * Math.PI / 6), 21 + 10 * Math.sin(i * Math.PI / 6), 2.5, 2.5)
    ctx.fillStyle = '#13141b'
    ctx.font = 'bold 62px Arial'
    ctx.fillText(text, 192, 44, 296)
  })
  plates.set(seed, new T.MeshBasicMaterial({ map, color: 0xe6e6e6 }))
  return plates.get(seed)
}

export function civilian(color, type) {
  const kind = kinds[type]
  const group = new T.Group()
  const paintwork = lacquer(color)
  const { parts, lamps, section, nose, tail } = kind.body ??= coachwork(kind)
  const skins = { paint: paintwork, glass, dark: rubber, alloy, white: running, red: ruby }
  for (const key in parts) mesh(group, parts[key], skins[key])
  const { radius, tread, axles, screen, hatch, van } = kind
  const width = z => along(kind.w, z)
  const roof = z => along(kind.top, z)
  const sill = z => along(kind.belt, z)

  // Dark tub behind the wheels and under the floor: the skin has no inside.
  body(group, rubber, [nose + 0.12, axles[0] - 0.5, axles[0] + 0.5, axles[1] - 0.5, axles[1] + 0.5, tail - 0.12].map(z =>
    [z, Math.min(0.62, width(z) - 0.17), along(kind.yb, z) - 0.01, Math.min(2 * radius + kind.gap + 0.05, sill(z) - 0.07)]))
  const [tyre, disc] = rolling(kind)
  for (const z of axles) {
    for (const side of [-1, 1]) {
      const x = side * (width(z) - 0.045 - tread / 2)
      mesh(group, tyre, rubber, x, radius, z).rotation.y = side < 0 ? Math.PI : 0
      mesh(group, disc, alloy, x, radius, z).rotation.y = side < 0 ? Math.PI : 0
    }
  }

  // Number plates, badges, mirrors and wipers.
  const front = section(nose)
  const back = section(tail)
  const number = registration(color + type * 7919)
  // Grilles, inset surrounds and lamp optics share the existing trim materials.
  const plateY = (front[2][1]+front[3][1])/2
  const rearY = (back[2][1]+back[3][1])/2+.01
  box(group, rubber, 0, plateY, nose, .545,.135,.012)
  box(group, rubber, van ? -.24 : 0, rearY, tail, .545,.135,.012)
  const intakeY = (front[1][1]+front[2][1])/2
  for (let i=-1;i<=1;i++) {
    box(group, i===1 && type===2 ? alloy : rubber,0,intakeY+i*.032,nose-.006,
      (type===1 ? .94 : .81)+i*.034,.017,.024)
  }
  mesh(group, new T.PlaneGeometry(0.5, 0.105), number, 0, (front[2][1] + front[3][1]) / 2, nose - 0.008).rotation.y = Math.PI
  mesh(group, new T.PlaneGeometry(0.5, 0.105), number, van ? -0.24 : 0, (back[2][1] + back[3][1]) / 2 + 0.01, tail + 0.008)
  mesh(group, new T.CircleGeometry(0.046, 10), alloy, 0, (front[3][1] + front[5][1]) / 2, nose - 0.006).rotation.y = Math.PI
  mesh(group, new T.CircleGeometry(0.046, 10), alloy, van ? -0.24 : 0, (back[3][1] + back[5][1]) / 2, tail + 0.006)
  for (const side of [-1, 1]) {
    const z = screen[0] + 0.27
    const x = side * (width(z) + 0.055)
    box(group, van ? rubber : paintwork, x, sill(z) + 0.075, z, 0.15, van ? 0.17 : 0.105, 0.09).rotation.y=side*.16
    box(group, alloy,x,sill(z)+.075,z+.046,.123,van ? .135 : .074,.009).rotation.y=side*.16
    box(group, rubber, x - side * 0.03, sill(z) + 0.02, z, 0.09, 0.03, 0.06)
    box(group, rubber, side * 0.26 - 0.16, roof(screen[0] + 0.05) + 0.022, screen[0] + 0.05, 0.5, 0.014, 0.026)
    box(group, ruby, side * back[1][0] * 0.62, back[1][1] + 0.06, tail + 0.003, 0.13, 0.026, 0.012)
    const corner=section(nose+.049)
    const lampY=(corner[4][1]+corner[5][1])*.5
    mesh(group,new T.CircleGeometry(.032,8),rubber,side*corner[4][0],lampY,nose+.038).rotation.y=Math.PI-side*1.03
    mesh(group,new T.CircleGeometry(.019,8),running,side*(corner[4][0]+.003),lampY,nose+.036).rotation.y=Math.PI-side*1.03
    // Hatch trim. The door seam of the van stays clear.
    if(!van) {
      box(group,ruby,side*back[4][0]*.783,back[4][1]+.016,tail+.002,.18,.019,.01)
      box(group,rubber,side*back[3][0]*.78,back[3][1]-.009,tail+.001,.221,.015,.009)
    }
  }
  for (const z of kind.handles) {
    const ring = section(z)
    for (const side of [-1, 1]) box(group, van ? rubber : paintwork, side * (ring[4][0] - 0.002), ring[4][1] + 0.035, z, 0.026, 0.028, 0.115)
  }
  // Third brake light, unlit; its glow belongs to the stop lamps.
  let third
  if (van) {
    third = [0, 1.795, tail + 0.004, 0.22, 0.026, 0.014]
    box(group, rubber, 0.2, 1.2, tail + 0.002, 0.012, 1.3, 0.008)
    box(group, paintwork, 0.2, 1.3, tail + 0.004, 0.1, 0.46, 0.008)
    box(group, rubber, 0.13, 0.97, tail + 0.012, 0.11, 0.032, 0.024)
    for (const side of [-1, 1]) {
      box(group, rubber, side * (width(0) + 0.004), 0.54, 0, 0.022, 0.075, 1.74)
      box(group, rubber, side * (width(1.5) - 0.023), 1.0, 1.49, 0.016, 0.024, 0.94)
    }
    for (const z of [-0.05, 0.85, 1.75]) {
      box(group, rubber, 0, roof(z) + 0.075, z, 1.56, 0.028, 0.05)
      for (const side of [-1, 1]) box(group, rubber, side * 0.7, roof(z) + 0.015, z, 0.04, 0.12, 0.05)
    }
  } else {
    const [end, base] = hatch
    third = [0, roof(end) - 0.012, end + 0.105, 0.32, 0.018, 0.012]
    if (kind.spoiler) {
      box(group, paintwork, 0, roof(end) - 0.006, end + 0.03, 2 * along(kind.tw, end) - 0.07, 0.03, 0.15).rotation.x = 0.1
      const z = base - 0.06
      box(group, rubber, 0.04, roof(z) + 0.022, z, 0.36, 0.014, 0.022)
    } else third = [0, roof(end + 0.07) + 0.012, end + 0.07, 0.3, 0.012, 0.03]
    box(group, rubber, 0, roof(end - 0.22) + 0.03, end - 0.22, 0.05, 0.04, 0.14)
    box(group, rubber, 0, back[2][1], tail, back[2][0] * 1.96, 0.009, 0.007)
    if (!kind.rails) box(group, alloy, 0.43, back[0][1] + 0.012, tail - 0.03, 0.1, 0.045, 0.1)
    if (kind.rails) {
      for (const side of [-1, 1]) {
        box(group, alloy, side * 0.565, roof(0.6) + 0.035, 0.67, 0.036, 0.028, 1.7)
        for (const z of [-0.1, 0.67, 1.44]) box(group, alloy, side * 0.565, roof(z) + 0.022, z, 0.036, 0.075, 0.09)
      }
    }
  }
  box(group, ruby, ...third)
  bake(group)
  shadow(group)

  const glowing = new T.Group()
  mesh(glowing, lamps.stop, braking)
  box(glowing, braking, third[0], third[1], third[2] + 0.002, third[3] + 0.004, third[4] + 0.004, third[5])
  const stop = bake(glowing).children[0]
  stop.castShadow = false
  stop.name = 'stop'
  group.add(stop)
  const corner = section(nose + 0.08)
  const rump = section(tail - 0.06)
  for (const side of [-1, 1]) {
    const indicator = new T.Group()
    indicator.name = side < 0 ? 'left' : 'right'
    group.add(indicator)
    mesh(indicator, lamps[side], amber)
    halo(indicator, side * corner[3][0], corner[3][1], nose + 0.02, 0xff8800, 1.15)
    halo(indicator, side * rump[3][0], rump[4][1], tail + 0.02, 0xff8800, 1.15)
    const z = screen[0] + 0.27
    box(indicator, amber, side * (width(z) + 0.13), sill(z) + 0.08, z - 0.03, 0.03, 0.03, 0.05)
  }
  const beams = new T.Group()
  beams.name = 'beams'
  group.add(beams)
  for (const side of [-1, 1]) {
    halo(beams, side * corner[4][0] * 0.92, corner[4][1], nose - 0.04, 0xfff1d0, 1.7)
    halo(beams, side * rump[4][0] * 0.94, rump[van ? 5 : 4][1], tail + 0.05, 0xff2010, 0.85)
  }
  pool(beams, 0, -8.5, 5.2, 13, 0xffe9bd, 0.34)
  return group
}

// Patch of light a car throws on the road ahead.
const spread = texture(64, 128, ctx => {
  // An ellipse that fades out before the edges of the quad, without a hard cut near the bumper.
  ctx.translate(32, 64)
  ctx.scale(0.5, 1)
  const g = ctx.createRadialGradient(0, 0, 2, 0, 0, 64)
  g.addColorStop(0, '#ffffffff')
  g.addColorStop(0.53, '#ffffff70')
  g.addColorStop(1, '#ffffff00')
  ctx.fillStyle = g
  ctx.fillRect(-64, -64, 128, 128)
})
export function pool(parent, x, z, width, length, color, opacity) {
  const material = new T.MeshBasicMaterial({
    map: spread, color, transparent: true, opacity, depthWrite: false, blending: T.AdditiveBlending,
    polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6
  })
  const patch = mesh(parent, new T.PlaneGeometry(width, length), material, x, 0.06, z)
  patch.rotation.x = -Math.PI / 2
  return patch
}
