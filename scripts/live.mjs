import { roadClosures } from './worksites.mjs'
import { skyOf, trafficGrid } from '../src/live.js'

// Real conditions in Lyon, read by the server so that players' browsers never
// talk to the data services themselves. None of these needs an account.
const lyon = 'latitude=45.7578&longitude=4.8337&timezone=Europe%2FParis'
// The map of the game, in degrees.
const box = '4.7596,45.6887,4.9262,45.8096'
const sources = {
  weather: {
    every: 600000,
    url: 'https://api.open-meteo.com/v1/forecast?' + lyon + '&current=weather_code,cloud_cover,precipitation,temperature_2m',
    read({ current }) {
      const now = { code: Number(current.weather_code), cover: Number(current.cloud_cover), rain: Number(current.precipitation) }
      if (!Number.isFinite(now.code)) throw Error('weather')
      return { ...now, ...skyOf(now), temperature: Math.round(Number(current.temperature_2m)) }
    }
  },
  air: {
    every: 3600000,
    url: 'https://air-quality-api.open-meteo.com/v1/air-quality?' + lyon + '&current=european_aqi&hourly=european_aqi&forecast_days=2',
    // The crown of the Incity tower shows the forecast for the next day: its
    // worst hour, as the Atmo index does.
    read({ current, hourly }) {
      const now = Number(current.european_aqi)
      if (!Number.isFinite(now)) throw Error('air')
      const tomorrow = (hourly?.european_aqi ?? []).slice(24, 48).filter(Number.isFinite)
      return { now, tomorrow: tomorrow.length ? Math.max(...tomorrow) : now }
    }
  },
  traffic: {
    every: 180000,
    // Only the stretches of the map whose state is measured.
    url: 'https://data.grandlyon.com/geoserver/ogc/features/v1/collections/metropole-de-lyon:pvo_patrimoine_voirie.pvotrafic/items' +
      '?f=application/geo%2Bjson&limit=5000&bbox=' + box + '&filter-lang=cql-text&filter=' + encodeURIComponent("etat IN ('V','O','R','N')"),
    read({ features }, now) {
      if (!Array.isArray(features)) throw Error('traffic')
      // A reported closure is a navigation constraint, not a jam.
      const current=features.filter(({properties:p})=>{
        if(!p || !['V','O','R'].includes(p.etat) || p.est_a_jour===false)return false
        if(!('last_update' in p))return p.est_a_jour===undefined
        const age=now-Date.parse(p.last_update)
        return age>=-60000 && age<300000
      })
      return {...trafficGrid(current),closures:roadClosures(features,now)}
    }
  }
}

// Each service is asked at its own pace, whoever is playing. An answer is
// kept until the next good one; after a failure the service is left alone for
// a minute.
export function liveConditions({ request = fetch, clock = Date.now } = {}) {
  const kept = {}
  async function read(name) {
    const source = sources[name]
    const entry = kept[name] ??= { next: 0, value: null, pending: null }
    if (clock() >= entry.next && !entry.pending) {
      entry.next = clock() + source.every
      entry.pending = request(source.url, { redirect: 'error', signal: AbortSignal.timeout(15000), headers: { Accept: 'application/json' } })
        .then(response => {
          if (!response.ok) throw Error(name + ' HTTP ' + response.status)
          return response.json()
        })
        .then(data => { entry.value = { ...source.read(data,clock()), at: clock() } })
        .catch(() => { entry.next = clock() + 60000 })
        .finally(() => { entry.pending = null })
    }
    // Only the very first caller waits; the others get the last answer.
    if (!entry.value && entry.pending) await entry.pending
    return entry.value
  }
  return async (need = 'a') => {
    const [weather, air, traffic] = await Promise.all([
      need.includes('w') ? read('weather') : null, need.includes('a') ? read('air') : null, need.includes('t') ? read('traffic') : null
    ])
    return { time: clock(), weather, air, traffic }
  }
}

// GET /api/live?need=awt, for the pages of the game only.
export function liveHandler(options) {
  const conditions = liveConditions(options)
  return async (req, res) => {
    if (req.method !== 'GET') return res.writeHead(405).end()
    if (req.headers['sec-fetch-site'] === 'cross-site') return res.writeHead(403).end()
    const need = (new URL(req.url, 'http://local').searchParams.get('need') ?? 'a').replace(/[^awt]/g, '').slice(0, 3)
    const body = JSON.stringify(await conditions(need).catch(() => ({ time: Date.now() })))
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' })
    res.end(body)
  }
}

// The same route on the development and preview servers.
export function liveFeed() {
  const install = server => { server.middlewares.use('/api/live', liveHandler()) }
  return { name: 'live-conditions', configureServer: install, configurePreviewServer: install }
}
