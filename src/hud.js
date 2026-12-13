import { road, zone } from './road.js'
import { drawStreets, drawRoute } from './atlas.js'
import { clamp } from './physics.js'

const get = id => document.getElementById(id)
const map = get('map').getContext('2d')
const tach = get('tach').getContext('2d')
const lime = '#d3ff39'
const white = '#fafbf7'
const format = new Intl.NumberFormat('fr-FR')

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
  drawRoute(map, route, 9, Math.max(0, (route?.index ?? 0) - 2))
  map.fillStyle = '#313744'
  for (const t of game.traffic) {
    const p = road(t.s, t.offset)
    map.fillRect(p.x - 2, p.z - 3, 4, 6)
  }
  map.restore()
  map.save()
  map.translate(190, 218)
  map.fillStyle = lime
  map.lineJoin = 'round'
  line(map, '#151925', 8, [0, -29], [21, 20], [0, 11], [-21, 20], [0, -29])
  map.fill()
  map.restore()
}

function gauge(rpm) {
  tach.clearRect(0, 0, 540, 540)
  tach.save()
  tach.translate(270, 270)
  const shade = tach.createRadialGradient(0, 0, 98, 0, 0, 268)
  shade.addColorStop(0, '#11182793')
  shade.addColorStop(0.75, '#121622c9')
  shade.addColorStop(1, '#10172500')
  tach.fillStyle = shade
  tach.fillRect(-270, -270, 540, 540)
  const angle = n => (0.78 + n * 0.16) * Math.PI
  function arc(radius, start, end, color, width) {
    tach.beginPath()
    tach.arc(0, 0, radius, angle(start), angle(end))
    tach.lineWidth = width
    tach.strokeStyle = color
    tach.stroke()
  }
  arc(238, 0, 9, '#e8e8f082', 3)
  arc(225, 0, 8, '#f0f3ff59', 15)
  arc(225, 8, 9, '#ff483c', 15)
  arc(225, 0, rpm / 1000, lime, 15)
  tach.textAlign = 'center'
  tach.textBaseline = 'middle'
  tach.font = '700 24px Barlow'
  for (let i = 0; i <= 45; i++) {
    const a = angle(i / 5)
    const xy = r => [r * Math.cos(a), r * Math.sin(a)]
    const major = i % 5 === 0
    const color = i >= 40 ? '#ff6150' : white
    line(tach, color, major ? 5 : 2, xy(213), xy(major ? 194 : 205))
    if (major) {
      tach.fillStyle = color
      tach.fillText(i / 5, ...xy(174))
    }
  }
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

const arrows = [[2.2, '↶'], [1.1, '←'], [0.42, '↖'], [-0.42, '↑'], [-1.1, '↗'], [-2.2, '→'], [-9, '↷']]
const metres = d => d >= 950 ? (d / 1000).toFixed(1).replace('.', ',') + ' km' : Math.round(d / 10) * 10 + ' m'

// Next instruction of the GPS under the mini-map.
function guidance(route, nav) {
  get('guide').hidden = !route || !nav
  if (!route || !nav) return
  const { turn, remaining } = nav
  const near = turn && turn.distance < 600
  get('turn').textContent = near ? arrows.find(([limit]) => -turn.angle >= limit)[1] : '↑'
  get('guideText').textContent = near ? metres(turn.distance) + ' · ' + turn.name : 'Arrivée dans ' + metres(remaining)
}

export function updateHud(game, started, route, nav) {
  const { score, car } = game
  get('hints').style.opacity = started ? 0 : 1
  get('score').textContent = format.format(score.total)
  get('best').textContent = format.format(score.record)
  get('gear').textContent = car.speed < -0.3 ? 'R' : car.gear
  get('speed').textContent = Math.round(Math.abs(car.speed) * 3.6)
  get('zone').textContent = zone(game.location.s)
  get('absLight').style.color = !game.aids.abs ? '#969698' : car.absActive ? '#ff9736' : lime
  get('tcLight').style.color = !game.aids.tc ? '#969698' : car.tcActive ? '#ff9736' : lime
  get('message').textContent = score.flash > 0 ? score.message : ''
  get('pending').textContent = score.pending ? format.format(score.pending) + '  ×' + score.multiplier : ''
  get('timer').style.transform = 'scaleX(' + clamp(score.time / 4, 0, 1) + ')'
  minimap(game, route)
  guidance(route, nav)
  gauge(car.rpm)
  if (!get('telemetry').hidden) telemetry(car)
}
