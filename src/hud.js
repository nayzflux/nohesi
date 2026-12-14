import { estimate, metres } from './gps.js'
import { trafficPose, zone } from './road.js'
import { drawStreets, drawRoute } from './atlas.js'
import { clamp } from './physics.js'
import { radars, radarAhead, tolerated } from './radars.js'
import { losing } from './police.js'

const get = id => document.getElementById(id)
const map = get('map').getContext('2d')
const tach = get('tach').getContext('2d')
const lime = '#d3ff39'
const white = '#fafbf7'
const format = new Intl.NumberFormat('fr-FR')

// Keep text nodes stable while the car remains on the same road, gear or score.
function label(id, value) {
  const node = get(id)
  const text = String(value)
  if (node.textContent !== text) node.textContent = text
}

function line(ctx, color, width, ...points) {
  ctx.beginPath()
  for (const [x, y] of points) ctx.lineTo(x, y)
  ctx.strokeStyle = color
  ctx.lineWidth = width
  ctx.stroke()
}

export function minimap(game, route) {
  const { car, location } = game
  const s = location.s
  map.save()
  map.fillStyle = '#1c212ef7'
  map.fillRect(0, 0, 380, 380)
  map.translate(190, 218)
  map.rotate(-car.yaw)
  map.scale(0.82, 0.82)
  map.translate(-car.x, -car.z)
  drawStreets(map, s)
  drawRoute(map, route, 11, Math.max(0, (route?.index ?? 0) - 2), 510)
  map.fillStyle = '#d5ebff'
  for (const t of game.traffic) {
    const p = trafficPose(t)
    map.fillRect(p.x - 2, p.z - 3, 4, 6)
  }
  // Speed cameras within reach of the map, as small prohibition signs.
  if (game.patrols) {
    for (const radar of radars()) {
      if (Math.abs(radar.x - car.x) > 290 || Math.abs(radar.z - car.z) > 290) continue
      map.beginPath()
      map.arc(radar.rx, radar.rz, 9, 0, Math.PI * 2)
      map.fillStyle = white
      map.fill()
      map.strokeStyle = '#e0202a'
      map.lineWidth = 4.5
      map.stroke()
    }
    map.fillStyle = '#d5ebff'
  }
  map.restore()
  // The world rotates around the car, but north follows the circular bezel.
  map.save()
  map.translate(190 - Math.sin(car.yaw) * 161, 190 - Math.cos(car.yaw) * 161)
  map.beginPath()
  map.arc(0, 0, 21, 0, Math.PI * 2)
  map.fillStyle = '#091221'
  map.fill()
  map.strokeStyle = '#cad6e9'
  map.lineWidth = 2
  map.stroke()
  map.textAlign = 'center'
  map.fillStyle = white
  map.font = '700 27px Barlow'
  map.fillText('N', 0, 9)
  map.restore()
  map.save()
  map.translate(190, 218)
  map.fillStyle = lime
  map.lineJoin = 'round'
  line(map, '#151925', 8, [0, -29], [21, 20], [0, 11], [-21, 20], [0, -29])
  map.fill()
  map.restore()
}

// Keep the graduations and diffuse instrument shadow out of the frame loop.
const face = document.createElement('canvas')
face.width = face.height = 540
const angle = n => (0.78 + n * 0.16) * Math.PI
const tickLength = 226 * 0.16 * Math.PI / 5
function sweep(ctx, start, end, color) {
  ctx.beginPath()
  ctx.arc(0, 0, 226, angle(start), angle(end))
  ctx.setLineDash([tickLength - 3, 3])
  ctx.lineWidth = 20
  ctx.strokeStyle = color
  ctx.stroke()
  ctx.setLineDash([])
}

