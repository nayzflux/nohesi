import { bindMap, overview } from './atlas.js'
import { createGame, advance, recover } from './game.js'
import { controls } from './input.js'
import { createView } from './view.js'
import { engine } from './audio.js'
import { updateHud } from './hud.js'
import { flashback, duration } from './flashback.js'

const get = id => document.getElementById(id)
const menu = get('menu')
const settings = {
  abs: true, tc: true, steeringInertia: true, quality: true, sound: true, telemetryEnabled: true,
  volume: 0.5, camera: 0, axes: {}, best: 0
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
let departure = 500
let game = createGame(settings.best, settings, departure)
game.streaming = true
const timeline = flashback()
timeline.reset(game)
let rewinding = false
let started = false
let dirty = true
let orbit
const world = get('world')
world.addEventListener('pointerdown', e => {
  if (orbit) world.setPointerCapture(e.pointerId)
})
world.addEventListener('pointermove', e => {
  if (!orbit || !world.hasPointerCapture(e.pointerId)) return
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
    game = createGame(settings.best, settings, departure)
    game.streaming = true
    timeline.reset(game)
    view.reset()
    started = false
    menu.close()
  }
}

bindMap(() => game, s => {
  departure = s
  action('restart')
})

for (const name of ['atlas', 'sound', 'camera', 'pause', 'close', 'resume', 'recover', 'restart']) {
  get(name).onclick = () => action(name)
}
for (const button of document.querySelectorAll('[data-tab]')) {
  button.onclick = () => tab(button.dataset.tab)
}
for (const name of ['abs', 'tc', 'steeringInertia', 'quality', 'telemetryEnabled', 'volume']) {
  const input = get(name)
  const isRange = name === 'volume'
  if (isRange) input.value = settings[name]
  else input.checked = settings[name]
  input.oninput = () => {
    settings[name] = isRange ? Number(input.value) : input.checked
    if (name === 'quality') view.quality(settings.quality)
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
  if (!get('liveTransit').hidden && !orbit && !menu.open) dirty = true
  if (!menu.open && !orbit) {
    if (input.gas || input.brake || input.steer) started = true
    rewinding = started && input.rewind
    if (rewinding) {
      game = timeline.rewind(game, dt)
      dirty = true
    } else if (started) {
      advance(game, input, dt)
      timeline.remember(game)
      dirty = true
    }
    if (game.score.record > settings.best) {
      settings.best = game.score.record
      save()
    }
    toastTime -= dt
    if (toastTime <= 0 && get('toast').textContent) get('toast').textContent = ''
  }
  audio.update(game, orbit || menu.open || !settings.sound ? 0 : settings.volume, rewinding)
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
    updateHud(game, started)
    view.render(game, orbit ? 0 : settings.camera, dt, rewinding, orbit)
    get('loading').style.display = 'none'
    dirty = false
  }
  requestAnimationFrame(frame)
}
requestAnimationFrame(frame)
