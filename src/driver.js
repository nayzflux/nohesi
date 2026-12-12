import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mesh, box, bake, texture, label } from './graphics.js'

const leather = 0x20212a
const suede = 0x30313e
const rubber = 0x101117
const yellow = 0xffc21b
const silver = new T.MeshStandardMaterial({ color: 0x95969f, metalness: 0.6, roughness: 0.39 })
const radius = 0.18

function pad(parent, color, x, y, z, width, height, depth, rounding) {
  const geo = new RoundedBoxGeometry(width, height, depth, 2, rounding)
  return mesh(parent, geo, color, x, y, z)
}

function cord(parent, color, size, points) {
  const curve = new T.CatmullRomCurve3(points.map(point => new T.Vector3(...point)))
  return mesh(parent, new T.TubeGeometry(curve, 16, size, 10), color)
}

function knob(parent, color, x, y, z, size, depth) {
  const shape = new T.CylinderGeometry(size, size, depth, 36)
  const part = mesh(parent, shape, color, x, y, z)
  part.rotation.x = Math.PI / 2
  return part
}

function crest(parent) {
  const map = texture(192, 240, ctx => {
    ctx.beginPath()
    ctx.moveTo(6, 14)
    ctx.quadraticCurveTo(96, -8, 186, 14)
    ctx.bezierCurveTo(184, 159, 177, 201, 96, 238)
    ctx.bezierCurveTo(15, 201, 8, 159, 6, 14)
    ctx.fillStyle = '#e9b64c'
    ctx.fill()
    ctx.clip()
    ctx.fillStyle = '#15141c'
    ctx.font = '900 30px Arial'
    ctx.textAlign = 'center'
    ctx.fillText('PORSCHE', 96, 44)
    for (let i = 0; i < 8; i++) {
      ctx.fillStyle = i % 2 ? '#ba211e' : '#1a1215'
      ctx.fillRect(i < 4 ? 98 : 14, 53 + i * 19, 80, 16)
    }
    ctx.fillStyle = '#e9b64c'
    ctx.fillRect(61, 88, 70, 77)
    ctx.fillStyle = '#1c1821'
    ctx.font = 'bold 68px serif'
    ctx.fillText('♞', 96, 149)
  })
  const badge = new T.MeshBasicMaterial({ map, transparent: true })
  mesh(parent, new T.PlaneGeometry(0.038, 0.0475), badge, 0, 0.008, 0.034)
}

function steeringWheel() {
  const wheel = new T.Group()
  mesh(wheel, new T.TorusGeometry(radius, 0.018, 20, 112), leather)
  const stripe = new T.TorusGeometry(radius, 0.0187, 24, 8, 0.1)
  mesh(wheel, stripe, yellow).rotation.z = Math.PI / 2 - 0.05
  // A stitched seam follows the inside face of the rim.
  const stitch = new T.TorusGeometry(0.168, 0.0007, 6, 3, 0.028)
  for (let i = 0; i < 112; i++) {
    mesh(wheel, stitch, yellow, 0, 0, 0.0136).rotation.z = i * Math.PI / 56
  }
  for (const side of [-1, 1]) {
    const x = side * 0.104
    pad(wheel, leather, side * 0.171, 0.008, 0, 0.048, 0.105, 0.042, 0.02)
    pad(wheel, silver, x, -0.005, -0.009, 0.136, 0.053, 0.019, 0.009).rotation.z = side * 0.12
    pad(wheel, rubber, x, -0.002, 0, 0.12, 0.043, 0.018, 0.008).rotation.z = side * 0.12
    // Aluminium shift paddle, visible behind the spokes.
    pad(wheel, silver, side * 0.13, 0.027, -0.044, 0.035, 0.128, 0.011, 0.005).rotation.z = side * 0.14
    label(wheel, side > 0 ? '+' : '−', side * 0.124, 0.068, -0.037, 0.071, 0.021, '#14151b')
    knob(wheel, silver, x, 0, 0.012, 0.014, 0.007)
    knob(wheel, suede, x, 0, 0.016, 0.012, 0.004)
    pad(wheel, silver, x, 0, 0.02, 0.007, 0.017, 0.005, 0.002)
    knob(wheel, side > 0 ? 0xb51b15 : leather, side * 0.135, 0.006, 0.013, 0.007, 0.005)
    pad(wheel, silver, side * 0.025, -0.11, -0.01, 0.018, 0.14, 0.018, 0.006).rotation.z = -side * 0.2
  }
  knob(wheel, rubber, 0, -0.005, 0, 0.058, 0.04)
  knob(wheel, leather, 0, -0.005, 0.022, 0.054, 0.02)
  mesh(wheel, new T.TorusGeometry(0.054, 0.0016, 8, 64), silver, 0, -0.005, 0.029)
  crest(wheel)
  return bake(wheel)
}

