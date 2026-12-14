// Real conditions in Lyon: the hour, the weather, the air and the traffic.
// The game never calls the data services itself: its own server does, and
// hands back a short summary. Everything here also works with no answer.

// The six classes of the French Atmo index, with its official colours.
export const airScale = [
  { name: 'bon', color: 0x50f0e6 },
  { name: 'moyen', color: 0x50ccaa },
  { name: 'dégradé', color: 0xf0e641 },
  { name: 'mauvais', color: 0xff5050 },
  { name: 'très mauvais', color: 0x960032 },
  { name: 'extrêmement mauvais', color: 0x872181 }
]

// Class of a European air quality index: one class every twenty points.
export function airLevel(index) {
  return Number.isFinite(index) ? Math.min(5, Math.max(0, Math.floor(index / 20))) : 1
}

const skies = [
  [0, 'Ciel dégagé'], [1, 'Peu nuageux'], [2, 'Éclaircies'], [3, 'Couvert'], [45, 'Brouillard'], [48, 'Brouillard givrant'],
  [51, 'Bruine'], [53, 'Bruine'], [55, 'Bruine'], [56, 'Bruine verglaçante'], [57, 'Bruine verglaçante'],
  [61, 'Pluie faible'], [63, 'Pluie'], [65, 'Forte pluie'], [66, 'Pluie verglaçante'], [67, 'Pluie verglaçante'],
  [71, 'Neige faible'], [73, 'Neige'], [75, 'Forte neige'], [77, 'Neige en grains'],
  [80, 'Averses'], [81, 'Averses'], [82, 'Fortes averses'], [85, 'Averses de neige'], [86, 'Averses de neige'],
  [95, 'Orage'], [96, 'Orage de grêle'], [99, 'Orage de grêle']
]
const skyNames = new Map(skies)

// The game has three skies. Fog and snow are shown overcast, for want of better.
export function skyOf({ code = 0, cover = 0, rain = 0 } = {}) {
  const wet = code >= 51 && code <= 67 || code >= 80 && code <= 82 || code >= 95
  const mode = wet || rain > 0.1 ? 'rain' : code >= 3 || cover > 65 ? 'cloudy' : 'clear'
  return { mode, label: skyNames.get(code) ?? 'Temps variable' }
}

// Lyon keeps Paris time. Its shift from UTC only changes twice a year, so it
// is worked out once an hour rather than at every frame.
let shift = { until: 0, minutes: 60 }
function parisShift(time) {
  if (time < shift.until && time > shift.until - 3600000) return shift.minutes
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/Paris', hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric'
  }).formatToParts(new Date(time))
  const part = name => Number(parts.find(p => p.type === name).value)
  const wall = Date.UTC(part('year'), part('month') - 1, part('day'), part('hour'), part('minute'))
  const minutes = Math.round((wall - Math.floor(time / 60000) * 60000) / 60000)
  shift = { until: (Math.floor(time / 3600000) + 1) * 3600000, minutes }
  return minutes
}

// Hour of the day in Lyon, and the day of the week (0 is Monday).
export function lyonTime(date = new Date()) {
  const local = new Date(date.getTime() + parisShift(date.getTime()) * 60000)
  const hour = local.getUTCHours() + local.getUTCMinutes() / 60 + local.getUTCSeconds() / 3600
  return { hour, weekday: (local.getUTCDay() + 6) % 7 }
}

// Sunrise, solar noon and sunset in Lyon, in minutes of the UTC day.
export function sunTimes(date = new Date()) {
  const day = (date.getTime() - Date.UTC(date.getUTCFullYear(), 0, 1)) / 86400000
  const g = 2 * Math.PI / 365 * (day - 0.5)
  const late = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g))
  const lean = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) -
    0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g)
  const latitude = 45.7578 * Math.PI / 180
  const half = Math.acos(Math.cos(90.833 * Math.PI / 180) / (Math.cos(latitude) * Math.cos(lean)) - Math.tan(latitude) * Math.tan(lean)) * 720 / Math.PI
  const noon = 720 - 4 * 4.83365 - late
  return { rise: noon - half, noon, set: noon + half }
}

// The sun of the game rises at 7 h 29 and sets at 18 h 31 of its own clock,
// all year round. This is the hour of that clock which puts its sun where the
// real one stands: up at the real sunrise, highest at solar noon, down at the
// real sunset.
const gameNoon = 13, gameHalf = Math.acos(0.1 / 0.78) * 12 / Math.PI
export function sunClock(date = new Date()) {
  const { noon, set } = sunTimes(date), half = set - noon
  const minutes = date.getUTCHours() * 60 + date.getUTCMinutes() + date.getUTCSeconds() / 60
  const from = ((minutes - noon + 720) % 1440 + 1440) % 1440 - 720
  const side = Math.sign(from), away = Math.abs(from)
  const hours = away <= half ? away / half * gameHalf : gameHalf + (away - half) / (720 - half) * (12 - gameHalf)
  return ((gameNoon + side * hours) % 24 + 24) % 24
}

