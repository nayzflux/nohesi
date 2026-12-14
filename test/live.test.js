import test from 'node:test'
import assert from 'node:assert/strict'
import { airLevel, airScale, skyOf, lyonTime, sunTimes, sunClock, typicalTraffic, trafficGrid, jamAt, trafficDensity, createLive } from '../src/live.js'
import { liveConditions, liveHandler } from '../scripts/live.mjs'
import { crown, airTint } from '../src/tower-lights.js'

test('The air index falls into the six Atmo classes', () => {
  assert.deepEqual([0, 19, 20, 45, 64, 99, 100, 240].map(airLevel), [0, 0, 1, 2, 3, 4, 5, 5])
  assert.equal(airLevel(undefined), 1)
  assert.equal(airScale.length, 6)
  // Each class keeps a colour of its own once turned into light.
  const tints = airScale.map((_, level) => airTint(level).getHexString())
  assert.equal(new Set(tints).size, 6)
})

test('The weather of the moment maps onto the three skies of the game', () => {
  assert.equal(skyOf({ code: 0, cover: 5 }).mode, 'clear')
  assert.equal(skyOf({ code: 2, cover: 40 }).mode, 'clear')
  assert.equal(skyOf({ code: 2, cover: 80 }).mode, 'cloudy')
  assert.equal(skyOf({ code: 45, cover: 84 }).mode, 'cloudy')
  assert.equal(skyOf({ code: 73 }).mode, 'cloudy')
  assert.equal(skyOf({ code: 61 }).mode, 'rain')
  assert.equal(skyOf({ code: 95 }).mode, 'rain')
  assert.equal(skyOf({ code: 3, rain: 0.4 }).mode, 'rain')
  assert.equal(skyOf({ code: 45 }).label, 'Brouillard')
})

test('Lyon keeps Paris time, in winter and in summer', () => {
  const winter = lyonTime(new Date('2026-12-14T00:10:00Z'))
  assert.ok(Math.abs(winter.hour - (1 + 10 / 60)) < 1e-6)
  assert.equal(winter.weekday, 0)
  const summer = lyonTime(new Date('2026-07-01T12:00:00Z'))
  assert.ok(Math.abs(summer.hour - 14) < 1e-6)
  assert.equal(summer.weekday, 2)
  // A Sunday evening in UTC is already Monday in Lyon.
  assert.equal(lyonTime(new Date('2026-12-13T23:30:00Z')).weekday, 0)
})

test('The sun of the game rises and sets with the real one', () => {
  for (const day of ['2026-12-14', '2026-03-20', '2026-06-21']) {
    const midnight = Date.parse(day + 'T00:00:00Z')
    const { rise, noon, set } = sunTimes(new Date(midnight + 12 * 3600000))
    const at = minutes => sunClock(new Date(midnight + minutes * 60000))
    assert.ok(Math.abs(at(noon) - 13) < 0.02, day)
    assert.ok(Math.abs(at(rise) - 7.49) < 0.03, day)
    assert.ok(Math.abs(at(set) - 18.51) < 0.03, day)
    // Night all the way between dusk and dawn, without a jump at midnight.
    assert.ok(at(set + 120) > 18.51 && at(set + 120) < 24)
    assert.ok(Math.abs(at(noon + 719.9) - at(noon - 719.9)) < 0.03)
  }
  // Mid-December: up a little after eight, down before five, Paris time.
  const winter = sunTimes(new Date('2026-12-14T12:00:00Z'))
  assert.ok(Math.abs(winter.rise + 60 - (8 * 60 + 13)) < 4)
  assert.ok(Math.abs(winter.set + 60 - (16 * 60 + 57)) < 4)
})