function paintFace() {
  const ctx = face.getContext('2d')
  ctx.save()
  ctx.clearRect(0, 0, 540, 540)
  ctx.translate(270, 270)
  const shade = ctx.createRadialGradient(0, 0, 65, 0, 0, 268)
  shade.addColorStop(0, '#0f182a94')
  shade.addColorStop(0.81, '#101829db')
  shade.addColorStop(0.9, '#111827de')
  shade.addColorStop(1, '#0b132300')
  ctx.fillStyle = shade
  ctx.fillRect(-270, -270, 540, 540)
  ctx.beginPath()
  ctx.arc(0, 0, 245, 0, Math.PI * 2)
  ctx.lineWidth = 2
  ctx.strokeStyle = '#d7e6ff61'
  ctx.stroke()
  sweep(ctx, 0, 8, '#d4e4ff52')
  sweep(ctx, 8, 9, '#ff5547')
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.font = '700 25px Barlow'
  for (let i = 0; i <= 45; i++) {
    const a = angle(i / 5)
    const xy = r => [r * Math.cos(a), r * Math.sin(a)]
    const major = i % 5 === 0
    const color = i >= 40 ? '#ff6150' : white
    line(ctx, color, major ? 5 : 2, xy(210), xy(major ? 190 : 203))
    if (major) {
      ctx.fillStyle = color
      ctx.fillText(i / 5, ...xy(171))
    }
  }
  ctx.restore()
}
paintFace()
document.fonts.ready.then(paintFace)

function gauge(rpm) {
  const level = clamp(rpm / 1000, 0, 9)
  tach.clearRect(0, 0, 540, 540)
  tach.drawImage(face, 0, 0)
  tach.save()
  tach.translate(270, 270)
  sweep(tach, 0, Math.min(8, level), lime)
  if (level > 8) sweep(tach, 8, level, '#ffb19a')
  tach.rotate(angle(level))
  line(tach, white, 5, [210, 0], [243, 0])
  tach.restore()
}

const forces = get('telemetry').getContext('2d')

function telemetry(car) {
  const ctx = forces
  const g = Math.hypot(car.ax, car.ay) / 9.81
  const scale = 56 / (Math.max(1.5, g) * 9.81)
  ctx.clearRect(0, 0, 510, 172)
  ctx.save()
  ctx.translate(255, 75)
  ctx.fillStyle = '#141828b0'
  ctx.beginPath()
  ctx.arc(0, 0, 66, 0, Math.PI * 2)
  ctx.fill()
  ctx.strokeStyle = '#fafbf796'
  ctx.lineWidth = 2
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(0, 0, 37, 0, Math.PI * 2)
  ctx.strokeStyle = '#fafbf74a'
  ctx.stroke()
  line(ctx, '#fafbf76a', 2, [-66, 0], [66, 0])
  line(ctx, '#fafbf76a', 2, [0, -66], [0, 66])
  // The marker moves as the driver's body would, opposite to acceleration.
  const x = -car.ay * scale
  const y = car.ax * scale
  const color = car.wheels.some(w => w.scrub > 0.25) ? '#ff9950' : lime
  line(ctx, color, 3, [0, 0], [x, y])
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.arc(x, y, 9, 0, Math.PI * 2)
  ctx.fill()
  ctx.textAlign = 'center'
  ctx.font = '700 23px Barlow'
  ctx.fillStyle = white
  ctx.fillText(g.toFixed(2).replace('.', ',') + ' G', 0, 92)
  function pedal(direction, name, amount, tint) {
    ctx.fillStyle = white
    ctx.fillText(name, 156 * direction, -8)
    line(ctx, '#ffffff55', 11, [87 * direction, 16], [225 * direction, 16])
    line(ctx, tint, 11, [87 * direction, 16], [(87 + 138 * amount) * direction, 16])
  }
  pedal(-1, 'FREIN', car.brakePressure, '#ff5443')
  pedal(1, 'GAZ', car.throttle, lime)
  ctx.restore()
}

