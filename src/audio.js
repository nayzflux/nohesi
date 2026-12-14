import idle from './sounds/idle.wav?inline'
import load from './sounds/load.wav?inline'
import redline from './sounds/redline.wav?inline'
import clang from './sounds/impactMetal_heavy_001.ogg?inline'
import dent from './sounds/impactPlate_heavy_002.ogg?inline'
import glass from './sounds/impactGlass_heavy_000.ogg?inline'
import thump from './sounds/impactPunch_heavy_002.ogg?inline'
import { clamp } from './physics.js'
import { tunnel, trafficPose } from './road.js'

const samples = { idle, load, redline, clang, dent, glass, thump }
const unit = value => clamp(value, 0, 1)

export function engine() {
  let context
  let master
  let motor
  let echo
  let noise
  let lastImpact
  let lastHonk = 0
  let klaxon
  let wail
  let lastFlash
  let lastGear = 1
  let wasRewinding = false
  let ready = false
  const clips = {}
  const layers = {}

  function layer(name, buffer, destination, kind, frequency, q) {
    const source = context.createBufferSource()
    source.buffer = buffer
    source.loop = true
    const gain = context.createGain()
    gain.gain.value = 0
    const filter = context.createBiquadFilter()
    filter.type = kind
    filter.frequency.value = frequency
    filter.Q.value = q
    source.connect(filter).connect(gain).connect(destination)
    source.start(0, Math.random() * buffer.duration)
    layers[name] = { source, gain, filter }
  }

  async function start() {
    if (context) {
      if (context.state === 'suspended') context.resume()
      return
    }
    context = new AudioContext()
    const limiter = context.createDynamicsCompressor()
    limiter.threshold.value = -10
    limiter.ratio.value = 6
    master = context.createGain()
    master.gain.value = 0
    master.connect(limiter).connect(context.destination)
    motor = context.createBiquadFilter()
    motor.type = 'lowpass'
    motor.connect(master)
    const delay = context.createDelay()
    delay.delayTime.value = 0.119
    echo = context.createGain()
    echo.gain.value = 0
    motor.connect(delay).connect(echo).connect(master)
    echo.connect(delay)

    noise = context.createBuffer(1, context.sampleRate * 3, context.sampleRate)
    const data = noise.getChannelData(0)
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
    layer('asphalt', noise, master, 'lowpass', 480, 1.3)
    layer('rain', noise, master, 'bandpass', 3400, 0.58)
    layer('water', noise, master, 'lowpass', 260, 2)
    layer('foam', noise, master, 'bandpass', 1800, .52)
    layer('wind', noise, master, 'bandpass', 890, 0.63)
    layer('rubber', noise, master, 'bandpass', 980, 22)
    layer('squeal', noise, master, 'bandpass', 1840, 76)
    layer('pads', noise, master, 'bandpass', 3080, 95)
    layer('rewind', noise, master, 'bandpass', 770, 4)
    layer('pass', noise, master, 'bandpass', 465, 2.4)

    // Vite embeds local samples as data URLs so file:// works without a server.
    await Promise.all(Object.entries(samples).map(async ([name, url]) => {
      try {
        const response = await fetch(url)
        clips[name] = await context.decodeAudioData(await response.arrayBuffer())
      } catch {
        console.warn('Lecture audio indisponible pour ' + name)
      }
    }))
    for (const name of ['idle', 'load', 'redline']) {
      if (clips[name]) layer(name, clips[name], motor, 'highpass', 38, 0.6)
    }
    ready = true
  }

  function mix(name, level, rate, frequency) {
    const track = layers[name]
    if (!track) return
    const time = context.currentTime
    track.gain.gain.setTargetAtTime(level, time, 0.035)
    track.source.playbackRate.setTargetAtTime(rate, time, 0.025)
    if (frequency) track.filter.frequency.setTargetAtTime(frequency, time, 0.04)
  }

  // Two-tone horn of a civilian car, placed left or right of the driver.
  function honk(level, pitch, pan, long) {
    const time = context.currentTime
    const length = long ? 0.8 : 0.26
    const gain = context.createGain()
    const stereo = context.createStereoPanner()
    const filter = context.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = 2100
    stereo.pan.value = pan
    gain.gain.setValueAtTime(0, time)
    gain.gain.linearRampToValueAtTime(level, time + 0.02)
    gain.gain.setValueAtTime(level, time + length)
    gain.gain.linearRampToValueAtTime(0, time + length + 0.08)
    for (const note of [415, 523]) {
      const tone = context.createOscillator()
      tone.type = 'sawtooth'
      tone.frequency.value = note * pitch
      tone.connect(filter)
      tone.start(time)
      tone.stop(time + length + 0.12)
    }
    filter.connect(gain).connect(stereo).connect(master)
  }

  // The player's own horn sounds for as long as the key is held.
  function sound(on) {
    if (!klaxon) {
      klaxon = context.createGain()
      klaxon.gain.value = 0
      const filter = context.createBiquadFilter()
      filter.type = 'lowpass'
      filter.frequency.value = 2600
      for (const note of [392, 494]) {
        const tone = context.createOscillator()
        tone.type = 'sawtooth'
        tone.frequency.value = note
        tone.connect(filter)
        tone.start()
      }
      filter.connect(klaxon).connect(master)
    }
    klaxon.gain.setTargetAtTime(on ? 0.3 : 0, context.currentTime, 0.015)
  }

  // Two-tone siren of the nearest patrol car: fainter with distance, on the side it comes from.
  function siren(game, silent) {
    const p = game.police
    let level = 0, pan = 0
    if (p?.chase && !silent) {
      const { car } = game
      let nearest = Infinity
      for (const patrol of p.cars) {
        const dx = patrol.x - car.x, dz = patrol.z - car.z
        const distance = Math.hypot(dx, dz)
        if (distance >= nearest) continue
        nearest = distance
        pan = clamp((dx * Math.cos(car.yaw) + dz * Math.sin(car.yaw)) / 12, -0.8, 0.8)
      }
      level = 0.17 / (1 + nearest / 45)
    }
    if (!wail) {
      if (!level) return
      const tone = context.createOscillator()
      const filter = context.createBiquadFilter()
      const gain = context.createGain()
      const stereo = context.createStereoPanner()
      tone.type = 'square'
      filter.type = 'lowpass'
      filter.frequency.value = 1700
      gain.gain.value = 0
      tone.connect(filter).connect(gain).connect(stereo).connect(master)
      tone.start()
      wail = { tone, gain, stereo }
    }
    const time = context.currentTime
    wail.tone.frequency.setTargetAtTime(game.elapsed % 1.1 < 0.55 ? 435 : 580, time, 0.012)
    wail.gain.gain.setTargetAtTime(level, time, 0.09)
    wail.stereo.pan.setTargetAtTime(pan, time, 0.1)
  }

  function play(name, level, pitch, pan = 0, wait = 0) {
    if (!clips[name]) return
    const source = context.createBufferSource()
    const gain = context.createGain()
    const stereo = context.createStereoPanner()
    stereo.pan.value = pan
    source.buffer = clips[name]
    source.playbackRate.value = pitch
    gain.gain.value = level
    source.connect(gain).connect(stereo).connect(master)
    source.start(context.currentTime + wait)
  }

  function update(game, volume, rewinding, raining) {
    if (!ready) return
    const { car, impact, location } = game
    if (game.horn || klaxon) sound(game.horn && !rewinding && volume > 0)
    lastHonk = Math.min(lastHonk, game.elapsed)
    for (const h of game.honks || []) {
      if (h.time <= lastHonk || game.elapsed - h.time > 0.4 || rewinding) continue
      lastHonk = h.time
      const dx = h.x - car.x, dz = h.z - car.z
      const side = dx * Math.cos(car.yaw) + dz * Math.sin(car.yaw)
      honk(0.55 / (1 + Math.hypot(dx, dz) / 16), h.pitch, clamp(side / 10, -1, 1), h.long)
    }
    const speed = unit(Math.hypot(car.speed, car.lateral) / 80)
    const time = context.currentTime
    const rpm = car.rpm
    const throttle = car.throttle
    const high = unit((rpm - 5600) / 2400)
    const low = unit((3500 - rpm) / 1900)
    // Low displaced-water impact, followed by a hiss and a softer second
    // wash when the droplets fall back. The envelopes use the game clock.
    const wet=game.splash
    const age=wet?game.elapsed-wet.time:0
    const force=wet && !rewinding ? wet.energy : 0
    const surge=Math.exp(-3.2*age)
    const fall=Math.exp(-((age-1.05)**2)*9)
    mix('water',force*(2.15*surge+.24*fall),1,145+470*surge)
    mix('foam',force*(1-Math.exp(-age*15))*(.88*Math.exp(-age*2.7)+.21*fall),1,1150+1900*surge)
    const drive = rewinding ? 0.09 : wet ? Math.exp(-age*7) : 1
    const loadGain = (0.32 + throttle * 0.48) * drive * (car.shiftTime > 0 ? 0.42 : 1)
    master.gain.setTargetAtTime(volume * 1.45, time, 0.025)
    echo.gain.setTargetAtTime(tunnel(location.s) ? 0.4 : 0, time, 0.18)
    motor.frequency.setTargetAtTime(900 + rpm * (0.24 + 0.68 * throttle), time, 0.04)
    mix('idle', low * (0.42 + throttle * 0.3) * drive, clamp(rpm / 1100, 0.82, 2.8))
    mix('load', loadGain * Math.sqrt((1 - low) * (1 - high)), Math.max(0.26, rpm / 6240))
    mix('redline', loadGain * Math.sqrt(high), Math.max(0.5, rpm / 8200))

    const scrub = Math.max(...car.wheels.map(w => w.scrub)) * drive
    const braking = car.brakePressure * unit(speed * 8) * drive
    const modulation = Math.sin(time * 17) * 55 + Math.cos(time * 24) * 27
    mix('asphalt', Math.sqrt(speed) * 0.34 * drive, 1, 260 + speed * 285)
    const spray = raining && !tunnel(location.s) ? 0.095 + 0.24 * Math.sqrt(speed) : 0
    mix('rain', spray * drive, 1, 3300 - speed * 1100)
    mix('wind', speed ** 2 * 0.29 * drive, 1, 400 + speed * 620)
    mix('rubber', scrub * 1.65 + braking * 0.12, 1, 840 + speed * 470 + modulation)
    mix('squeal', scrub * 1.25, 1, 1500 + 500 * scrub + modulation * 1.7)
    mix('pads', braking * (0.26 + 0.64 * car.brakeHeat), 1, 2450 + speed * 1300)
    mix('rewind', rewinding ? 0.62 : 0, 1, 490 + 390 * Math.sin(time * 5) ** 2)
    let passing = 0
    for (const t of game.traffic) {
      const other = trafficPose(t)
      const gap = Math.hypot(car.x - other.x, car.z - other.z)
      if (gap >= 12) continue
      const closing = car.speed - t.direction * t.speed * Math.cos(car.yaw - other.yaw)
      passing = Math.max(passing, (1 - gap / 12) * unit(Math.abs(closing) / 32))
    }
    mix('pass', passing * 0.67 * drive, 1, 310 + 370 * passing)
    siren(game, rewinding || !volume)
    // The two clicks of a speed camera.
    const flash = game.police?.flash
    if (flash && flash !== lastFlash && game.elapsed - flash.time < 0.2 && !rewinding && volume) {
      play('thump', 0.7, 3.4)
      play('thump', 0.6, 3.9, 0, 0.24)
    }
    lastFlash = flash

    if (!rewinding && !wasRewinding && volume) {
      if (lastGear !== car.gear && car.shiftTime > 0) play('thump', 0.27, 1.6)
      if (impact && lastImpact !== impact && game.elapsed - impact.time < 0.12) {
        const force = unit(impact.severity / 8)
        const pan = impact.side * 0.57
        play('thump', 2.3 * force, 0.79, pan)
        play(impact.wall ? 'clang' : 'dent', 2.2 * Math.sqrt(force), 0.94 - force * 0.34, pan)
        if (force > 0.45) {
          play('glass', force * 0.85, 0.93, pan, 0.04)
          play('clang', force * 0.64, 0.55, pan, 0.095)
        }
      }
    }
    lastImpact = impact
    lastGear = car.gear
    wasRewinding = rewinding
  }
  return { start, update }
}
