// Package only the compiled game and a self-contained Node server. No source
// checkout, environment file, cache, account or local npm install is copied.
import { isBuiltin } from 'node:module'
import { build } from 'esbuild'
import { Zip, ZipDeflate, ZipPassThrough } from 'fflate'
import { closeSync, existsSync, openSync, readdirSync, readFileSync, renameSync, writeFileSync, writeSync } from 'node:fs'
import { basename, resolve } from 'node:path'
import { createHash } from 'node:crypto'
import { streetVersion } from './street-version.mjs'
import tiles from '../src/map/tiles.js'

const name=resolve(process.argv[2]||'Rhone-Rush-Lyon-Windows.zip')
if(!name.endsWith('.zip')||existsSync(name)||existsSync(name+'.sha256'))throw Error('Choisir un nouveau nom de fichier ZIP.')
const version=streetVersion()
const streets='streets/'+version+'/'
const files=['index.html','licences/buildings.json']
function list(folder,pattern){
  return readdirSync('dist/'+folder,{withFileTypes:true}).filter(e=>e.isFile()&&pattern.test(e.name))
    .map(e=>folder+e.name).sort()
}
const assets=list('assets/',/^[\w.-]+\.(?:css|js|woff2?)$/)
const blocks=list('buildings/',/^[a-f0-9]{20}\.bin$/)
const panorama=list('panorama/',/^[a-f0-9]{20}\.bin$/)
const js=assets.filter(x=>x.endsWith('.js'))
if(js.length!==1||!blocks.length||panorama.length!==1)throw Error('Exécuter npm run build avant de créer le ZIP.')
const bundle=readFileSync('dist/'+js[0],'utf8')
const expected=new Set(bundle.match(/[a-f0-9]{20}/g))
if(!bundle.includes(version)||!panorama.every(f=>bundle.includes(f))||
   blocks.some(f=>!expected.has(basename(f,'.bin'))))throw Error('Build incohérent, relancer npm run build.')
files.push(...assets,...list('licences/',/^[\w-]+\.txt$/),...blocks,...panorama,
  ...Object.keys(tiles).map(id=>streets+id+'.bin'))

const server=await build({entryPoints:['scripts/server.mjs'],platform:'node',bundle:true,target:'node22',
    format:'esm',splitting:true,outExtension:{'.js':'.mjs'},legalComments:'eof',
    minify:true,metafile:true,write:false,outdir:'scripts'})
for(const [file,out] of Object.entries(server.metafile.outputs)){
  for(const entry of out.imports)if(entry.external&&!isBuiltin(entry.path))
    throw Error('Dépendance externe dans '+file+' : '+entry.path)
}

const hash=createHash('sha256')
const fd=openSync(name+'.part','wx')
let bytes=0,done=false,count=0
const zip=new Zip((error,data,final)=>{
  if(error)throw error
  hash.update(data)
  let pos=0
  while(pos<data.length)pos+=writeSync(fd,data,pos,data.length-pos)
  bytes+=data.length
  done=final
})
function add(file,data){
  if(!data.length)throw Error('Fichier vide : '+file)
  const path='Rhone Rush/'+file
  const stream=/\.(?:bin|woff2?)$/.test(file)?new ZipPassThrough(path):new ZipDeflate(path,{level:4})
  zip.add(stream)
  stream.push(data,true)
  count++
}
try{
  for(const file of ['Jouer.cmd','Configurer TCL.cmd','LISEZ-MOI.txt']){
    const text=readFileSync('scripts/portable/'+file,'utf8').replace(/\r?\n/g,'\r\n')
    add(file,Buffer.from(text))
  }
  for(const file of server.outputFiles)add('scripts/'+basename(file.path),file.contents)
  for(const file of files)add('dist/'+file,readFileSync('dist/'+file))
  zip.end()
  if(!done)throw Error('ZIP incomplet')
}finally{closeSync(fd)}
renameSync(name+'.part',name)
const digest=hash.digest('hex')
writeFileSync(name+'.sha256',digest+'  '+basename(name)+'\n',{flag:'wx'})
console.log({name,digest,bytes,count,version,streets:Object.keys(tiles).length,buildings:blocks.length})