const forward='M16 28V4m-9 9 9-9 9 9'
const turns=['M7 28V18Q7 7 19 7H26m-6 6 6-6-6-6','M7 28V18Q7 12 14 12H27m-7 7 7-7-7-7','M7 28V12a9 9 0 0 1 18 0v9m-6-6 6 6 6-6']
const finish='M7 29V4m0 1c8-5 12 5 20 0v12c-8 5-12-5-20 0'

// Repeat only the next manoeuvre, with the whole trip on a quieter line.
function guidance(route, nav) {
  get('guide').hidden = !route || !nav
  if (!route || !nav) return
  const {turn,remaining}=nav
  const near=turn && turn.distance<600
  const angle=near ? Math.abs(turn.angle) : 0
  const icon=get('turn')
  icon.setAttribute('d', near ? turns[angle>2.35 ? 2 : angle>1.1 ? 1 : 0] : !turn ? finish : forward)
  icon.setAttribute('transform',near && turn.angle<0 ? 'translate(32 0) scale(-1 1)' : '')
  label('guideDistance', nav.lost ? 'Recalcul…' : near && turn.distance < 6 ? 'Maintenant' : metres(turn?.distance ?? remaining))
  label('guideText', near ? turn.name : turn ? 'Continuer tout droit' : route.label)
  label('trip', metres(remaining) + ' · ' + estimate(nav.duration))
  get('guideProgress').style.transform='scaleX('+clamp(1-remaining/(route.total||1),0,1)+')'
}

// The camera flash, the warning before the next camera, and the patrol on the driver's tail.
function patrols(game) {
  const p = game.police
  const age = p?.flash ? game.elapsed - p.flash.time : -1
  // The camera fires twice: a full white frame, a short dip, a second frame that dies away.
  const burst = age < 0 || age > 0.8 ? 0 : age < 0.1 ? 1 : age < 0.22 ? 1 - 0.8 * (age - 0.1) / 0.12 : age < 0.32 ? 0.9 : 0.9 * (1 - (age - 0.32) / 0.48) ** 2
  get('flashed').style.opacity = 0.94 * burst
  const followed = !!p?.cars.length || !!p?.chase
  document.body.classList.toggle('chased', followed)
  get('pursuit').hidden = !followed
  get('lights').style.opacity = followed ? clamp(1.1 - p.near / 150, 0, 1) : 0
  if (followed) {
    label('pursuitGap', !p.chase ? 'Contrôle' : p.near < 1e4 ? metres(p.near) : 'En route')
    get('pursuitLost').style.transform = 'scaleX(' + losing(p) + ')'
  }
  const next = game.patrols && !p?.chase ? radarAhead(game.car) : null
  get('trap').hidden = !next
  if (!next) return
  label('trapLimit', next.radar.limit)
  label('trapGap', metres(next.distance))
  get('trap').classList.toggle('over', Math.abs(game.car.speed) * 3.6 > tolerated(next.radar.limit))
}

export function updateHud(game, started, route, nav) {
  const { score, car } = game
  get('hints').style.opacity = started ? 0 : 1
  label('score', format.format(score.total))
  label('best', format.format(score.record))
  label('gear', car.speed < -0.3 ? 'R' : car.gear)
  label('speed', Math.round(Math.abs(car.speed) * 3.6))
  label('zone', zone(game.location.s))
  get('absLight').style.color = !game.aids.abs ? '#969698' : car.absActive ? '#ff9736' : lime
  get('tcLight').style.color = !game.aids.tc ? '#969698' : car.tcActive ? '#ff9736' : lime
  label('message', score.flash > 0 ? score.message : '')
  label('pending', score.pending ? format.format(score.pending) + '  ×' + score.multiplier : '')
  get('timer').style.transform = 'scaleX(' + clamp(score.time / 4, 0, 1) + ')'
  minimap(game, route)
  guidance(route, nav)
  patrols(game)
  gauge(car.rpm)
  if (!get('telemetry').hidden) telemetry(car)
}
