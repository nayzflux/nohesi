import { unzlibSync, strFromU8 } from 'fflate'

// The offline build embeds compressed strings. Decode scenery only near the car.
export function unpack(encoded) {
  const raw = atob(encoded)
  const bytes = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
  return JSON.parse(strFromU8(unzlibSync(bytes)))
}

export const size = 240
export const tileId = (x, z) => Math.floor(x / size) * 1000 + Math.floor(z / size)
