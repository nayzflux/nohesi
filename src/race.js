// Intersect the actual path between two frames with the gate plane.
// Reject reverse crossings, parallel streets, other decks and respawns.
export function crosses(g, a, b) {
  const dx = Math.sin(g.yaw), dz = -Math.cos(g.yaw)
  const before = (a.x-g.x)*dx + (a.z-g.z)*dz
  const after = (b.x-g.x)*dx + (b.z-g.z)*dz
  if (before >= 0 || after < 0 || Math.hypot(b.x-a.x,b.z-a.z)>15) return false
  const t = -before / (after - before)
  const x = a.x + t*(b.x-a.x), z = a.z + t*(b.z-a.z)
  return Math.abs(a.y+t*(b.y-a.y)-g.y)<2.25 &&
    Math.abs((x-g.x)*dz-(z-g.z)*dx) <= g.width+.45
}

export function raceTime(ms) {
  const n = Math.floor(Math.max(0,ms)/10)
  const two = v => String(v).padStart(2,'0')
  return two(Math.floor(n/6000))+':'+two(Math.floor(n/100)%60)+','+two(n%100)
}

export function standings(room) {
  return room.players.map((p,i) => {
    const prev = room.players[i-1]
    const tied = prev && prev.finishMs===p.finishMs && prev.pose?.gate===p.pose?.gate
    return {...p, rank:tied ? 0 : i+1}
  }).reduce((rows,p)=>{
    if (!p.rank) p.rank = rows.at(-1).rank
    rows.push(p)
    return rows
  },[])
}