test('Streets are busiest at the weekday peaks and emptiest at night', () => {
  assert.ok(typicalTraffic(8.5, 1) > 1.3)
  assert.ok(typicalTraffic(17.5, 3) > 1.3)
  assert.ok(typicalTraffic(3, 1) < 0.15)
  assert.ok(typicalTraffic(8.5, 6) < typicalTraffic(8.5, 1) / 2)
  for (let hour = 0; hour < 24; hour += 0.25) {
    const load = typicalTraffic(hour, 2)
    assert.ok(load > 0 && load <= 1.5)
    // No step between one hour and the next.
    assert.ok(Math.abs(typicalTraffic(hour + 0.01, 2) - load) < 0.02)
  }
})

const line = (x, z, length, etat) => ({
  properties: { etat },
  geometry: { type: 'LineString', coordinates: [[4.83365 + x / 77800, 45.7578 - z / 111140], [4.83365 + (x + length) / 77800, 45.7578 - z / 111140]] }
})

test('Traffic states become a map of how jammed each district is', () => {
  const grid = trafficGrid([
    line(100, 100, 300, 'V'), line(100, 150, 300, 'N'), line(5000, 5000, 400, 'V'),
    line(100, 200, 300, '*'), line(100, 250, 300, 'G'), { properties: { etat: 'R' }, geometry: null }
  ])
  // Unmeasured stretches are left out.
  assert.equal(grid.length, 1000)
  assert.equal(grid.mean, 0.3)
  assert.equal(grid.cells.length, 2)
  const sent = JSON.parse(JSON.stringify(grid))
  assert.ok(Math.abs(jamAt(sent, 250, 120) - (0.5 * 0.8 + 0.3 * 0.2)) < 0.02)
  // Far from any measurement the city as a whole answers.
  assert.equal(jamAt(sent, -4000, -4000), 0.3)
  assert.equal(jamAt(null, 0, 0), 0)
  assert.ok(trafficDensity(sent, 250, 120, 8.5, 1) > trafficDensity(sent, 5200, 5000, 8.5, 1))
  assert.ok(trafficDensity(sent, 250, 120, 8.5, 1) <= 2)
  assert.ok(trafficDensity(null, 0, 0, 3, 1) < 0.15)
})

const answers = {
  'api.open-meteo.com': { current: { weather_code: 63, cloud_cover: 100, precipitation: 1.2, temperature_2m: 8.6 } },
  'air-quality-api.open-meteo.com': { current: { european_aqi: 35 }, hourly: { european_aqi: [...Array(24).fill(30), ...Array(23).fill(40), 71] } },
  'data.grandlyon.com': { features: [line(0, 0, 500, 'O')] }
}
function services() {
  const calls = []
  let down = false
  const request = async url => {
    const host = new URL(url).host
    calls.push(host)
    if (down) throw Error('down')
    return { ok: true, json: async () => answers[host] }
  }
  return { calls, request, fail: state => { down = state } }
}

test('The server asks each service at its own pace and keeps the last answer', async () => {
  const net = services()
  let now = 1e12
  const conditions = liveConditions({ request: net.request, clock: () => now })
  const first = await conditions('awt')
  assert.equal(first.weather.mode, 'rain')
  assert.equal(first.weather.temperature, 9)
  // The crown shows tomorrow's worst hour.
  assert.deepEqual([first.air.now, first.air.tomorrow], [35, 71])
  assert.equal(first.traffic.mean, 0.5)
  assert.equal(net.calls.length, 3)
  // Only what is asked for is fetched, and nothing twice in a row.
  assert.equal((await conditions('a')).weather, null)
  await conditions('awt')
  assert.equal(net.calls.length, 3)
  // Traffic is renewed after three minutes, weather after ten.
  now += 200000
  await conditions('awt')
  await new Promise(setImmediate)
  assert.deepEqual(net.calls.slice(3), ['data.grandlyon.com'])
  // A service that is down keeps its last answer and is left alone for a minute.
  net.fail(true)
  now += 700000
  const stale = await conditions('awt')
  await new Promise(setImmediate)
  assert.equal(stale.weather.mode, 'rain')
  const tried = net.calls.length
  now += 30000
  await conditions('awt')
  assert.equal(net.calls.length, tried)
  now += 40000
  await conditions('awt')
  assert.ok(net.calls.length > tried)
})

