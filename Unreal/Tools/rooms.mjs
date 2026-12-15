// Serve only the private room API, using the exact same protocol as the web game.
import { createServer } from 'node:http'
import { raceHandler } from '../../scripts/rooms.mjs'

const race = raceHandler()
const server = createServer((request, response) => {
  if (request.url === '/api/race') {
    race(request, response)
    return
  }
  response.writeHead(404)
  response.end()
})
server.listen(4180, '127.0.0.1', () => {
  console.log('Salons Rhône Rush sur ce PC. Fermer cette fenêtre pour arrêter.')
})
