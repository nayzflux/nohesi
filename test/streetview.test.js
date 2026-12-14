import assert from 'node:assert/strict'
import test from 'node:test'
import { streetViewUrl, onStreet } from '../src/streetview.js'
import { nearest, road } from '../src/road.js'

// Place, field of view, heading and tilt, as they stand in the address.
function read(pose) {
  const [, place, view] = streetViewUrl(pose).match(/^https:\/\/www\.google\.com\/maps\/@([-\d.]+,[-\d.]+),3a,(.+)\/data=!3m1!1e1$/)
  const [fov, heading, tilt] = view.split(',')
  return { place, fov, heading, tilt }
}

test('Street View opens on the same spot as the map', () => {
  assert.equal(read({ x: 0, z: 0, heading: 0, pitch: 0, fov: 1.5 }).place, '45.757800,4.833650')
  // 1 km east and 1 km north of Bellecour.
  const [lat, lon] = read({ x: 1000, z: -1000, heading: 0, pitch: 0, fov: 1.5 }).place.split(',').map(Number)
  assert.ok(Math.abs(lat - 45.7668) < 1e-4)
  assert.ok(Math.abs(lon - 4.8465) < 1e-4)
})

test('Street View looks the same way as the camera', () => {
  // The tilt counts from straight down: 90 is the horizon.
  assert.deepEqual(read({ x: 0, z: 0, heading: Math.PI / 2, pitch: -0.158, fov: 1.5 }), { place: '45.757800,4.833650', fov: '86y', heading: '90.0h', tilt: '80.9t' })
  // A heading west of north comes out as a compass bearing; the view angle stays within what Street View accepts.
  const west = read({ x: 0, z: 0, heading: -Math.PI / 2, pitch: 1.5, fov: 2.4 })
  assert.equal(west.heading, '270.0h')
  assert.equal(west.tilt, '170.0t')
  assert.equal(west.fov, '100y')
})

test('Street View opens on a street, where a camera car has been', () => {
  // The chase camera sits behind the car, off to one side of a motorway lane.
  const lane = road(5200, 3)
  const seen = onStreet({ x: lane.x, z: lane.z, heading: 1, pitch: 0, fov: 1.5 }, lane.y)
  const centre = road(5200)
  assert.ok(Math.hypot(seen.x - centre.x, seen.z - centre.z) < 0.5)
  assert.equal(seen.heading, 1)
  // The middle of place Bellecour is 60 m from any carriageway: the view moves to the nearest one.
  const square = onStreet({ x: 20, z: 15, heading: 0, pitch: 0, fov: 1.5 })
  const street = nearest(square.x, square.z, -1, 5)
  assert.ok(street.distance < 0.01 && !street.segment.private)
  assert.ok(Math.hypot(square.x - 20, square.z - 15) < 200)
})