test('The live route only answers the pages of the game', async () => {
  const net = services()
  const handler = liveHandler({ request: net.request })
  const call = async (method, headers, url = '/?need=awx') => {
    const res = { writeHead(status, head) { this.status = status; this.head = head; return this }, end(body) { this.body = body } }
    await handler({ method, headers, url }, res)
    return res
  }
  assert.equal((await call('POST', {})).status, 405)
  assert.equal((await call('GET', { 'sec-fetch-site': 'cross-site' })).status, 403)
  assert.equal(net.calls.length, 0)
  const answer = await call('GET', { 'sec-fetch-site': 'same-origin' })
  assert.equal(answer.status, 200)
  assert.equal(answer.head['Cache-Control'], 'no-store')
  const body = JSON.parse(answer.body)
  assert.equal(body.weather.label, 'Pluie')
  // The unknown letter of the request is ignored: no traffic was asked for.
  assert.equal(body.traffic, null)
})

test('The game asks its own server, sparingly, and forgets stale answers', async () => {
  const asked = []
  let now = 1e12, online = true
  const request = async url => {
    asked.push(url)
    return { ok: true, json: async () => ({ weather: { mode: 'rain', at: now }, air: { now: 30, tomorrow: 50, at: now }, traffic: { mean: 0.1, cells: [], at: now - 2e6 } }) }
  }
  const live = createLive({ request, clock: () => now, online: () => online })
  live.refresh({})
  await new Promise(setImmediate)
  assert.deepEqual(asked, ['/api/live?need=a'])
  assert.equal(live.state.air.tomorrow, 50)
  // An answer already too old is not kept.
  assert.equal(live.state.traffic, null)
  live.refresh({})
  assert.equal(asked.length, 1)
  // A setting just switched on is answered at once.
  live.refresh({ weather: true, traffic: true })
  await new Promise(setImmediate)
  assert.equal(asked[1], '/api/live?need=awt')
  now += 121000
  online = false
  live.refresh({ weather: true, traffic: true })
  assert.equal(asked.length, 2)
  // After an hour without news the weather is given up.
  now += 3600000
  live.refresh({ weather: true, traffic: true })
  assert.equal(live.state.weather, null)
  assert.equal(live.state.air.tomorrow, 50)
})

test('The lit skin of a tower follows its last metres', () => {
  // A square shaft fifty metres high under a pyramid of ten.
  const coords = [[0, 0, 0], [10, 0, 0], [10, 0, 10], [0, 0, 10], [0, 50, 0], [10, 50, 0], [10, 50, 10], [0, 50, 10], [5, 60, 5]]
  const idx = [0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7, 4, 5, 8, 5, 6, 8, 6, 7, 8, 7, 4, 8]
  const model = { coords, idx, x: 5, z: 5 }
  const walls = crown(model, 30, false)
  assert.equal(walls.height, 30)
  // Four walls of three triangles once cut at the foot of the crown, each lit on both sides.
  assert.equal(walls.position.length / 9, 4 * 3 * 2)
  for (let i = 0; i < walls.place.length; i += 3) assert.ok(walls.place[i + 1] >= 0 && walls.place[i + 1] <= 20.001)
  for (let i = 1; i < walls.position.length; i += 3) assert.ok(walls.position[i] >= 30 && walls.position[i] <= 50.001)
  const roof = crown(model, 30, true)
  assert.equal(roof.position.length / 9, 4)
  assert.equal(roof.height, 10)
  const sides = new Set()
  for (let i = 2; i < roof.place.length; i += 3) sides.add(roof.place[i].toFixed(2))
  assert.equal(sides.size, 4)
  // The skin stands clear of the model, on the outside.
  for (let i = 0; i < roof.position.length; i += 3) assert.ok(roof.position[i + 1] > 50)
})
