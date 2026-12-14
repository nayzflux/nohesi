import { createWorksites } from './worksites.js'
import { createLive, lyonTime, trafficDensity } from './live.js'
import { welcome } from './welcome.js'
import { competition } from './competition.js'
import { bindMap, overview, previewRoute, showRoute } from './atlas.js'
import { createGame, advance, recover, setTrafficDensity } from './game.js'
import { controls } from './input.js'
import { createView } from './view.js'
import { engine } from './audio.js'
import { updateHud } from './hud.js'
import { flashback, duration } from './flashback.js'
import { departureFrom } from './road.js'
import { itinerary, follow, estimate, metres } from './gps.js'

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
let departure = departureFrom(location.search)
let game = createGame(settings.best, settings, departure.s, departure.reverse)
game.streaming = true
// GPS: the route being followed, what to announce, and the point chosen on the plan.
let route = null
let nav = null
let navClock = 0
let lostFor = 0
let chosen = null
let preview = null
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

function tab(name,multi) {
  if(name==='ride')get('stats').textContent=(game.distance / 1000).toFixed(2).replace('.', ',')+' km parcourus · '+game.score.total+' points'
  menu.classList.toggle('wide', name === 'city' || name === 'competition')
  get('menuTitle').textContent = name === 'city' ? 'Plan de Lyon' : name==='competition' ? 'Courses' : 'Pause'
  if(name==='competition') races.chooseMode(multi)
  if (name === 'city') {
    if (chosen) pickSpot(chosen)
    else routeDetails()
    overview(game)
  }
  for (const button of document.querySelectorAll('[data-tab]')) {
    button.classList.toggle('active', button.dataset.tab === name)
    get(button.dataset.tab).hidden = button.dataset.tab !== name
  }
}

function action(name) {
  if(welcoming)return
  dirty = true
  if(races.racing) {
    if(name==='recover'){
      races.recover()
      menu.close()
      return
    }
    if(['restart','atlas'].includes(name)){openRaces();return}
  }
  if (orbit || name === 'explore') {
    orbit = orbit ? null : {angle: .52, tilt: .69, range: 235}
    document.body.classList.toggle('exploring', !!orbit)
    get('backToCar').hidden = !orbit
    if (name === 'explore') return
  }
  if ((name === 'pause' || name === 'atlas') && !menu.open) {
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
    if (game.car.tumbled) toastTime = 0
    recover(game)
    timeline.reset(game)
    view.reset()
    menu.close()
  } else if (name === 'restart') {
    game = createGame(settings.best, settings, departure.s, departure.reverse)
    if(races.connected)races.restore()
    game.streaming = true
    navigate(route)
    timeline.reset(game)
    view.reset()
    started = false
    menu.close()
  }
}

// A race has its own departure, fixed route and checkpoint recovery.
const races=competition({
  game:()=>game, open:openRaces, toast, unguide:()=>navigate(null),
  reset(start,path){
    const spawn=start??departure
    game=createGame(settings.best,settings,spawn.s,spawn.reverse)
    if(path||races.racing||races.connected){
      game.density=0
      game.traffic.length=0
    }
    game.streaming=true
    timeline.reset(game)
    view.reset()
    view.render.ready=false
    started=rewinding=false
    navigate(path,path)
  }
})
function openRaces(multi){
  dirty=true
  tab('competition',multi)
  if(!menu.open)menu.showModal()
}
get('races').onclick=()=>openRaces()
let welcoming=false
const query=new URLSearchParams(location.search)
const live=createLive(), works=createWorksites()
const useTraffic=query.get('traffic')==='1'
let homePending=!query.has('s')&&!query.has('depart')
// Use the riverfront for the opening shot. The driving session keeps its
// own departure and the pause menu can return to it without moving the car.
let opening=homePending ? createGame(0,settings,115) : null
if(opening) opening.streaming=true
function home(){
  if(races.connected||races.racing||races.pending){
    races.leave()
    action('restart')
  }
  menu.close()
  welcoming=true
  document.body.classList.add('welcoming')
  welcome(choice=>{
    welcoming=false
    if(opening){opening=null;view.reset()}
    dirty=true
    document.body.classList.remove('welcoming')
    audio.start()
    if(choice==='competition'||choice==='multi')openRaces(choice==='multi')
    else if(choice!=='ride'){tab(choice);menu.showModal()}
  })
}
get('home').onclick=home
function routeDetails() {
  get('picked').textContent = chosen?.label ?? route?.label ?? 'Choisis une destination'
  get('guideTo').hidden = get('teleport').hidden = Boolean(route && !chosen)
  get('guideTo').disabled = !preview
  get('teleport').disabled = !chosen
  get('unguide').hidden = !route
  const info=get('routeInfo')
  const details=chosen ? preview : nav
  if (details) {
    const distance = details.remaining ?? details.total
    info.textContent = metres(distance) + ' · ' + estimate(details.duration) +
      (preview?.shifted ? ' · Voie opposée' : route && !chosen ? ' · Guidage actif' : '')
  } else info.textContent = chosen ? 'Aucun itinéraire accessible' : 'Clique sur la carte ou recherche une rue.'
}
function positionOnRoute() {
  const {x,y,z}=game.car
  nav=route && follow(route,x,z,y)
}
function navigate(target, prepared) {
  route = target ? prepared ?? itinerary(game,target) : null
  positionOnRoute()
  chosen = preview = null
  lostFor = 0
  showRoute(route)
  const search = get('streetSearch')
  if (search.value) {
    search.value = ''
    search.oninput()
  }
  routeDetails()
  dirty = true
  return route
}
function pickSpot(spot) {
  chosen = spot
  preview = itinerary(game,spot)
  previewRoute(preview)
  routeDetails()
}

