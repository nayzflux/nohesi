import {
  beginSuspension, finishSuspension, supportHull, mass, gravity, wheelbase, track, radius, frontArm, rearArm
} from './chassis.js'

export const clamp = (value, min, max) => Math.min(max, Math.max(min, value))
export const smooth = (from, to, rate, dt) => to + (from - to) * Math.exp(-rate * dt)
export const step = 1 / 240

// Scale the footprint and the visible car together. Engine and tyre forces
// stay in real vehicle units, independent of the map's gameplay scale.
export const vehicleScale = 0.84
export const playerHalfWidth = 1.035 * vehicleScale
export const playerHalfLength = 2.32 * vehicleScale
export const trafficHalfWidth = 0.9 * vehicleScale
export const trafficHalfLength = 2.15 * vehicleScale

const inertia = 1.75
const gearLimits = [75, 120, 166, 207, 246, 282, 300]
const engineForce = [15100, 12600, 8450, 6760, 5840, 5280, 4720]

function wheel(front, side) {
  return {
    front,
    x: side * track / 2,
    z: front ? frontArm : rearArm,
    preload: mass * gravity * (front ? -rearArm : frontArm) / (2 * wheelbase),
    omega: 0,
    slip: 0,
    scrub: 0,
    load: 0,
    angle: 0,
    travel: 0,
    verticalSpeed: 0
  }
}

export function createCar() {
  return {
    x: 0, z: 0, yaw: 0,
    vy: 0, pitchRate: 0, rollRate: 0,
    tumbled: false, roof: false,
    speed: 0, lateral: 0, yawRate: 0,
    ax: 0, ay: 0, steer: 0, steerVelocity: 0, rpm: 950,
    gear: 1, shiftTime: 0, reverseTime: 0,
    throttle: 0, brakePressure: 0, brakeHeat: 0,
    braking: false, absActive: false, tcActive: false,
    wheels: [wheel(true, -1), wheel(true, 1), wheel(false, -1), wheel(false, 1)]
  }
}

function transmission(car, throttle, dt) {
  const speed = Math.abs(car.speed) * 3.6
  const oldGear = car.gear
  if (speed > gearLimits[car.gear - 1] * 0.98 && car.gear < 7) {
    car.gear++
  }
  if (car.gear > 1 && speed < gearLimits[car.gear - 2] * 0.84) {
    car.gear--
  }
  if (oldGear !== car.gear) car.shiftTime = 0.085
  car.shiftTime = Math.max(0, car.shiftTime - dt)
  const fraction = speed / gearLimits[car.gear - 1]
  const target = Math.max(950 + throttle * 2650, fraction * 9000)
  car.rpm = smooth(car.rpm, Math.min(9050, target), 22, dt)
  if (car.shiftTime || fraction > 1.01) return 0
  return throttle * engineForce[car.gear - 1] * (0.9 + 0.1 * Math.sin(fraction * Math.PI))
}

// Critically damped steering column. The exact solution preserves the angular
// velocity when the driver reverses direction, even at low frame rates.
function steer(car, input, enabled, dt, assist) {
  // Extra lock for tight city turns eases away between 15 and 60 km/h.
  // Keep the calibrated wheel linear in its central half for small corrections.
  const ramp = clamp((Math.abs(car.speed) - 4) / 12.5, 0, 1)
  const city = 1 - ramp * ramp * (3 - 2 * ramp)
  const lock = input.wheel ? Math.max(0, 2 * Math.abs(input.steer) - 1) : 1
  const limit = input.wheel ? 0.53 : 0.52 / (1 + car.speed ** 2 * 0.014) + 0.006
  let target = input.steer * (limit + 0.175 * city * lock)
  // Keyboard and gamepad cannot reach opposite lock in time: once the body
  // slides, the front wheels are turned towards the direction of travel.
  car.catching = 0
  if (assist && !input.wheel && car.speed > 7) {
    const slide = Math.atan2(car.lateral, car.speed)
    car.catching = clamp((Math.abs(slide) - 0.07) / 0.13, 0, 1)
    // Aim along the path of the front axle: the yaw rate is part of it, so the
    // correction unwinds as the tail comes back instead of flicking the other way.
    const path = Math.atan2(car.lateral + car.yawRate * frontArm, car.speed)
    const stop = Math.max(0.5, Math.abs(target))
    target = clamp(target * (1 - 0.6 * car.catching) + car.catching * path, -stop, stop)
  }
  if (!enabled) {
    car.steer = target
    car.steerVelocity = 0
    return
  }

  const response = input.analog ? 46 : car.catching ? 34 : (input.steer ? 16 : 20) + 8 * city
  const error = car.steer - target
  const momentum = car.steerVelocity + response * error
  const decay = Math.exp(-response * dt)
  car.steer = target + (error + momentum * dt) * decay
  car.steerVelocity = (car.steerVelocity - response * momentum * dt) * decay
}

