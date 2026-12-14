// Public street entrances only. The compressed index is decoded on the first
// numbered search. No address or lookup leaves the game.
import { unpack } from './lyon.js'
import source from './map/commerce-addresses.js'

const words = text => text.toLowerCase().normalize('NFD')
  .replace(/[\u0300-\u036f]/g,'').replace(/œ/g,'oe').replace(/[^a-z0-9]+/g,' ').trim()
const aliases = new Map(Object.entries({
  av:'avenue', ave:'avenue', bd:'boulevard', bvd:'boulevard', blvd:'boulevard',
  pl:'place', r:'rue', rte:'route', crs:'cours', imp:'impasse',
  all:'allee', mte:'montee', ch:'chemin', chem:'chemin', st:'saint', ste:'sainte',
  dr:'docteur', gal:'general', gen:'general', pr:'professeur'
}))
function expand(text) {
  return words(text).split(' ').map(w => aliases.get(w) ?? w).join(' ')
}
let index
function streets() {
  const [cities, rows] = unpack(source)
  return rows.map(row => {
    const [city,postcode] = cities[row[1]]
    const street = row[0], key = expand(street)
    return {row,city,postcode,street,key,full:key+' '+expand(city)}
  })
}

// Keep the numeric fields of street names ("rue du 8 Mai 1945") intact.
export async function searchAddresses(query, limit=8) {
  let text = words(query)
  const postcode = text.match(/\b69\d{3}\b/)?.[0]
  if (postcode) text = text.replace(postcode,'').trim()
  text = text.replace(/^(\d+) r /,'$1 rue ')
  const match = text.match(/^(\d{1,4})\s*(bis|ter|qua|[a-z])?\b\s*/i)
    ?? text.match(/\s+(\d{1,4})\s*(bis|ter|qua|[a-z])?$/i)
  if (!match || limit<=0) return []
  const numberKey = String(+match[1])
  const suffix = match[2] ?? ''
  const search = expand(text.replace(match[0],''))
  if (search.length < 2 || !/[a-z]/.test(search)) return []
  const tokens = search.split(' ')
  const hits = []
  index ??= streets()
  for (const {row,city,postcode:zip,street,key,full} of index) {
    if (postcode && postcode !== zip) continue
    const exact = key === search || full === search
    if (!exact && !tokens.every(t => full.startsWith(t) || full.includes(' '+t))) continue
    const rank = exact ? 0 : full.startsWith(search) ? 1 : full.includes(' '+search) ? 2 : 3
    let x = 0, z = 0
    for (let i=2;i<row.length;i+=3) {
      const number = String(row[i])
      x += row[i+1]
      z += row[i+2]
      if (number !== numberKey && !number.startsWith(numberKey+' ')) continue
      if (suffix && number.slice(numberKey.length+1).toLowerCase() !== suffix) continue
      const label = number+' '+street+' · '+city
      hits.push({rank:rank+(!suffix && number !== numberKey ? 4 : 0),
        result:{x:x/10,z:z/10,label,street,number,city,postcode:zip}})
    }
  }
  hits.sort((a,b) => a.rank-b.rank || a.result.label.length-b.result.label.length
    || a.result.label.localeCompare(b.result.label,'fr'))
  return hits.slice(0,limit).map(hit=>hit.result)
}
