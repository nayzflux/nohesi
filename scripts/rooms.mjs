import { randomBytes } from 'node:crypto'
import { isIP } from 'node:net'
import { contacts } from '../src/duel.js'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const alphabet = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
const lifetime = 90_000
const maxBytes = 8192
const actions = new Set(['create', 'join', 'sync', 'start', 'reset', 'options', 'leave'])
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
  const { x, y, z, yaw, speed, lateral = 0, pitch = 0, roll = 0, pitchRate = 0, rollRate = 0, vy = 0, steer = 0, brake = false, gate = 0, finished = false } = p
  check([x,y,z,yaw,speed,lateral,pitch,roll,pitchRate,rollRate,vy,steer].every(Number.isFinite) &&
    Math.abs(pitch)<=1e6 && Math.abs(roll)<=1e6 &&
    Math.abs(pitchRate)<=100 && Math.abs(rollRate)<=100 && Math.abs(vy)<=150 && Math.abs(steer)<=1.6 && typeof brake==='boolean' &&
    Math.abs(x) <= 10_000 && Math.abs(z) <= 10_000 && Math.abs(y) <= 2_000 &&
    Math.abs(yaw) <= 1e6 && Math.abs(speed) <= 250 && Math.abs(lateral)<=160 &&
    Number.isInteger(gate) && gate >= 0 && gate <= 100_000 && typeof finished === 'boolean')
  // Only relay the known scalar fields, never arbitrary client properties.
  return { x, y, z, yaw, speed, lateral, pitch, roll, pitchRate, rollRate, vy, steer, brake, gate, finished }
}

function settings(room,request) {
  const {collisions=room.collisions,density=room.density}=request
  check(typeof collisions==='boolean' && Number.isFinite(density) && density>=0 && density<=2)
  if(room.density!==density)room.fleet=undefined
  if(room.collisions!==collisions) {
    room.contacts=undefined
    for(const p of room.players.values())p.impacts=[]
  }
  room.collisions=collisions
  room.density=density
}

// Send a bounded journal, replayed in pages for late joins or dropped
// responses. Acknowledgements refer to immutable entries within this round.
function record(room,player,events,resolveDamage,now) {
  if(!resolveDamage||!player.pose||!events)return
  for(const [id,key,vx,vz] of events) {
    if(room.broken.size>=2048)break
    if(room.broken.has(id))continue
    const event=resolveDamage(id,key,player.pose)
    if(!event || Math.hypot(event.x-player.pose.x,event.z-player.pose.z)>165 ||
       Math.abs(event.y-player.pose.y)>30)continue
    const entry={...event,vx,vz,time:(now-room.createdAt)/1000}
    room.broken.set(id,entry)
    room.log.push(entry)
  }
}

export function raceLobby(clock = Date.now, world={}) {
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
    check(request.hits===undefined || Array.isArray(request.hits)&&request.hits.length<=16)
    const cursor=request.cursor??0, ack=request.ack??0
    check(Number.isSafeInteger(cursor)&&cursor>=0&&Number.isSafeInteger(ack)&&ack>=0)
    if(request.damage!==undefined){
      check(Array.isArray(request.damage)&&request.damage.length<=16)
      for(const row of request.damage){
        check(Array.isArray(row)&&row.length===4)
        const [id,key,vx,vz]=row
        check(typeof id==='string' && id.length<=80 && Number.isSafeInteger(key) &&
          Number.isFinite(vx)&&Number.isFinite(vz)&&Math.hypot(vx,vz)<300)
      }
    }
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
        room = { code:id, host:token, track:trackId(request.track), startAt:null, players:new Map(),
          createdAt:now, collisions:false, density:request.track?0:1, round:1, broken:new Map(), log:[] }
        settings(room,request)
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
      if(action==='options'){
        check(token===room.host,403,'host','Action réservée à l’hôte.')
        check(room.startAt===null,409,'started','Options verrouillées pendant la course.')
        settings(room,request)
      }
      if (action === 'start' || action === 'reset') {
        check(token === room.host, 403, 'host', 'Action réservée à l’hôte.')
        if (action === 'start') {
          check(room.track && room.startAt === null, 409, 'start', 'Départ indisponible.')
          room.startAt = now + 4000
        } else {
          if (request.track !== undefined) room.track = trackId(request.track)
          room.startAt = null
          room.fleet=room.contacts=undefined
          room.log=[]
          room.broken.clear()
          room.round++
          room.createdAt=now
          for (const other of room.players.values()) {
            other.finishMs = null
            other.impacts=[]
            if (other.pose) Object.assign(other.pose, { gate:0, finished:false })
          }
        }
      }
    }
    player.last = now
    const current=request.round==null||request.round===room.round
    if (pose && current) {
      const racing = room.startAt !== null && now >= room.startAt
      pose.gate = racing ? Math.max(player.pose?.gate ?? 0, pose.gate) : 0
      if (racing && pose.finished) player.finishMs ??= now - room.startAt
      pose.finished = player.finishMs !== null
      player.pose = pose
      player.poseAt=now
      if(request.respawn){
        player.impacts=[]
        for(const key of room.contacts?.keys()??[])if(key.split('/').includes(player.id))room.contacts.delete(key)
      }
    }
    const active=!room.track || room.startAt!==null && now>=room.startAt
    if(action==='sync' && current && active){
      record(room,player,request.damage,world.resolveDamage,now)
      if(room.collisions)contacts(room,now)
    }
    const traffic=room.density && active && current && player.pose && world.trafficFrame ?
      world.trafficFrame(room,player,now,request.hits??[]):[]
    const players = Array.from(room.players.values(), ({ id,name,pose,finishMs,poseAt }) =>
      ({ id,name,pose:pose&&now-poseAt<1800?{...pose,age:now-poseAt}:null,finishMs }))
    players.sort((a,b) => {
      if (a.finishMs !== null || b.finishMs !== null) return (a.finishMs ?? Infinity) - (b.finishMs ?? Infinity)
      return (b.pose?.gate ?? 0) - (a.pose?.gate ?? 0)
    })
    const offset=current && cursor<=room.log.length ? cursor : 0
    const damage=room.log.slice(offset,offset+48)
    return {
      room:room.code, token, id:player.id, host:room.players.get(room.host).id,
      track:room.track, now, startAt:room.startAt, players,
      collisions:room.collisions, density:room.density, round:room.round, createdAt:room.createdAt,
      traffic, damage, cursor:offset+damage.length,
      impacts:room.collisions?(player.impacts??[]).filter(hit=>hit.seq>ack):[]
    }
  }
}

