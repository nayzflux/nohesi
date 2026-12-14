import { welcome } from './welcome.js'
import { competition } from './competition.js'
import { bindMap, overview, previewRoute, showRoute } from './atlas.js'
import { createGame, advance, recover, setTrafficDensity, setWorksites } from './game.js'
import { controls } from './input.js'
import { createView } from './view.js'
import { engine } from './audio.js'
import { updateHud } from './hud.js'
import { flashback, duration } from './flashback.js'
import { departureFrom, nearest, zone } from './road.js'
import { itinerary, follow, estimate, metres } from './gps.js'
import { streetViewUrl, onStreet } from './streetview.js'
import { createWorksites } from './worksites.js'
import { createLive, lyonTime, sunClock, trafficDensity, jamAt, trafficName, airLevel, airScale } from './live.js'

const get = id => document.getElementById(id)
const menu = get('menu')
const settings = {
  abs: true, tc: true, catch: true, steeringInertia: true, quality: true, sound: true, telemetryEnabled: true,
  weather: 'clear', speedFx: true, dayCycle: true, police: true, hour: 17.5, density: 1, volume: 0.5, camera: 0, axes: {}, best: 0,
  // Follow the real hour, weather and traffic of Lyon.
  liveHour: false, liveWeather: false, liveTraffic: false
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
const live = createLive()
const works = createWorksites()
// What was last drawn of the hour, the sky and the air.
let conditions = ''
const look = { yaw: 0, pitch: 0, held: false, rest: 0 }
const timeline = flashback()
timeline.reset(game)
let rewinding = false
let started = false
let dirty = true
let orbit
const world = get('world')
// In the aerial view a press that does not move is a click on the map.
let press = null
world.addEventListener('pointerdown', e => {
  world.setPointerCapture(e.pointerId)
  look.held = !orbit
  press = { x: e.clientX, y: e.clientY }
})
world.addEventListener('pointerup', e => {
  look.held = false
  if (orbit && press && Math.hypot(e.clientX - press.x, e.clientY - press.y) < 5) dropPin(view.pick(e.clientX, e.clientY))
  press = null
})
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
  if (orbit.free) {
    // Free camera: the view turns with the mouse.
    orbit.free.yaw += e.movementX * .004
    orbit.free.pitch = Math.min(1.45, Math.max(-1.45, orbit.free.pitch - e.movementY * .004))
  } else {
    orbit.angle -= e.movementX * .007
    orbit.tilt = Math.min(1.48, Math.max(.22, orbit.tilt + e.movementY * .006))
  }
  dirty = true
})
world.addEventListener('wheel', e => {
  if (!orbit) return
  // The wheel zooms the aerial view, and sets how fast the free camera flies.
  if (orbit.free) {
    orbit.free.speed = Math.min(400, Math.max(4, orbit.free.speed * Math.exp(-e.deltaY * .001)))
    hint()
  } else orbit.range = Math.min(380, Math.max(25, orbit.range * Math.exp(e.deltaY * .001)))
  dirty = true
})
get('backToCar').onclick = () => action('explore')