// Model the right hand in the grip's local frame and mirror it for the left.
// The fingertips wrap behind the rim, the thumb crosses its front face.
function glove() {
  const hand = new T.Group()
  pad(hand, rubber, 0.026, 0, 0.012, 0.062, 0.093, 0.062, 0.027)
  pad(hand, suede, 0.018, -0.006, 0.031, 0.065, 0.088, 0.043, 0.02)
  const lengths = [0.015, 0.022, 0.024, 0.021]
  for (let i = 0; i < 4; i++) {
    const y = i * 0.0205 - 0.026
    const finger = lengths[i]
    cord(hand, i % 2 ? leather : 0x292a36, 0.0105, [
      [0.033, y, 0.025], [0.034, y, -0.006], [0.013, y, -0.026],
      [-0.013, y, -0.025], [-finger, y, -0.009]
    ])
    pad(hand, leather, 0.022, y, 0.042, 0.035, 0.018, 0.012, 0.005)
  }
  cord(hand, suede, 0.015, [
    [0.013, -0.027, 0.034], [-0.015, -0.022, 0.031],
    [-0.032, 0.002, 0.02], [-0.03, 0.022, 0.007], [-0.022, 0.027, -0.009]
  ])
  cord(hand, 0xb8bbc7, 0.0017, [
    [0, -0.026, 0.047], [-0.022, -0.013, 0.04], [-0.033, 0.006, 0.031], [-0.032, 0.022, 0.021]
  ])
  pad(hand, rubber, 0.014, -0.009, 0.051, 0.044, 0.056, 0.008, 0.004)
  for (const y of [-0.017, -0.003]) {
    box(hand, yellow, 0.014, y, 0.056, 0.033, 0.007, 0.002).rotation.z = 0.44
  }
  cord(hand, 0x7d7e8d, 0.0014, [
    [0.005, 0.038, 0.048], [0.031, 0.032, 0.05],
    [0.041, 0.006, 0.046], [0.037, -0.032, 0.046]
  ])
  return bake(hand)
}

function sleeve() {
  const arm = new T.Group()
  // The sleeve runs down local Y from the wrist (0) to the elbow (-1).
  mesh(arm, new T.CylinderGeometry(0.036, 0.059, 1, 24), suede, 0, -0.5)
  for (const angle of [0.13, 0.33]) {
    const stripe = new T.CylinderGeometry(0.0401, 0.0602, 0.85, 6, 1, true, angle, 0.12)
    mesh(arm, stripe, yellow, 0, -0.575)
  }
  for (const [y, height, size, color] of [
    [-0.08, 0.16, 0.04, rubber],
    [-0.15, 0.016, 0.041, yellow],
    [-0.03, 0.012, 0.041, 0xd0d0da],
    [-0.21, 0.068, 0.043, leather]
  ]) {
    mesh(arm, new T.CylinderGeometry(size, size, height, 24), color, 0, y)
  }
  return bake(arm)
}

export function createDriver(parent) {
  const column = new T.Group()
  column.position.set(0, -0.258, -0.391)
  column.rotation.x = -0.24
  parent.add(column)
  const wheel = steeringWheel()
  column.add(wheel)
  const hand = glove()
  const arm = sleeve()
  const down = new T.Vector3(0, -1, 0)
  const arms = []
  for (const side of [-1, 1]) {
    const grip = hand.clone()
    const forearm = arm.clone()
    const wrist = new T.Object3D()
    const elbow = new T.Vector3(side * 0.325, -0.427, -0.045)
    grip.position.set(side * radius * Math.cos(0.29), radius * Math.sin(0.29), 0)
    grip.rotation.z = side * 0.29
    grip.scale.x = side
    wrist.position.set(0.029, -0.048, 0.023)
    grip.add(wrist)
    wheel.add(grip)
    parent.add(forearm)
    arms.push({ wrist, forearm, elbow })
  }
  const direction = new T.Vector3()
  return car => {
    wheel.rotation.z = -1.04 * Math.tanh(car.steer * 8.3)
    for (const { wrist, forearm, elbow } of arms) {
      wrist.getWorldPosition(forearm.position)
      direction.subVectors(elbow, forearm.position)
      forearm.scale.y = direction.length()
      forearm.quaternion.setFromUnitVectors(down, direction.normalize())
    }
  }
}
