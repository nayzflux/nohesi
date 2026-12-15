// Exercise a native client against a second local pilot using the web API.
import { createServer } from 'node:http'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { resolve } from 'node:path'
import { raceHandler } from '../../scripts/rooms.mjs'

const handle = raceHandler()
let nativeSyncs = 0
const server = createServer((request, response) => {
  if (request.headers['user-agent'] !== 'DouaTestPeer') {
    response.on('finish', () => {
      if (response.statusCode === 200) nativeSyncs++
      else console.error('HTTP', response.statusCode)
    })
  }
  handle(request, response)
})
server.listen(0, '127.0.0.1')
await once(server, 'listening')
const origin = 'http://127.0.0.1:' + server.address().port

async function send(message) {
  const result = await fetch(origin + '/api/race', {
    method: 'POST',
    headers: { origin, 'content-type': 'application/json', 'user-agent': 'DouaTestPeer' },
    body: JSON.stringify(message)
  })
  if (!result.ok) throw new Error('HTTP ' + result.status)
  return result.json()
}

const room = await send({ action: 'create', name: 'Simone', density: 0, collisions: false })
let received = false
const update = setInterval(async () => {
  const state = await send({
    action: 'sync', room: room.room, token: room.token,
    pose: { x: 2935, z: -2708, y: 169.5, yaw: 2.84, pitch: 0, roll: 0, speed: 0, steer: 0, brake: false }
  })
  if (state.players.some(p => p.id !== room.id && p.pose)) received = true
}, 250)
const engine = process.env.UE_ROOT || 'C:/Program Files/Epic Games/UE_5.8'
const child = spawn(resolve(engine, 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'), [
  resolve('Unreal/Doua.uproject'), '-game', '-unattended', '-RenderOffscreen',
  '-nosound', '-NoLiveCoding', '-nosplash', '-nop4', '-windowed', '-ResX=960', '-ResY=540',
  '-DouaTest', '-PlayerName=Camille', '-Room=' + room.room, '-RoomServer=' + origin
], { windowsHide: true, stdio: 'ignore' })
const [code] = await once(child, 'close')
clearInterval(update)
server.close()
console.log({ code, nativeSyncs, received })
if (code || nativeSyncs < 4 || !received) process.exitCode = 1