// A marker dropped on the map from the aerial view: the nearest street to it
// is where the car can be put down, or where the GPS can lead.
let pinned = null
function hint() {
  const key = text => '<kbd>' + text + '</kbd>'
  get('backToCar').innerHTML = orbit?.free ?
    key('Z') + key('Q') + key('S') + key('D') + ' Voler · ' + key('E') + ' Monter · ' + key('X') + ' Descendre · ' + key('Maj') + ' Vite ×4 · Molette : ' + Math.round(orbit.free.speed * 3.6) + ' km/h · ' + key('L') + ' Vue aérienne · ' + key('B') + ' Reprendre' :
    'Glisser pour tourner · Molette pour zoomer · Clic : repère · ' + key('L') + ' Caméra libre · ' + key('B') + ' Reprendre'
  get('pinBar').hidden = !orbit || !pinned
}
function dropPin(point) {
  if (!point) return
  const street = nearest(point.x, point.z, -1, 400, -1, undefined, q => !q.private && !q.tunnel)
  pinned = { point, spot: street ? { s: street.s, label: zone(street.s) } : null }
  view.pin(point)
  get('pinLabel').textContent = pinned.spot ? pinned.spot.label : 'Aucune rue à proximité'
  get('pinGo').disabled = get('pinRoute').disabled = !pinned.spot || races.racing
  hint()
  dirty = true
}
function clearPin() {
  pinned = null
  view.pin(null)
  hint()
  dirty = true
}
get('pinClear').onclick = clearPin
get('pinGo').onclick = () => {
  if (!pinned?.spot || races.racing) return
  departure = pinned.spot
  clearPin()
  action('restart')
}
get('pinRoute').onclick = () => {
  if (!pinned?.spot || races.racing) return
  const found = navigate(pinned.spot)
  action('explore')
  toast(found ? found.label + ' · ' + metres(found.total) : 'Itinéraire indisponible')
}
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
  if (name === 'streetview') {
    // Same spot and view direction in Street View, to compare the model with the real street.
    window.open(streetViewUrl(onStreet(view.pose(), orbit ? undefined : game.car.y)), '_blank', 'noopener')
    return
  }
  dirty = true
  if (name === 'freecam') {
    // From the aerial view, or straight from the car: the camera lifts off from where it is.
    if (!orbit) {
      orbit = {angle: .52, tilt: .69, range: 235}
      document.body.classList.add('exploring')
      get('backToCar').hidden = false
    }
    if (orbit.free) {
      orbit.range = orbit.free.range
      orbit.free = null
    } else {
      orbit.free = { ...view.stand(), speed: 40, range: orbit.range }
      // The district shown is the one just ahead of the camera.
      orbit.range = 60
    }
    hint()
    return
  }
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
    hint()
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
if(query.has('traffic'))settings.liveTraffic=query.get('traffic')==='1'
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
  } else info.textContent = chosen ? 'Aucun itinéraire accessible' : 'Clique sur la carte ou recherche une adresse ou un commerce.'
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

