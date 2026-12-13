import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'

// Cache only the geometry-producing inputs. Changes to cars, weather, the
// HUD or the facade survey don't require rebuilding Lyon.
export function streetVersion() {
  const hash = createHash('sha256')
  for (const name of ['map/tiles','map/relief','map/decks','map/streets','map/clearances','map/kerbs','map/margins','lyon','road','alignment',
    'terrain','surface','structures','pavement','polygons','clearance','verge','street-pack','markings']) {
    hash.update(readFileSync(new URL('../src/' + name + '.js', import.meta.url)))
  }
  // road.js imports only clamp from the handling model.
  hash.update(readFileSync(new URL('../src/physics.js',import.meta.url),'utf8').match(/^export const clamp = .+$/m)[0])
  return hash.digest('hex').slice(0,16)
}
