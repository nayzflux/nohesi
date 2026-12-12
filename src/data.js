import { unzlibSync } from 'fflate'

// Containers written by scripts/geo/common.py: named typed arrays, deflated, base64.
const types = [Uint8Array, Int8Array, Uint16Array, Int16Array, Uint32Array, Int32Array, Float32Array]

export function decode(base64) {
  const text = atob(base64)
  const packed = new Uint8Array(text.length)
  for (let i = 0; i < text.length; i++) packed[i] = text.charCodeAt(i)
  const raw = unzlibSync(packed)
  const view = new DataView(raw.buffer, raw.byteOffset, raw.byteLength)
  const out = {}
  let p = 4
  for (let n = view.getUint32(0, true); n > 0; n--) {
    let name = ''
    for (let size = raw[p++]; size > 0; size--) name += String.fromCharCode(raw[p++])
    const type = types[raw[p++]]
    const length = view.getUint32(p, true)
    p += 4
    p += -p & 3
    const bytes = length * type.BYTES_PER_ELEMENT
    out[name] = new type(raw.buffer.slice(raw.byteOffset + p, raw.byteOffset + p + bytes))
    p += bytes
  }
  return out
}

export const text = bytes => new TextDecoder().decode(bytes)

// Map blocks are plain scripts calling __lyon(name, data): they load from file:// too.
const waiting = new Map()
const chunks = new Map()
if (typeof window !== 'undefined') {
  window.__lyon = (name, packed) => {
    const done = waiting.get(name)
    waiting.delete(name)
    if (done) done(packed)
  }
}

export function fetchChunk(name) {
  if (chunks.has(name)) return chunks.get(name)
  const promise = new Promise(resolve => {
    waiting.set(name, packed => resolve(decode(packed)))
    const script = document.createElement('script')
    script.src = 'lyon/' + name + '.js'
    script.onload = () => script.remove()
    script.onerror = () => {
      waiting.delete(name)
      script.remove()
      resolve(null)
    }
    document.head.append(script)
  })
  chunks.set(name, promise)
  return promise
}

export const forget = name => chunks.delete(name)
