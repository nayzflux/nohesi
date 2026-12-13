import { physicsReady, releaseScene } from './chassis.js'
import { bindMap, overview } from './atlas.js'
import { createGame, advance, recover } from './game.js'
import { controls } from './input.js'
import { createView } from './view.js'
import { engine } from './audio.js'
import { updateHud } from './hud.js'
import { flashback, duration } from './flashback.js'
import { destinations } from './road.js'
import { guide, follow } from './gps.js'
import { showRoute } from './atlas.js'

const get = id => document.getElementById(id)
const menu = get('menu')
const settings = {
  abs: true, tc: true, catch: true, steeringInertia: true, quality: true, sound: true, telemetryEnabled: true,
  weather: 'clear', speedFx: true, dayCycle: true, hour: 17.5, density: 1, volume: 0.5, camera: 0, axes: {}, best: 0
}
try {
  Object.assign(settings, JSON.parse(localStorage.getItem('rhone-rush')))
} catch {
  // Local storage can be disabled. Keep this session playable.
}

function save() {
  try {
    localStorage.setItem('rhone-rush', JSON.stringify(settings))
  } catch {
    return
  }
}

const audio = engine()
let departure = destinations[0]
let game = createGame(settings.best, settings, departure.s, departure.reverse)
game.streaming = true
// GPS: the route being followed, what to announce, and the point chosen on the plan.
let route = null
let nav = null
let navClock = 0
let lostFor = 0
let chosen = null
let clock = settings.hour
const look = { yaw: 0, pitch: 0, held: false, rest: 0 }
const timeline = flashback()
timeline.reset(game)
let rewinding = false
let started = false
let dirty = true
let orbit
const world = get('world')
world.addEventListener('pointerdown', e => {
  world.setPointerCapture(e.pointerId)
  look.held = !orbit
})
world.addEventListener('pointerup', () => { look.held = false })
world.addEventListener('pointercancel', () => { look.held = false })
world.addEventListener('contextmenu', e => e.preventDefault())
world.addEventListener('pointermove', e => {
  if (!world.hasPointerCapture(e.pointerId)) return
  if (!orbit) {
    // Drag to look around the car; the view returns behind it shortly after release.
    look.yaw = Math.max(-Math.PI, Math.min(Math.PI, look.yaw - e.movementX * .006))
    look.pitch = Math.max(-.3, Math.min(.75, look.pitch + e.movementY * .004))
    look.rest = 1.4
    dirty = true
    return
  }
  orbit.angle -= e.movementX * .007
  orbit.tilt = Math.min(1.48, Math.max(.22, orbit.tilt + e.movementY * .006))
  dirty = true
})
world.addEventListener('wheel', e => {
  if (!orbit) return
  orbit.range = Math.min(380, Math.max(25, orbit.range * Math.exp(e.deltaY * .001)))
  dirty = true
})
get('backToCar').onclick = () => action('explore')
let toastTime = 0
let view
try {
  view = createView(get('world'))
} catch (error) {
  get('loading').textContent = 'Le rendu 3D nécessite WebGL 2. Vérifie l’accélération graphique du navigateur.'
  throw error
}
view.quality(settings.quality)
const poll = controls(settings, save, action)
const cameras = ['Vue poursuite', 'Vue éloignée', 'Vue pare-chocs', 'Vue cockpit']

function toast(message) {
  get('toast').textContent = message
  toastTime = 1.5
}

function soundIcon() {
  get('waves').style.display = settings.sound ? '' : 'none'
  get('mute').style.display = settings.sound ? 'none' : ''
  get('sound').setAttribute('aria-pressed', settings.sound)
}

function tab(name) {
  menu.classList.toggle('wide', name === 'city')
  if (name === 'city') overview(game)
  for (const button of document.querySelectorAll('[data-tab]')) {
    button.classList.toggle('active', button.dataset.tab === name)
    get(button.dataset.tab).hidden = button.dataset.tab !== name
  }
}

function action(name) {
  dirty = true
  if (orbit || name === 'explore') {
    orbit = orbit ? null : {angle: .52, tilt: .69, range: 235}
    document.body.classList.toggle('exploring', !!orbit)
    get('backToCar').hidden = !orbit
    if (name === 'explore') return
  }
  if ((name === 'pause' || name === 'atlas') && !menu.open) {
    get('stats').textContent = (game.distance / 1000).toFixed(2).replace('.', ',') + ' km parcourus · ' + game.score.total + ' points'
    tab(name === 'atlas' ? 'city' : 'ride')
    menu.showModal()
  } else if (['pause', 'resume', 'close', 'atlas'].includes(name)) {
    menu.close()
  } else if (name === 'sound') {
    settings.sound = !settings.sound
    soundIcon()
    save()
  } else if (name === 'camera' || name === 'cockpit') {
    const next = [3, 2, 0, 1]
    if (name === 'cockpit') settings.camera = settings.camera === 3 ? 0 : 3
    else settings.camera = next[settings.camera]
    view.reset()
    toast(cameras[settings.camera])
    save()
  } else if (name === 'recover') {
    recover(game)
    timeline.reset(game)
    view.reset()
    menu.close()
  } else if (name === 'restart') {
    releaseScene(game.car)
    game = createGame(settings.best, settings, departure.s, departure.reverse)
    game.streaming = true
    if (route) navigate(route)
    timeline.reset(game)
    view.reset()
    started = false
    menu.close()
  }
}