function local(address) {
  const ip = address?.replace(/^::ffff:/i, '')
  if (isIP(ip) === 6) return ip === '::1' || /^(f[cd]..|fe[89ab].):/i.test(ip)
  return isIP(ip) === 4 && /^(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.)/.test(ip)
}

function sameOrigin(req, publicOrigin) {
  const { origin, host, 'sec-fetch-site':site } = req.headers
  if(site && site!=='same-origin')return false
  if(publicOrigin)return origin===publicOrigin && host===new URL(publicOrigin).host
  if (!local(req.socket.remoteAddress)) return false
  const expected = (req.socket.encrypted ? 'https://' : 'http://') + host
  if (origin !== expected) return false
  let hostname
  try { hostname = new URL(expected).hostname.replace(/^\[|\]$/g,'') }
  catch { return false }
  return hostname === 'localhost' || local(hostname)
}

// Lazy in Vite: avoid bundling the entire Lyon road graph into its config.
// The standalone server supplies preloaded modules when listening online.
export async function loadWorld(){
  const load=name=>import(pathToFileURL(resolve('scripts',name+'.mjs')).href)
  const [traffic,damage]=await Promise.all([load('traffic'),load('damage')])
  return {trafficFrame:traffic.trafficFrame,resolveDamage:damage.resolveDamage}
}

export function raceHandler({publicOrigin,world,lazy=false,load=loadWorld}={}) {
  let lobby=lazy?null:raceLobby(Date.now,world), loading
  const windows=new Map()
  function limit(key,max){
    const now=Date.now()
    const old=windows.get(key)
    if(old && old.end>now)return ++old.count<=max
    if(windows.size>=4096)for(const [id,entry] of windows)if(entry.end<=now)windows.delete(id)
    if(windows.size>=4096)return false
    windows.set(key,{end:now+1000,count:1})
    return true
  }
  return async (req,res) => {
    const send = (status, data) => {
      res.writeHead(status, { 'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store' })
      res.end(JSON.stringify(data))
    }
    try {
      check(req.method === 'POST', 405, 'method', 'POST requis.')
      check(sameOrigin(req,publicOrigin), 403, 'origin', 'Ouvre le jeu depuis le serveur du salon.')
      const source=req.socket.remoteAddress
      check(limit(source,300),429,'rate','Trop de requêtes.')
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
      if(request?.action==='create'||request?.action==='join')
        check(limit('join:'+source,12),429,'rate','Patiente avant de réessayer.')
      if(!lobby) {
        loading??=load().then(world=>raceLobby(Date.now,world)).catch(error=>{
          loading=undefined
          throw error
        })
        lobby=await loading
      }
      send(200, lobby(request))
    } catch (e) {
      if (e.status) send(e.status, { code:e.code, error:e.message })
      else send(400, { code:'invalid', error:'Message illisible.' })
    }
  }
}

export function privateRooms() {
  const install = server => {
    server.middlewares.use('/api/race', raceHandler({lazy:true}))
  }
  return { name:'private-rooms', configureServer:install, configurePreviewServer:install }
}
