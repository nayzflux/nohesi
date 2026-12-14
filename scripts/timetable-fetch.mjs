// GTFS TCL stays in a local cache. Only the derived timetable is published.
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { homedir } from 'node:os'
import { join } from 'node:path'

const url = 'https://download.data.grandlyon.com/files/rdata/tcl_sytral.tcltheorique/GTFS_TCL.ZIP'
const out = process.env.LYON_TIMETABLES || 'F:/lyon-work/timetables'
const headers = { Accept:'application/zip,application/octet-stream' }
const request = () => fetch(url, { headers, redirect:'error', signal:AbortSignal.timeout(90000) })

let response = await request()
if (response.status === 401 || response.status === 403) {
  // Same local Data Grand Lyon account as scripts/tcl.mjs. Never redirect it
  // to a mirror, forward the response headers or put it in a command line.
  const path = join(homedir(), '.config', 'tui_map', 'transit_auth.json')
  const {username,password} = JSON.parse(await readFile(path, 'utf8'))
  if (!username || !password) throw Error('Missing local TCL configuration')
  headers.Authorization = 'Basic '+Buffer.from(username+':'+password).toString('base64')
  response = await request()
}
if (!response.ok) throw Error('GTFS TCL HTTP '+response.status)
const bytes = Buffer.from(await response.arrayBuffer())
if (bytes.length < 4 || bytes.readUInt32LE() !== 0x04034b50) throw Error('Expected the SYTRAL ZIP file')
const source = {url, sha256:createHash('sha256').update(bytes).digest('hex'),
  modified:response.headers.get('last-modified'), fetched:new Date().toISOString(), bytes:bytes.length}
await mkdir(out, {recursive:true})
const file = join(out, 'GTFS_TCL.zip')
await writeFile(file+'.tmp', bytes)
await rename(file+'.tmp', file)
await writeFile(file+'.json', JSON.stringify(source)+'\n')
console.log(source)