// How busy the streets usually are through the day, against the game's
// normal density of 1: commuter peaks in the week, a later and flatter day at
// the weekend.
const week = [.22, .15, .1, .08, .1, .25, .6, 1.15, 1.5, 1.25, 1, 1, 1.1, 1.05, 1, 1.1, 1.3, 1.5, 1.5, 1.2, .85, .6, .45, .32]
const rest = [.3, .25, .2, .15, .1, .12, .2, .3, .45, .65, .85, 1, .95, .85, .95, 1.05, 1.1, 1.1, 1.05, .9, .7, .55, .45, .38]
export function typicalTraffic(hour, weekday) {
  const table = weekday >= 5 ? rest : week
  const h = (hour % 24 + 24) % 24, from = Math.floor(h), mix = h - from
  return table[from] * (1 - mix) + table[(from + 1) % 24] * mix
}

// Metres of the game from a longitude and a latitude.
const east = longitude => (longitude - 4.83365) * 77800
const south = latitude => (45.7578 - latitude) * 111140

// The traffic states of the Métropole, cut into squares of the map. Each
// stretch of street weighs its length; how jammed it is runs from 0, flowing,
// to 1, at a standstill. Stretches with no measurement are left out.
export const trafficCell = 480
const jams = { V: 0, O: 0.5, R: 0.85, N: 1 }
export function trafficGrid(features = []) {
  const cells = new Map()
  let length = 0, jammed = 0
  for (const { properties, geometry } of features) {
    const jam = jams[properties?.etat]
    const line = geometry?.type === 'LineString' ? geometry.coordinates : null
    if (jam === undefined || !line) continue
    for (let i = 1; i < line.length; i++) {
      const ax = east(line[i - 1][0]), az = south(line[i - 1][1]), bx = east(line[i][0]), bz = south(line[i][1])
      const run = Math.hypot(bx - ax, bz - az)
      if (!(run > 0)) continue
      const key = Math.floor((ax + bx) / 2 / trafficCell) + ',' + Math.floor((az + bz) / 2 / trafficCell)
      const cell = cells.get(key) ?? [0, 0]
      cell[0] += run
      cell[1] += run * jam
      cells.set(key, cell)
      length += run
      jammed += run * jam
    }
  }
  return {
    mean: length ? Math.round(jammed / length * 1000) / 1000 : 0,
    length: Math.round(length),
    cells: [...cells].filter(([, [run]]) => run >= 60).map(([key, [run, jam]]) => {
      const [x, z] = key.split(',').map(Number)
      return [x, z, Math.round(jam / run * 100), Math.round(run)]
    })
  }
}

// How jammed the streets are round a point: the squares about it, the nearest
// counting double. Where too little is measured, the whole city answers.
export function jamAt(traffic, x, z) {
  if (!traffic?.cells) return 0
  traffic.index ??= new Map(traffic.cells.map(([cx, cz, jam, run]) => [cx + ',' + cz, [jam / 100, run]]))
  const cx = Math.floor(x / trafficCell), cz = Math.floor(z / trafficCell)
  let run = 0, jam = 0
  for (let dx = -1; dx <= 1; dx++) {
    for (let dz = -1; dz <= 1; dz++) {
      const cell = traffic.index.get(cx + dx + ',' + (cz + dz))
      if (!cell) continue
      const weight = cell[1] * (dx || dz ? 1 : 2)
      run += weight
      jam += weight * cell[0]
    }
  }
  const sure = Math.min(1, run / 1500)
  return (run ? jam / run : 0) * sure + (traffic.mean ?? 0) * (1 - sure)
}

// Density of the traffic of the game for a place and a moment: the usual
// load of the hour, thickened where the city reports slow or stopped traffic.
export function trafficDensity(traffic, x, z, hour, weekday) {
  return Math.min(2, typicalTraffic(hour, weekday) * (1 + 1.4 * jamAt(traffic, x, z)))
}

export function trafficName(jam) {
  return jam < 0.08 ? 'fluide' : jam < 0.25 ? 'dense' : jam < 0.5 ? 'chargé' : 'saturé'
}

// How long each kind of answer stays worth showing.
const fresh = { weather: 3600000, air: 86400000, traffic: 1200000 }

// Asks the game's own server for the conditions, every two minutes at most
// and only for what is wanted. Opened from a file there is no server to ask.
export function createLive({
  url = '/api/live',
  request = (...call) => fetch(...call),
  online = () => typeof location !== 'undefined' && /^https?:$/.test(location.protocol) && navigator.onLine !== false,
  clock = () => Date.now()
} = {}) {
  const state = { weather: null, air: null, traffic: null }
  let next = 0, asked = '', pending = false
  function keep(data) {
    for (const kind of ['weather', 'air', 'traffic']) {
      if (data?.[kind] && clock() - data[kind].at < fresh[kind]) state[kind] = data[kind]
    }
  }
  function refresh(need = {}) {
    const what = 'a' + (need.weather ? 'w' : '') + (need.traffic ? 't' : '')
    const now = clock()
    for (const kind of ['weather', 'air', 'traffic']) {
      if (state[kind] && now - state[kind].at > fresh[kind]) state[kind] = null
    }
    // A newly ticked setting is answered at once.
    if (pending || now < next && what === asked || !online()) return
    asked = what
    next = now + 120000
    pending = true
    request(url + '?need=' + what, { headers: { Accept: 'application/json' } })
      .then(response => response.ok ? response.json() : null)
      .then(keep, () => {})
      .finally(() => { pending = false })
  }
  return { state, refresh }
}
