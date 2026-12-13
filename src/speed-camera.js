import { clamp, smooth } from './physics.js'

// Exact step of a critically damped spring. Changes of load keep the
// current camera velocity, including when switching straight to the brakes.
function spring(response) {
  let value
  let velocity = 0

  return function follow(target, dt) {
    if (value === undefined) value = target
    const error = value - target
    const momentum = velocity + response * error
    const decay = Math.exp(-response * dt)
    value = target + (error + momentum * dt) * decay
    velocity = (velocity - response * momentum * dt) * decay
    return value
  }
}

export function createSpeedCamera() {
  const followSpeed = spring(15)
  const followLoad = spring(11)
  let rewind = 0

  return function update(car, mode, aspect, dt, enabled, rewinding) {
    const velocity = Math.abs(car.speed)
    const speed = followSpeed(velocity, dt)
    const acceleration = car.ax / (car.ax > 0 ? 8 : 12)
    // Let the spring settle as the car stops, even if the driver holds
    // the brake. The load comes from the tyres, not the pedal position.
    const moving = clamp(velocity / 8, 0, 1)
    const load = followLoad(clamp(acceleration, -1, 1) * moving, dt)
    rewind = smooth(rewind, rewinding ? 8 : 0, 6, dt)

    // Open the lens early, then ease towards the maximum around 300 km/h.
    const x = clamp(speed / 85, 0, 1)
    const pace = x * (1.15 + 0.7 * x - 0.85 * x ** 2)
    const stretch = enabled ? pace : 0
    const push = enabled ? load : 0
    const burst = Math.max(0, push) * clamp(speed / 28, 0, 1)
    const rush = enabled ? clamp((pace - 0.15) * 1.18 + burst * 0.24, 0, 1) : 0

    // The cockpit is a second perspective pass. Move within the seat
    // and leave more space for the instruments on narrow screens.
    if (mode === 3) {
      const base = clamp(2 * Math.atan(1.02 / aspect) * 180 / Math.PI, 60, 84)
      return {
        fov: Math.min(96, base + 17 * stretch + 4 * push + rewind),
        back: 0.065 * push,
        height: -0.024 * push,
        tilt: -0.122 + 0.036 * push,
        rush
      }
    }

    const narrow = Math.max(0, 1.37 - aspect)
    const base = 51 + narrow * 23
    const fov = Math.min(96, base + 32 * stretch + 6 * push + rewind)
    if (mode === 2) {
      return {
        fov,
        back: -0.75 + 0.14 * push,
        height: 1.24 - 0.055 * push,
        tilt: -0.035 + 0.042 * push,
        rush
      }
    }

    // Shorten the boom as the lens widens to keep the car readable.
    // Under power it falls behind, then catches up on the brakes.
    const far = mode === 1
    const travel = 0.81 * push + 0.135 * push ** 2
    return {
      fov,
      back: (far ? 9.3 : 7) - 1.15 * stretch + travel,
      height: (far ? 3.7 : 2.53) - 0.14 * push,
      tilt: (far ? -0.213 : -0.158) + 0.043 * stretch + 0.052 * push,
      rush
    }
  }
}
