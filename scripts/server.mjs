import { createServer } from 'node:http'
import { createReadStream } from 'node:fs'
import { stat } from 'node:fs/promises'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { raceHandler, loadWorld } from './rooms.mjs'
import { worksiteHandler } from './worksites.mjs'
import { liveHandler } from './live.mjs'

const mime = {
  html:'text/html; charset=utf-8', js:'text/javascript; charset=utf-8',
  css:'text/css; charset=utf-8', txt:'text/plain; charset=utf-8',
  woff:'font/woff', woff2:'font/woff2', bin:'application/octet-stream'
}
const immutable = /^\/(?:assets\/[\w.-]+\.(?:css|js|woff2?)|(?:buildings|panorama)\/[a-f0-9]{20}\.bin|streets\/[a-f0-9]{16}\/-?\d+\.bin)$/

// Only serve the built game. No source maps, raw data, TCL endpoint or .env.
// TLS terminates at the reverse proxy, which must preserve Host and Origin.
export function createGameServer({ publicOrigin, world, directory='dist' }={}) {
  if(publicOrigin && (!publicOrigin.startsWith('https://') || new URL(publicOrigin).origin!==publicOrigin))
    throw new Error('RUSH_ORIGIN doit être une origine HTTPS sans chemin ni barre finale.')
  const race=raceHandler({publicOrigin,world,lazy:!world})
  // Weather, air and traffic of the moment, fetched here and never by the page.
  const live=liveHandler()
  const works=worksiteHandler()
  return createServer({headersTimeout:10000,requestTimeout:15000},async (req,res)=>{
    res.setHeader('X-Content-Type-Options','nosniff')
    res.setHeader('Referrer-Policy','no-referrer')
    res.setHeader('Cache-Control','no-store')
    const reject=status=>{res.writeHead(status);res.end()}
    if(publicOrigin && req.headers.host!==new URL(publicOrigin).host)return reject(403)
    let path=req.url.split('?')[0]
    if(path==='/api/race')return race(req,res)
    if(path==='/api/worksites')return works(req,res)
    if(path==='/api/live')return live(req,res)
    if(req.method!=='GET' && req.method!=='HEAD')return reject(405)
    if(path==='/')path='/index.html'
    const cache=immutable.test(path)
    if(!cache && path!=='/index.html' && !/^\/licences\/[\w-]+\.txt$/.test(path))return reject(404)
    const file=join(directory,path)
    const info=await stat(file).catch(()=>null)
    if(!info?.isFile())return reject(404)
    res.setHeader('Content-Type',mime[path.split('.').at(-1)])
    res.setHeader('Content-Length',info.size)
    if(cache)res.setHeader('Cache-Control','public, max-age=31536000, immutable')
    if(req.method==='HEAD')return res.end()
    const stream=createReadStream(file)
    stream.on('error',()=>res.destroy())
    res.on('close',()=>stream.destroy())
    stream.pipe(res)
  })
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const {RUSH_ORIGIN:publicOrigin,RUSH_HOST:host='127.0.0.1',PORT='4180'}=process.env
  await stat('dist/index.html')
  const server=createGameServer({publicOrigin,world:await loadWorld()})
  server.listen(Number(PORT),host,()=>console.log('Rhône Rush',publicOrigin||'http://'+host+':'+server.address().port))
}