// The hour shown, and what Lyon reports at the moment.
let told = 0
function liveInfo(real) {
  const hour = settings.liveHour ? real.hour : clock
  get('hourText').textContent = String(Math.floor(hour)).padStart(2, '0') + ' h ' + String(Math.floor(hour % 1 * 60)).padStart(2, '0')
  const { weather, air, traffic } = live.state, parts = []
  if (weather) parts.push(weather.label + ', ' + weather.temperature + ' °C')
  if (air) parts.push('air ' + airScale[airLevel(air.now)].name + ', ' + airScale[airLevel(air.tomorrow)].name + ' demain')
  if (settings.liveTraffic && traffic?.length) parts.push('trafic ' + trafficName(jamAt(traffic, game.car.x, game.car.z)) + ' autour de la voiture')
  else if (settings.liveTraffic) parts.push('trafic estimé pour cette heure')
  const sites=game.worksites
  if (sites?.count) parts.push(sites.count+(sites.count===1?' chantier':' chantiers'))
  if (sites?.closures) parts.push(sites.closures+(sites.closures===1?' coupure':' coupures'))
  get('liveInfo').textContent = parts.length ? 'Lyon en ce moment : ' + parts.join(' · ') + '.' :
    'Sans connexion au serveur du jeu, le trafic suit la charge habituelle de l’heure et la météo reste celle choisie.'
}
// A condition that follows Lyon takes its own control out of the player's hands.
function liveControls() {
  get('hour').disabled = get('dayCycle').disabled = settings.liveHour
  get('weather').disabled = settings.liveWeather
  get('density').disabled = settings.liveTraffic
}
for (const name of ['abs', 'tc', 'catch', 'steeringInertia', 'quality', 'telemetryEnabled', 'speedFx', 'dayCycle', 'police', 'volume', 'density', 'hour', 'liveHour', 'liveWeather', 'liveTraffic']) {
  const input = get(name)
  const isRange = input.type === 'range'
  if (isRange) input.value = settings[name]
  else input.checked = settings[name]
  input.oninput = () => {
    settings[name] = isRange ? Number(input.value) : input.checked
    if (name === 'quality') view.quality(settings.quality)
    if (name === 'hour' || name === 'liveHour') clock = settings.hour
    liveControls()
    save()
    dirty = true
  }
}
liveControls()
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
  // The real conditions of Lyon, for whichever of them is switched on. The
  // air is always asked for: it colours the crown of the Incity tower.
  const today = new Date(), real = lyonTime(today)
  live.refresh({ weather: settings.liveWeather, traffic: settings.liveTraffic&&!races.connected&&!races.racing&&!races.pending })
  if (settings.liveHour) clock = sunClock(today)
  const sky = settings.liveWeather && live.state.weather ? live.state.weather.mode : settings.weather
  const air = live.state.air ? airLevel(live.state.air.tomorrow) : 1
  const busy = settings.liveTraffic&&!races.connected&&!races.racing&&!races.pending ? Math.round(trafficDensity(live.state.traffic, game.car.x, game.car.z, real.hour, real.weekday) * 10) / 10 : settings.density
  const shown = Math.round(clock * 200) + sky + air
  if (shown !== conditions) {
    conditions = shown
    dirty = true
  }
  const race=races.tick(now,elapsed,menu.open||orbit,view.render.ready)
  const sites=works.refresh(settings.liveTraffic&&!races.connected&&!races.racing&&!races.pending&&!race, live.state.traffic?.closures)
  if(game.worksites!==sites){
    if(setWorksites(game,sites))timeline.reset(game)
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
  // Free camera: it flies where the view points, the wheel sets its pace.
  if (orbit?.free && !menu.open) {
    const free = orbit.free
    const forward = input.gas - (input.keyboardBrake ? 1 : 0)
    const rise = (input.flash || (input.brake && !input.keyboardBrake) ? 1 : 0) - (input.lookBack ? 1 : 0)
    if (forward || input.steer || rise) {
      const step = free.speed * (input.fast || input.rewind ? 4 : 1) * dt
      const level = Math.cos(free.pitch)
      free.x += (Math.sin(free.yaw) * level * forward + Math.cos(free.yaw) * input.steer) * step
      free.z += (-Math.cos(free.yaw) * level * forward + Math.sin(free.yaw) * input.steer) * step
      free.y += (Math.sin(free.pitch) * forward + rise) * step
      dirty = true
    }
  }
  if (!menu.open && !orbit && !welcoming && !race?.frozen) {
    if (input.gas || input.brake || input.steer || races.connected) started = true
    rewinding = started && input.rewind && !race
    if (rewinding) {
      game = timeline.rewind(game, dt)
      game.worksites=sites
      if(route)positionOnRoute()
      dirty = true
    } else if (started) {
      setTrafficDensity(game, races.racing ? 0 : busy)
      game.patrols = settings.police && !races.racing && !races.connected
      advance(game, input, dt)
      if(!race) timeline.remember(game)
      dirty = true
      if (settings.dayCycle && !settings.liveHour) clock = (clock + dt * 24 / 1200) % 24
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
  audio.update(game, welcoming || orbit || menu.open || !settings.sound ? 0 : settings.volume, rewinding, sky === 'rain')
  // The settings show the conditions of the moment while they are open.
  if (menu.open && now - told > 1000) {
    told = now
    liveInfo(real)
  }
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
    liveInfo(real)
    if(welcoming&&!matchMedia('(prefers-reduced-motion: reduce)').matches)gaze.yaw=.14*Math.sin(now*.00018)
    dirty = view.render(opening??game, orbit || welcoming || opening ? 0 : settings.camera, dt, rewinding, orbit, { race, look: gaze, route, clock, weather: sky, air, fx: settings.speedFx, input })
    if (view.render.ready) {
      get('loading').style.display = 'none'
      if(homePending){homePending=false;if(races.invited){opening=null;view.reset();openRaces(true)}else home()}
    }
  }
  requestAnimationFrame(frame)
}
requestAnimationFrame(frame)
