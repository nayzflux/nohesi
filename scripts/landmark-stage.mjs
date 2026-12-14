// Run landmark-review/check/fallback on the unpublished set written by
// LYON_LANDMARK_STAGE=1 and landmark_extra.py --stage.
// node --import ./scripts/landmark-stage.mjs scripts/landmark-check.mjs --roads
import { registerHooks } from 'node:module'
import { pathToFileURL } from 'node:url'
import { dirname,join } from 'node:path'

const folder=join(dirname(process.env.LYON_MESH || 'F:/lyon-work/mesh-2023'),'landmark')
const staged=new Map(['landmark.js','landmark-extra.js','landmark-far.js'].map(file=>
  [new URL('../src/map/'+file,import.meta.url).href,pathToFileURL(join(folder,file)).href]))
registerHooks({
  resolve(name,context,resolve) {
    const next=resolve(name,context)
    const url=staged.get(next.url)
    return url?{ url,format:'module',shortCircuit:true }:next
  }
})