bindMap(() => game, spot => {
  if(races.racing)return openRaces()
  departure = spot
  action('restart')
}, pickSpot)
get('teleport').onclick = () => {
  if(races.racing)return openRaces()
  departure = chosen
  action('restart')
}
get('guideTo').onclick = () => {
  if(races.racing)return openRaces()
  const found = navigate(chosen,preview)
  menu.close()
  if(found)toast(found.label + ' · ' + metres(found.total))
}
get('unguide').onclick = () => {
  if(races.racing)return openRaces()
  navigate(null)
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
  if (started && !menu.open && !races.connected) action('pause')
})
document.fonts.ready.then(() => { dirty = true })
let previous = performance.now()
function frame(now) {
  const elapsed=Math.max(0,now-previous)
  const dt = Math.min(0.06, elapsed / 1000)
  previous = now
  const input = poll()
  const race=races.tick(now,elapsed,menu.open||orbit,view.render.ready)
  const useLive=useTraffic&&!races.connected&&!races.racing&&!races.pending&&!race
  if(useLive)live.refresh({traffic:true})
  const sites=works.refresh(useLive, live.state.traffic?.closures)
  if(game.worksites!==sites){
    game.worksites=sites
    dirty=true
    if(!race&&!races.racing&&!races.connected){
      if(chosen)pickSpot(chosen)
      else if(route)navigate(route)
    }
  }
  if(race || welcoming)dirty=true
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
  if (query.has('tcl') && !orbit && !menu.open) dirty = true
  if (!menu.open && !orbit && !welcoming && !race?.frozen) {
    if (input.gas || input.brake || input.steer || races.connected) started = true
    rewinding = started && input.rewind && !race
    if (rewinding) {
      game = timeline.rewind(game, dt)
      game.worksites=sites
      if(route)positionOnRoute()
      dirty = true
    } else if (started) {
      const real=useLive&&lyonTime()
      const busy=useLive?Math.round(trafficDensity(live.state.traffic,game.car.x,game.car.z,real.hour,real.weekday)*10)/10:settings.density
      setTrafficDensity(game, races.racing ? 0 : busy)
      advance(game, input, dt)
      if(!race) timeline.remember(game)
      dirty = true
      if (settings.dayCycle) clock = (clock + dt * 24 / 1200) % 24
      // Follow the route; recalculate after leaving it for a moment.
      if (route && !game.splash && (navClock -= dt) <= 0) {
        navClock = 0.25
        positionOnRoute()
        lostFor = nav.lost ? lostFor + 0.25 : 0
        if (races.racing) {
          if(nav.lost)toast('Hors parcours · R pour revenir')
        } else if (nav.arrived) {
          toast('Vous êtes arrivé · ' + route.label)
          get('unguide').onclick()
        } else if (lostFor > 1.4 && !navigate(route)) toast('Itinéraire indisponible')
      }
    }
    if (game.score.record > settings.best) {
      settings.best = game.score.record
      save()
    }
    toastTime -= dt
    if (toastTime <= 0 && get('toast').textContent) get('toast').textContent = ''
  }
  audio.update(game, welcoming || orbit || menu.open || !settings.sound ? 0 : settings.volume, rewinding, settings.weather === 'rain')
  if (dirty && !menu.open) {
    document.body.classList.toggle('rewinding', rewinding)
    if (rewinding) {
      const left = timeline.available()
      get('remaining').textContent = left.toFixed(1).replace('.', ',') + ' s'
      get('progress').style.transform = 'scaleX(' + left / duration + ')'
    }
    if(game.car.tumbled && game.car.roof && Math.abs(game.car.speed)<2 && !rewinding && toastTime<=0)
      toast('Voiture retournée · R pour revenir')
    const recent = game.impact && game.elapsed - game.impact.time < 2.4
    get('retry').hidden = !recent || rewinding || !!race || game.car.tumbled
    get('telemetry').hidden = !settings.telemetryEnabled || !started || rewinding || recent
    const cockpit = settings.camera === 3
    document.body.classList.toggle('inside', cockpit)
    updateHud(game, started, route, nav)
    get('hourText').textContent = String(Math.floor(clock)).padStart(2, '0') + ' h ' + String(Math.floor(clock % 1 * 60)).padStart(2, '0')
    if(welcoming&&!matchMedia('(prefers-reduced-motion: reduce)').matches)gaze.yaw=.14*Math.sin(now*.00018)
    dirty = view.render(opening??game, orbit || welcoming || opening ? 0 : settings.camera, dt, rewinding, orbit, { race, look: gaze, route, clock, weather: settings.weather, fx: settings.speedFx, input })
    if (view.render.ready) {
      get('loading').style.display = 'none'
      if(homePending){homePending=false;if(races.invited){opening=null;view.reset();openRaces(true)}else home()}
    }
  }
  requestAnimationFrame(frame)
}
requestAnimationFrame(frame)
