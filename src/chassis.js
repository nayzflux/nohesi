// The city's ground queries supply the contact patches. Integrate the three
// remaining chassis degrees of freedom here, in the same step as the tyres.
export const mass = 1450
export const gravity = 9.81
export const wheelbase = 2.46
export const frontArm = 1.49
export const rearArm = frontArm - wheelbase
export const track = 1.64
export const radius = 0.34
const centreHeight = 0.43
const pitchInertia = 1900
const rollInertia = 520
const middle = (frontArm + rearArm) / 2
const extension = 0.11
const stop = 0.12

// groundY is a 120 Hz sample in world metres. Spread each change across
// both 240 Hz solves so a steady grade produces a steady damper velocity.
function roadHeight(car, wheel, sampled, dt) {
  let ground = sampled ? wheel.groundY : 0
  // A probe that misses the lip of an underpass can pick up the terrain
  // above the tunnel. A surface higher than the body cannot support its
  // tyres. Keep the last reachable height while the wall solver runs.
  if (ground > car.y + 0.8) ground = wheel.surfaceY ?? car.y
  const previous = wheel.surfaceY ?? ground
  const y = car.midSample ? (ground + previous) * 0.5 : ground
  wheel.surfaceY = y
  wheel.surfaceRate = (y - previous) / dt
  if (!car.rumble) return y
  const phase = car.x * 0.83 + car.z * 1.21 + wheel.x * 2.3 + wheel.z * 1.7
  const texture = Math.sin(phase * 1.9) + Math.sin(phase * 0.67 + 1.3)
  return y + texture * 0.008 * car.rumble * Math.min(1, Math.abs(car.speed) / 18)
}

function suspension(wheel, travel, compression) {
  if (travel < -extension) {
    wheel.travel = -extension
    wheel.verticalSpeed = 0
    return 0
  }
  wheel.travel = Math.min(stop, travel)
  wheel.verticalSpeed = compression
  const rate = wheel.front ? 78000 : 94000
  const bump = Math.max(0, wheel.travel - 0.085)
  const spring = wheel.preload + rate * wheel.travel + 450000 * bump
  // Digressive damping limits the impulse at sharp kerbs. Springs and
  // dampers can unload a tyre completely, but never pull on the ground.
  const damper = 8200 * 2.5 * Math.tanh(compression / 2.5)
  return Math.max(0, spring + damper)
}

export function beginSuspension(car, dt, scale) {
  const [fl, fr, rl, rr] = car.wheels
  const sampled = fl.groundY !== undefined
  const detached = !sampled && car.contact === 0
  car.midSample = !car.midSample
  for (const w of car.wheels) w.patchY = roadHeight(car, w, sampled, dt)
  car.groundY = (fl.patchY + fr.patchY + rl.patchY + rr.patchY) / 4
  car.y ??= car.groundY
  // Recoveries and spawns inherit the plane through the four patches,
  // without moving a car which is actually above the road.
  if (car.pitch === undefined) {
    const slope = (fl.patchY + fr.patchY - rl.patchY - rr.patchY) / (2 * wheelbase * scale)
    const bank = (fr.patchY + rr.patchY - fl.patchY - rl.patchY) / (2 * track * scale)
    car.pitch = Math.atan(Math.abs(slope) < 0.5 ? slope : 0)
    car.roll = Math.atan(Math.abs(bank) < 0.5 ? bank : 0)
  }
  const pitch = Math.tan(car.pitch), roll = Math.tan(car.roll)
  const downforce = 1.32 * car.speed ** 2
  // The headless handling track can supply an imposed vertical acceleration.
  // In the city the measured wheel heights already contain crests and dips.
  const weight = mass * (gravity + (sampled ? 0 : car.heave || 0))
  const frame = { lift:-weight - downforce, pitch:-0.295 * downforce, roll:0, slope:pitch }
  car.grounded = 0
  let total = 0
  for (const w of car.wheels) {
    // The map and body mesh are scaled, the lever arms and forces are in
    // vehicle units. The mass centre sits aft of the visual midpoint.
    const mount = car.y + scale * ((w.z - middle) * pitch + w.x * roll)
    const rate = car.vy + scale * (w.z * car.pitchRate * (1 + pitch*pitch) +
      w.x * car.rollRate * (1 + roll*roll))
    w.load = suspension(w, detached ? -1 : w.patchY - mount, w.surfaceRate - rate)
    if (!w.load) continue
    car.grounded++
    total += w.load
    frame.pitch += w.z * w.load
    frame.roll += w.x * w.load
  }
  frame.lift += total
  car.air = car.grounded === 0
  if (sampled) car.contact = Math.min(1.4, total / (mass * gravity))
  return frame
}

export function finishSuspension(car, frame, traction, lateral, dt, scale) {
  // The contact patches are below the centre of mass. Acceleration lifts
  // the nose, and a right turn loads the left suspension.
  car.pitchRate += (frame.pitch + centreHeight * traction) * dt / pitchInertia
  car.rollRate += (frame.roll + centreHeight * lateral) * dt / rollInertia
  car.vy += frame.lift * dt / mass
  car.pitch += car.pitchRate * dt
  car.roll += car.rollRate * dt
  // The horizontal collision solver models an upright car. Limit rotation
  // on a drop without accumulating angular speed against the limit.
  if (Math.abs(car.pitch) > 0.65) {
    car.pitch = Math.sign(car.pitch) * 0.65
    car.pitchRate = 0
  }
  if (Math.abs(car.roll) > 0.65) {
    car.roll = Math.sign(car.roll) * 0.65
    car.rollRate = 0
  }
  car.y += car.vy * dt + scale * middle * (Math.tan(car.pitch) - frame.slope)
  // Last resort for an impact faster than the bump stops can absorb. A
  // single high sample (e.g. the upper road at a portal) cannot lift the car.
  const [fl, fr, rl, rr] = car.wheels
  const floor = Math.min(fl.patchY + rr.patchY, fr.patchY + rl.patchY) / 2 - 0.095
  if (car.y < floor) {
    car.y = floor
    car.vy = Math.max(0, car.vy)
  }
}
