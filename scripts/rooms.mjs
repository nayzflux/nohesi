import { randomBytes } from 'node:crypto'
import { isIP } from 'node:net'

const alphabet = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
const lifetime = 90_000
const maxBytes = 2048
const actions = new Set(['create', 'join', 'sync', 'start', 'reset', 'leave'])
const code = () => Array.from(randomBytes(10), byte => alphabet[byte & 31]).join('')

function check(ok, status = 400, code = 'invalid', message = 'Demande de salon invalide.') {
  if (!ok) throw Object.assign(new Error(message), { status, code })
}

function trackId(value) {
  if (value == null) return null
  check(typeof value === 'string' && /^[a-z0-9-]{1,64}$/.test(value))
  return value
}

function position(p) {
  if (p == null) return null
  const { x, y, z, yaw, speed, gate = 0, finished = false } = p
  check([x,y,z,yaw,speed].every(Number.isFinite) &&
    Math.abs(x) <= 10_000 && Math.abs(z) <= 10_000 && Math.abs(y) <= 2_000 &&
    Math.abs(yaw) <= 1e6 && Math.abs(speed) <= 250 &&
    Number.isInteger(gate) && gate >= 0 && gate <= 100_000 && typeof finished === 'boolean')
  // Only relay the known scalar fields, never arbitrary client properties.
  return { x, y, z, yaw, speed, gate, finished }
}

// Each Vite server owns its own small, in-memory lobby. Progress is reported
// by friends' clients. The server controls membership, starts and finish times.
export function raceLobby(clock = Date.now) {
  const rooms = new Map()
  function remove(room, token) {
    room.players.delete(token)
    if (!room.players.size) rooms.delete(room.code)
    else if (room.host === token) room.host = room.players.keys().next().value
  }
  function expire(now) {
    for (const room of rooms.values()) for (const [token, player] of room.players) {
      if (now - player.last >= lifetime) remove(room, token)
    }
  }
  return request => {
    check(request && actions.has(request.action))
    const now = clock()
    expire(now)
    const { action } = request
    const pose = position(request.pose)
    let room, token = request.token, player
    if (action !== 'create') {
      check(typeof request.room === 'string' && /^[a-z0-9]{10}$/i.test(request.room))
      room = rooms.get(request.room.toUpperCase())
      check(room, 404, 'missing', 'Salon introuvable ou expiré.')
    }
    if (action === 'create' || action === 'join') {
      check(typeof request.name === 'string')
      const name = request.name.trim()
      check(name && [...name].length <= 20 && !/[\p{Cc}\p{Cf}<>]/u.test(name),
        400, 'name', 'Choisis un pseudo de 1 à 20 caractères.')
      token = randomBytes(24).toString('hex')
      if (action === 'create') {
        check(rooms.size < 128, 503, 'busy', 'Trop de salons actifs. Réessaie dans un instant.')
        let id = code()
        while (rooms.has(id)) id = code()
        room = { code:id, host:token, track:trackId(request.track), startAt:null, players:new Map() }
        rooms.set(id, room)
      }
      check(room.startAt === null, 409, 'started', 'La course a déjà commencé.')
      check(room.players.size < 6, 409, 'full', 'Ce salon est complet.')
      player = { id:randomBytes(10).toString('hex'), name, pose:null, finishMs:null, last:now }
      room.players.set(token, player)
    } else {
      player = room.players.get(token)
      check(player, 403, 'session', 'Session de pilote invalide ou expirée.')
      if (action === 'leave') {
        remove(room, token)
        return { ok:true }
      }
      if (action === 'start' || action === 'reset') {
        check(token === room.host, 403, 'host', 'Action réservée à l’hôte.')
        if (action === 'start') {
          check(room.track && room.startAt === null, 409, 'start', 'Départ indisponible.')
          room.startAt = now + 4000
        } else {
          if (request.track !== undefined) room.track = trackId(request.track)
          room.startAt = null
          for (const other of room.players.values()) {
            other.finishMs = null
            if (other.pose) Object.assign(other.pose, { gate:0, finished:false })
          }
        }
      }
    }
    player.last = now
    if (pose) {
      const racing = room.startAt !== null && now >= room.startAt
      pose.gate = racing ? Math.max(player.pose?.gate ?? 0, pose.gate) : 0
      if (racing && pose.finished) player.finishMs ??= now - room.startAt
      pose.finished = player.finishMs !== null
      player.pose = pose
    }
    const players = Array.from(room.players.values(), ({ id,name,pose,finishMs }) =>
      ({ id,name,pose,finishMs }))
    players.sort((a,b) => {
      if (a.finishMs !== null || b.finishMs !== null) return (a.finishMs ?? Infinity) - (b.finishMs ?? Infinity)
      return (b.pose?.gate ?? 0) - (a.pose?.gate ?? 0)
    })
    return {
      room:room.code, token, id:player.id, host:room.players.get(room.host).id,
      track:room.track, now, startAt:room.startAt, players
    }
  }
}

function local(address) {
  const ip = address?.replace(/^::ffff:/i, '')
  if (isIP(ip) === 6) return ip === '::1' || /^(f[cd]..|fe[89ab].):/i.test(ip)
  return isIP(ip) === 4 && /^(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.)/.test(ip)
}

function sameOrigin(req) {
  const { origin, host, 'sec-fetch-site':site } = req.headers
  if (!local(req.socket.remoteAddress) || (site && site !== 'same-origin')) return false
  const expected = (req.socket.encrypted ? 'https://' : 'http://') + host
  if (origin !== expected) return false
  let hostname
  try { hostname = new URL(expected).hostname.replace(/^\[|\]$/g,'') }
  catch { return false }
  return hostname === 'localhost' || local(hostname)
}

export function raceHandler() {
  const lobby = raceLobby()
  return async (req,res) => {
    const send = (status, data) => {
      res.writeHead(status, { 'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store' })
      res.end(JSON.stringify(data))
    }
    try {
      check(req.method === 'POST', 405, 'method', 'POST requis.')
      check(sameOrigin(req), 403, 'origin', 'Accès limité au jeu sur le réseau local.')
      check(req.headers['content-type']?.split(';')[0].trim().toLowerCase() === 'application/json',
        415, 'content', 'JSON requis.')
      const size = n => check(n <= maxBytes, 413, 'large', 'Message trop volumineux.')
      size(Number(req.headers['content-length'] ?? 0))
      const chunks = []
      let n = 0
      for await (const chunk of req) {
        n += chunk.length
        size(n)
        chunks.push(chunk)
      }
      const request = JSON.parse(Buffer.concat(chunks).toString('utf8'))
      send(200, lobby(request))
    } catch (e) {
      if (e.status) send(e.status, { code:e.code, error:e.message })
      else send(400, { code:'invalid', error:'Message illisible.' })
    }
  }
}

export function privateRooms() {
  const install = server => {
    server.middlewares.use('/api/race', raceHandler())
  }
  return { name:'private-rooms', configureServer:install, configurePreviewServer:install }
}