// Positive lateral forces and yaw turn right. Distances are in metres, time in seconds.
export function drive(car, input, aids, dt = step, grip = 1, ground) {
  const velocity = Math.abs(car.speed)
  const speedSign = Math.sign(car.speed)
  steer(car, input, aids.steeringInertia !== false, dt, aids.catch !== false)
  car.throttle = smooth(car.throttle, input.gas, input.gas > car.throttle ? 15 : 24, dt)
  if (car.throttle < 0.001) car.throttle = 0
  const canReverse = !input.wheel || input.keyboardBrake
  if (input.brake > 0.5 && car.speed < 0.3 && !input.gas && canReverse) {
    car.reverseTime += dt
  } else {
    car.reverseTime = 0
  }
  const reversing = car.reverseTime > 0.55
  car.brakePressure = smooth(car.brakePressure, reversing ? 0 : input.brake, 54, dt)
  const brake = car.brakePressure
  car.brakeHeat = clamp(car.brakeHeat + (brake * velocity * 0.005 - car.brakeHeat * 0.11) * dt, 0, 1)
  car.braking = brake > 0.04
  // On a keyboard a driver often starts braking before releasing the gas.
  // Cut engine torque progressively and fully disengage on a firm stop.
  let power = transmission(car, car.throttle, dt) * Math.max(0, 1 - 1.6 * brake)
  // Stability control: past a moderate slip angle it trims the throttle and
  // brakes one side to pull the yaw rate back to what the steering asks for.
  const slide = velocity > 7 ? Math.atan2(car.lateral, velocity) * speedSign : 0
  // Without the electronics the chassis still damps its own rotation, more weakly.
  const stability = clamp((Math.abs(slide) - 0.1) / 0.16, 0, 1) * (aids.tc ? 1 : aids.catch !== false ? 0.42 : 0)
  if (aids.tc && power > 0) power *= 1 - 0.75 * stability
  if (reversing && car.speed > -9) power = -5800 * input.brake
  if (!reversing && car.speed > 1) {
    power -= (1 - car.throttle) * (190 + car.rpm * 0.067) * Math.min(1, car.speed / 4)
  }

  // In the air the tyres push on nothing; on earth they grip less and drag.
  const frame = beginSuspension(car, dt, vehicleScale)
  const contact = car.air ? 0 : Math.min(1, car.contact ?? 1)
  const soft = car.soft || 0
  const drag = -0.59 * car.speed * velocity -
    (mass * gravity * (car.grade || 0) + (192 + 640 * soft) * Math.tanh(car.speed)) * contact
  let longitudinal = drag
  let lateral = 0
  let torque = 0
  car.tcActive = false
  car.absActive = false
  const steerTangent = Math.tan(car.steer)
  for (const w of car.wheels) {
    // Inside and outside front tyres follow different radii (Ackermann).
    const angle = w.front ? Math.atan2(steerTangent, 1 - w.x * steerTangent / wheelbase) : 0
    w.steer = angle
    let driveTorque = w.front ? 0 : power * radius / 2
    const rimSpeed = Math.abs(w.omega * radius)
    if (rimSpeed * 3.6 > gearLimits[car.gear - 1] * 1.1) driveTorque = 0
    let brakeTorque = brake * (w.front ? 3150 : 2110)
    if (!w.load) {
      // An airborne wheel can free-spin or lock, but contributes no force,
      // yaw torque, ABS pulsation or skid effects to the chassis.
      const free = w.omega + driveTorque * dt / inertia
      w.omega = Math.sign(free) * Math.max(0, Math.abs(free) - brakeTorque * dt / inertia)
      w.angle += w.omega * dt
      w.scrub = w.slip = 0
      continue
    }
    const limit = grip * (1 - 0.3 * (w.soft ?? soft)) * 1.28 * w.load * (w.load / w.preload) ** -0.1
    const cos = Math.cos(angle)
    const sin = Math.sin(angle)
    const forward = car.speed - car.yawRate * w.x
    const right = car.lateral + car.yawRate * w.z
    const along = forward * cos + right * sin
    const across = right * cos - forward * sin
    const reference = Math.max(3, Math.abs(along))
    const slipAngle = Math.atan2(across, reference)
    const slip = (w.omega * radius - along) / reference
    if (aids.tc && !w.front && (power > 0 || reversing)) {
      const target = 0.092 - Math.max(0, slip * Math.sign(power) - 0.09)
      const allowed = limit * radius * clamp(target * 11.6, 0, 1.04)
      if (Math.abs(driveTorque) > allowed) {
        driveTorque = Math.sign(power) * allowed
        car.tcActive = true
      }
    }
    // Implicit wheel slip keeps contact stable at walking speed. Both forces share one grip budget.
    const stiffness = 12 * limit / reference
    const freeOmega = w.omega + driveTorque * dt / inertia
    // Predict the brake pressure that will leave this wheel at peak slip.
    // Releasing each caliper completely on alternate ticks made the car
    // weave when the left and right tyres went out of phase on a hard stop.
    const bite = 1 + .21 * brake
    if (aids.abs && brake && velocity > 2 && along * speedSign > 0) {
      const target = (along - speedSign * .105 * reference) / radius
      const available = limit * bite * radius + speedSign * (freeOmega - target) * inertia / dt
      if (available < brakeTorque) {
        brakeTorque = Math.max(0, available)
        car.absActive = true
      }
    }
    const brakeSign = Math.sign(freeOmega || along)
    const desiredOmega = freeOmega - brakeSign * brakeTorque * dt / inertia
    const demand = (desiredOmega * radius - along) * stiffness / (1 + stiffness * radius ** 2 * dt / inertia)
    // The tyre keeps most of its side force past the peak, so a slide can be caught.
    const cornering = -limit * Math.tanh(slipAngle * 10) * (1 - 0.11 * clamp((Math.abs(slipAngle) - 0.17) * 3, 0, 1))
    const sliding = clamp((Math.abs(slip) - 0.16) / 0.7, 0, 1)
    const availableGrip = limit * (1 - 0.19 * sliding)
    // Longitudinal braking has more bite than cornering. The two axes still
    // share a single friction ellipse, scaled by the surface and wheel load.
    const scale = availableGrip > 0
      ? Math.max(1, Math.hypot(demand * along < 0 ? demand / bite : demand, cornering) / availableGrip)
      : 1
    const fx = demand / scale
    const fy = cornering / scale
    const rolling = freeOmega - fx * radius * dt / inertia
    w.omega = Math.sign(rolling) * Math.max(0, Math.abs(rolling) - brakeTorque * dt / inertia)
    w.angle += w.omega * dt
    w.slip = Math.max(Math.abs(slipAngle), Math.abs(slip))
    const skidSpeed = Math.hypot(across, w.omega * radius - along)
    const scrub = clamp((w.slip - 0.094) * 4.3, 0, 1) * Math.min(1, skidSpeed / 4)
    w.scrub = smooth(w.scrub, scrub, scrub > w.scrub ? 23 : 8, dt)
    const forceZ = fx * cos - fy * sin
    const forceX = fy * cos + fx * sin
    longitudinal += forceZ
    lateral += forceX
    torque += w.z * forceX - w.x * forceZ
  }

  finishSuspension(car, frame, longitudinal - drag, lateral, dt, vehicleScale)
  car.ax = smooth(car.ax, longitudinal / mass, 16, dt)
  car.ay = smooth(car.ay, lateral / mass, 16, dt)
  if (car.air) {
    // In flight yaw rotates the frame, not the trajectory. Transform the
    // velocity exactly, including sideslip, without steering intervention.
    const angle = car.yawRate * dt
    const c = Math.cos(angle), s = Math.sin(angle)
    const speed = car.speed
    const drag = 1 / (1 + .59*Math.hypot(speed,car.lateral)*dt/mass)
    car.speed = drag*(speed*c + car.lateral*s)
    car.lateral = drag*(car.lateral*c - speed*s)
    car.yaw += angle
    car.x += (Math.sin(car.yaw) * car.speed + Math.cos(car.yaw) * car.lateral) * dt
    car.z += (-Math.cos(car.yaw) * car.speed + Math.sin(car.yaw) * car.lateral) * dt
    if (car.hullTime) supportHull(car, dt, vehicleScale, ground)
    return
  }
  car.speed += (longitudinal / mass + car.lateral * car.yawRate) * dt
  car.lateral += (lateral / mass - car.speed * car.yawRate) * dt
  if (stability && contact) {
    const wanted = clamp(car.speed * Math.tan(car.steer) / wheelbase, -11 / velocity, 11 / velocity)
    torque -= 2050 * 3.4 * stability * (car.yawRate - wanted)
  }
  // On a very fast straight, damp tiny differences in left/right brake
  // load. Release this intervention as soon as the driver turns in.
  if (aids.tc && velocity > 40 && brake && contact) {
    const straight = Math.max(0, 1 - Math.abs(car.steer) * 100)
    torque -= 7000 * car.yawRate * brake * straight * Math.min(1, contact, (velocity-40)/15)
  }
  car.yawRate += torque / 2050 * dt
  if (contact && velocity < 0.12 && !power && Math.abs(car.lateral) < 0.1) {
    car.speed = 0
    for (const w of car.wheels) w.omega = 0
  }
  car.yaw += car.yawRate * dt
  car.x += (Math.sin(car.yaw) * car.speed + Math.cos(car.yaw) * car.lateral) * dt
  car.z += (-Math.cos(car.yaw) * car.speed + Math.sin(car.yaw) * car.lateral) * dt
  if (car.hullTime) supportHull(car, dt, vehicleScale, ground)
}
