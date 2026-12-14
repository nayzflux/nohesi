import { nearest, road } from './road.js'

// Street View only has pictures where a camera car has driven, and shows a
// black screen anywhere else. Move the viewpoint onto the middle of the
// nearest public street: the one the car is on when there is one within reach
// at its level, otherwise the closest street around.
export function onStreet(pose, level) {
  const open = q => !q.private
  const spot = (level !== undefined && nearest(pose.x, pose.z, -1, 30, -1, level, open)) ||
    nearest(pose.x, pose.z, -1, 400, -1, undefined, open)
  if (!spot) return pose
  const { x, z } = road(spot.s)
  return { ...pose, x, z }
}

// The map is laid out in metres around Bellecour: x grows east, z grows south.
// Angles are in radians: heading clockwise from north, pitch above the horizon,
// fov across the width of the screen.
// This is the address Google Maps itself shows for a street-level view, minus
// the name of the picture: it opens at once on the nearest one. The documented
// link (?api=1&map_action=pano) goes through a redirection that leaves some
// browsers on a black page.
export function streetViewUrl({ x, z, heading, pitch, fov }) {
  const degrees = (value, low, high) => Math.min(high, Math.max(low, value * 180 / Math.PI))
  const turn = heading * 180 / Math.PI
  const place = (45.7578 - z / 111140).toFixed(6) + ',' + (4.83365 + x / 77800).toFixed(6)
  const view = degrees(fov, 15, 100).toFixed(0) + 'y,' + ((turn % 360 + 360) % 360).toFixed(1) + 'h,' + (90 + degrees(pitch, -80, 80)).toFixed(1) + 't'
  return 'https://www.google.com/maps/@' + place + ',3a,' + view + '/data=!3m1!1e1'
}