function navigate(target) {
  const heading = Math.cos(game.car.yaw - game.location.yaw) < 0 ? -1 : 1
  route = guide(game.location.s, heading, target.to ?? target.s, target.label)
  nav = route && follow(route, game.car.x, game.car.z)
  lostFor = 0
  showRoute(route)
  get('unguide').hidden = !route
  return route
}

function pickSpot(spot) {
  chosen = spot
  get('picked').textContent = spot.label
  get('teleport').disabled = get('guideTo').disabled = false
}

bindMap(() => game, spot => {
  departure = spot
  action('restart')
}, pickSpot)
get('teleport').onclick = () => {
  departure = chosen
  action('restart')
}
get('guideTo').onclick = () => {
  const found = navigate(chosen)
  menu.close()
  toast(found ? 'Itinéraire · ' + (found.total / 1000).toFixed(1).replace('.', ',') + ' km' : 'Aucun itinéraire vers ce point')
}
get('unguide').onclick = () => {
  route = nav = null
  showRoute(null)
  get('unguide').hidden = true
  overview(game)
}

for (const name of ['atlas', 'sound', 'camera', 'pause', 'close', 'resume', 'recover', 'restart']) {
  get(name).onclick = () => action(name)
}
for (const button of document.querySelectorAll('[data-tab]')) {
  button.onclick = () => tab(button.dataset.tab)
}
const weather = get('weather')
weather.value = settings.weather
weather.onchange = () => {
  settings.weather = weather.value
  save()
  dirty = true
}

for (const name of ['abs', 'tc', 'catch', 'steeringInertia', 'quality', 'telemetryEnabled', 'speedFx', 'dayCycle', 'volume', 'density', 'hour']) {
  const input = get(name)
  const isRange = input.type === 'range'
  if (isRange) input.value = settings[name]
  else input.checked = settings[name]
  input.oninput = () => {
    settings[name] = isRange ? Number(input.value) : input.checked
    if (name === 'quality') view.quality(settings.quality)
    if (name === 'hour') clock = settings.hour
    save()
    dirty = true
  }
}
soundIcon()
window.addEventListener('keydown', audio.start)
window.addEventListener('pointerdown', audio.start)
window.addEventListener('resize', () => { dirty = true })
window.addEventListener('blur', () => {
  if (started && !menu.open) action('pause')
})
document.fonts.ready.then(() => { dirty = true })
let previous = performance.now()
function frame(now) {
  const dt = Math.min(0.06, Math.max(0, (now - previous) / 1000))
  previous = now
  const input = poll()
  // Camera: mouse drag, right stick, and a key to look behind.
  if (!look.held && (look.rest -= dt) < 0) {
    look.yaw *= Math.exp(-dt * 6)
    look.pitch *= Math.exp(-dt * 6)
    if (Math.abs(look.yaw) > .002 || Math.abs(look.pitch) > .002) dirty = true
  }
  const gaze = {
    yaw: look.yaw - input.lookX * 2.3 + (input.lookBack ? Math.PI : 0),
    pitch: look.pitch + input.lookY * .5
  }
  if (input.lookX || input.lookY || input.lookBack !== look.back) dirty = true
  look.back = input.lookBack
  if (!get('liveTransit').hidden && !orbit && !menu.open) dirty = true
  if (!menu.open && !orbit) {
    if (input.gas || input.brake || input.steer) started = true
    rewinding = started && input.rewind
    if (rewinding) {
      game = timeline.rewind(game, dt)
      dirty = true
    } else if (started) {
      game.density = settings.density
      advance(game, input, dt)
      timeline.remember(game)
      dirty = true
      if (settings.dayCycle) clock = (clock + dt * 24 / 1200) % 24
      // Follow the route; recalculate after leaving it for a moment.
      if (route && (navClock -= dt) <= 0) {
        navClock = 0.25
        nav = follow(route, game.car.x, game.car.z)
        lostFor = nav.lost ? lostFor + 0.25 : 0
        if (nav.arrived) {
          toast('Vous êtes arrivé · ' + route.label)
          get('unguide').onclick()
        } else if (lostFor > 1.4) navigate(route)
      }
    }
    if (game.score.record > settings.best) {
      settings.best = game.score.record
      save()
    }
    toastTime -= dt
    if (toastTime <= 0 && get('toast').textContent) get('toast').textContent = ''
  }
  audio.update(game, orbit || menu.open || !settings.sound ? 0 : settings.volume, rewinding, settings.weather === 'rain')
  if (dirty && !menu.open) {
    document.body.classList.toggle('rewinding', rewinding)
    if (rewinding) {
      const left = timeline.available()
      get('remaining').textContent = left.toFixed(1).replace('.', ',') + ' s'
      get('progress').style.transform = 'scaleX(' + left / duration + ')'
    }
    const recent = game.impact && game.elapsed - game.impact.time < 2.4
    get('retry').hidden = !recent || rewinding
    get('telemetry').hidden = !settings.telemetryEnabled || !started || rewinding || recent
    const cockpit = settings.camera === 3
    document.body.classList.toggle('inside', cockpit)
    updateHud(game, started, route, nav)
    get('hourText').textContent = String(Math.floor(clock)).padStart(2, '0') + ' h ' + String(Math.floor(clock % 1 * 60)).padStart(2, '0')
    dirty = view.render(game, orbit ? 0 : settings.camera, dt, rewinding, orbit, { look: gaze, route, clock, weather: settings.weather, fx: settings.speedFx, input })
    get('loading').style.display = 'none'
  }
  requestAnimationFrame(frame)
}
physicsReady.then(() => requestAnimationFrame(frame))
