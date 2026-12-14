import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'

// Cache only the geometry-producing inputs. Changes to cars, weather, the
// HUD or the facade survey don't require rebuilding Lyon.
export function streetVersion() {
  const hash = createHash('sha256')
  for (const name of ['map/tiles','map/relief','map/decks','map/streets','map/clearances','map/kerbs','map/margins','lyon','road','alignment',
    'roadpaint-core','roadpaint','map/roadpaint','signposts','map/signposts','fittings','map/fittings','cycle-markings','cycle-survey','map/cycle-survey','map/cycle-paint',
    'equipment','map/equipment','inventory','map/inventory','ortho','map/ortho',
    'quays','map/quays','bridge-piers','map/piers','excavation','paths','path-profiles','map/step-survey','map/track-survey','map/path-decks','walk-openings','walk-survey','map/walk-survey','setts',
    'fourviere','map/fourviere','map/sports','sports-ground','gardens','map/gardens','lugdunum','map/lugdunum','rhone-pool-ground','map/rhone-pool-ground','tree-survey','map/tree-survey','breaklines','map/breaklines','terrain','surface','structures','pavement','polygons','clearance','verge','street-pack','markings']) {
    hash.update(readFileSync(new URL('../src/' + name + '.js', import.meta.url)))
  }
  // road.js imports only clamp from the handling model.
  hash.update(readFileSync(new URL('../src/physics.js',import.meta.url),'utf8').match(/^export const clamp = .+$/m)[0])
  return hash.digest('hex').slice(0,16)
}

// A full bake is large. Keep the optional local cache outside the checkout
// without changing distribution paths or cache keys.
export const streetCache = version => (process.env.LYON_STREET_CACHE || '.geo/streets')+'/'+version
