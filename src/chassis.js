// The city's ground queries supply the contact patches. Integrate the three
// remaining chassis degrees of freedom here, in the same step as the tyres.
export const mass = 1450
export const gravity = 9.81
export const wheelbase = 2.46
export const frontArm = 1.49
export const rearArm = frontArm - wheelbase
export const track = 1.64
export const radius = 0.34
const centreHeight = 0.43
const pitchInertia = 1900
const rollInertia = 520
const middle = (frontArm + rearArm) / 2
const extension = 0.11
const stop = 0.12

// groundY is a 120 Hz sample in world metres. Spread each change across
// both 240 Hz solves so a steady grade produces a steady damper velocity.
function roadHeight(car, wheel, sampled, dt) {
  let ground = sampled ? wheel.groundY : 0
  // A probe that misses the lip of an underpass can pick up the terrain
  // above the tunnel. A surface higher than the body cannot support its
  // tyres. Keep the last reachable height while the wall solver runs.
  if (ground > car.y + 0.8) ground = wheel.surfaceY ?? car.y
  const previous = wheel.surfaceY ?? ground
  const y = car.midSample ? (ground + previous) * 0.5 : ground
  wheel.surfaceY = y
  wheel.surfaceRate = (y - previous) / dt
  if (!car.rumble) return y
  const phase = car.x * 0.83 + car.z * 1.21 + wheel.x * 2.3 + wheel.z * 1.7
  const texture = Math.sin(phase * 1.9) + Math.sin(phase * 0.67 + 1.3)
  return y + texture * 0.008 * car.rumble * Math.min(1, Math.abs(car.speed) / 18)
}

function suspension(wheel, travel, compression) {
  if (travel < -extension) {
    wheel.travel = -extension
    wheel.verticalSpeed = 0
    return 0
  }
  wheel.travel = Math.min(stop, travel)
  wheel.verticalSpeed = compression
  const rate = wheel.front ? 78000 : 94000
  const bump = Math.max(0, wheel.travel - 0.085)
  const spring = wheel.preload + rate * wheel.travel + 450000 * bump
  // Digressive damping limits the impulse at sharp kerbs. Springs and
  // dampers can unload a tyre completely, but never pull on the ground.
  const damper = 8200 * 2.5 * Math.tanh(compression / 2.5)
  return Math.max(0, spring + damper)
}

export function beginSuspension(car, dt, scale) {
  const [fl, fr, rl, rr] = car.wheels
  const sampled = fl.groundY !== undefined
  const detached = !sampled && car.contact === 0
  car.midSample = !car.midSample
  for (const w of car.wheels) w.patchY = roadHeight(car, w, sampled, dt)
  car.groundY = (fl.patchY + fr.patchY + rl.patchY + rr.patchY) / 4
  car.y ??= car.groundY
  // Recoveries and spawns inherit the plane through the four patches,
  // without moving a car which is actually above the road.
  if (car.pitch === undefined || car.roll === undefined) {
    const slope = (fl.patchY + fr.patchY - rl.patchY - rr.patchY) / (2 * wheelbase * scale)
    const bank = (fr.patchY + rr.patchY - fl.patchY - rl.patchY) / (2 * track * scale)
    car.pitch ??= Math.atan(Math.abs(slope) < 0.5 ? slope : 0)
    car.roll ??= Math.atan(Math.abs(bank) < 0.5 ? bank : 0)
  }
  // A flip end over end followed by half a roll leaves the car on its wheels
  // facing the other way. The handling model steers by the heading alone, so
  // the heading is turned round and both half turns are taken out; the car
  // keeps moving the way it was, which is now backwards for it.
  if (Math.cos(car.pitch) < -0.5 && Math.cos(car.roll) < -0.5) {
    const rest = angle => Math.atan2(Math.sin(angle - Math.PI), Math.cos(angle - Math.PI))
    car.pitch = -rest(car.pitch)
    car.roll = rest(car.roll)
    car.pitchRate = -car.pitchRate
    car.yaw += Math.PI
    car.speed = -car.speed
    car.lateral = -car.lateral
  }
  // Keep the familiar small-angle struts near level. Once a wheel's
  // suspension axis points across the road, the hull carries the loads.
  const upright = Math.cos(car.pitch)*Math.cos(car.roll)
  car.tumbled = upright < (car.tumbled ? .95 : .85) ||
    Math.abs(car.rollRate)>4 || Math.abs(car.pitchRate)>3
  // Keep the splitter and sill stops active while a landing settles back
  // onto the normal struts. One axle can still be in the air at this point.
  car.hullTime = car.tumbled ? .55 : Math.max(0,(car.hullTime??0)-dt)
  const pitch = car.tumbled ? 0 : Math.tan(car.pitch)
  const roll = car.tumbled ? 0 : Math.tan(car.roll)
  const downforce = 1.32 * car.speed ** 2
  // The headless handling track can supply an imposed vertical acceleration.
  // In the city the measured wheel heights already contain crests and dips.
  const weight = mass * (gravity + (sampled ? 0 : car.heave || 0))
  const frame = { lift:-weight - downforce, pitch:-0.295 * downforce, roll:0,
    cg:scale*(centreHeight*upright - middle*Math.sin(car.pitch)) }
  car.grounded = 0
  let total = 0
  for (const w of car.wheels) {
    // The map and body mesh are scaled, the lever arms and forces are in
    // vehicle units. The mass centre sits aft of the visual midpoint.
    const mount = car.y + scale * ((w.z - middle) * pitch + w.x * roll)
    const rate = car.vy + scale * (w.z * car.pitchRate * (1 + pitch*pitch) +
      w.x * car.rollRate * (1 + roll*roll))
    w.load = suspension(w, detached || car.tumbled ? -1 : w.patchY - mount, w.surfaceRate - rate)
    if (!w.load) continue
    car.grounded++
    total += w.load
    frame.pitch += w.z * w.load
    frame.roll += w.x * w.load
  }
  frame.lift += total
  if (!car.grounded) {
    frame.pitch = 0
    frame.lift = -mass*gravity
  }
  car.roof = false
  car.hullLow = car.y
  car.air = car.grounded === 0
  if (sampled) car.contact = Math.min(1.4, total / (mass * gravity))
  return frame
}

export function finishSuspension(car, frame, traction, lateral, dt, scale) {
  // The contact patches are below the centre of mass. Acceleration lifts
  // the nose, and a right turn loads the left suspension.
  car.pitchRate += (frame.pitch + centreHeight * traction) * dt / pitchInertia
  car.rollRate += (frame.roll + centreHeight * lateral) * dt / rollInertia
  car.vy += frame.lift * dt / mass
  car.pitch += car.pitchRate * dt
  car.roll += car.rollRate * dt
  // The render pivot is at wheel level. The mass centre, not this pivot,
  // follows a ballistic arc even through a full revolution.
  const cg=scale*(centreHeight*Math.cos(car.pitch)*Math.cos(car.roll) - middle*Math.sin(car.pitch))
  car.y += car.vy * dt + frame.cg - cg
  if (car.tumbled) return
  // Last resort for an impact faster than the bump stops can absorb. A
  // single high sample (e.g. the upper road at a portal) cannot lift the car.
  const [fl, fr, rl, rr] = car.wheels
  const floor = Math.min(fl.patchY + rr.patchY, fr.patchY + rl.patchY) / 2 - 0.095
  if (car.y < floor) {
    car.y = floor
    car.vy = Math.max(0, car.vy)
  }
}

// Support points in the coupé model's local metres: half width, height,
// forward distance. Include the splitter, sills, shoulders, windscreen,
// roof and wing. Every point has a twin on the opposite flank.
const hull = [
  [.72,.08,2.4], [1,.08,2.1], [.94,.62,2.1], [.87,.86,1.43],
  [1,.1,1.34], [1.04,.69,1.4], [1.04,.1,-1.34], [1.05,.81,-1.54],
  [1,.08,-2.05], [.79,.13,-2.4], [.87,.87,-2.25],
  [.67,1.11,.57], [.62,1.31,.21], [.61,1.33,-.28], [.61,1.27,-.7],
  [1.03,1.53,-2.23], [1.03,1.51,-1.79]
]

// Rotation about pitch and roll has no vertical singularity. For a point
// r the two derivatives of its world height are its pitch arm and roll arm.
// Solve unilateral impulses at the active points, then apply Coulomb drag.
export function supportHull(car, dt, scale, ground) {
  const cp=Math.cos(car.pitch), sp=Math.sin(car.pitch)
  const cr=Math.cos(car.roll), sr=Math.sin(car.roll)
  const cy=Math.cos(car.yaw), sy=Math.sin(car.yaw)
  const cg=scale*(centreHeight*cp*cr - middle*sp)
  const contacts=[]
  let deepest=-Infinity
  const [fl,fr,rl,rr]=car.wheels
  const highest=Math.max(fl.patchY,fr.patchY,rl.patchY,rr.patchY)
  function point(x,height,forward,wheel) {
    const h=x*sr+height*cr
    const y=car.y+scale*(forward*sp+h*cp)
    car.hullLow=Math.min(car.hullLow,y)
    if (y>highest+1.4) return
    const right=scale*(x*cr-height*sr)
    const along=scale*(forward*cp-h*sp)
    const surface=ground ? ground(car.x+cy*right+sy*along,car.z+sy*right-cy*along,car.y) : car.groundY
    if (surface>car.y+1) return
    let depth=surface-y
    if (wheel && cp*cr>.01) {
      // The tyre can still retract into the arch before hitting its stop.
      wheel.travel=Math.max(wheel.travel,Math.min(stop,depth/(cp*cr)))
      depth-=stop*cp*cr
    }
    if (depth < -.004) return
    deepest=Math.max(deepest,depth)
    const pitch=along+scale*(middle*cp+centreHeight*cr*sp)
    const roll=(right+scale*centreHeight*sr)*cp
    const inverse=1/mass + pitch*pitch/pitchInertia + roll*roll/rollInertia
    contacts.push({pitch,roll,inverse,depth})
  }
  for (const [width, height, forward] of hull) {
    point(width,height,forward)
    point(-width,height,forward)
  }
  // Lowest point of each tyre cylinder including the outer shoulder.
  const radial=.35/Math.max(.0001,Math.hypot(sp,cp*cr))
  for (const w of car.wheels) {
    const x=(w.front ? .831 : .878)*Math.sign(w.x)-.15*Math.sign(cp*sr)
    point(x,.35-radial*cp*cr,(w.front ? 1.39 : -1.34)-radial*sp,w)
  }
  if (!contacts.length) {
    car.restTime=0
    return
  }
  car.air=false
  car.roof=car.tumbled
  car.y+=Math.max(0,deepest)
  car.hullLow+=Math.max(0,deepest)
  let reaction=0
  for (let pass=0;pass<6;pass++) {
    for (const {pitch,roll,inverse,depth} of contacts) {
      if (depth<deepest-.03) continue
      const speed=car.vy + pitch*car.pitchRate + roll*car.rollRate
      if (speed>=0) continue
      const impulse=-(speed < -2 && !pass ? 1.14 : 1)*speed/inverse
      car.vy+=impulse/mass
      car.pitchRate+=pitch*impulse/pitchInertia
      car.rollRate+=roll*impulse/rollInertia
      reaction+=impulse
    }
  }
  // The scrub impulse acts below the mass centre and can send a sliding
  // car over the next corner. Include rotational velocity at that depth.
  const lever=Math.max(0,car.y+cg-car.groundY)
  car.hullImpact=Math.max(car.hullImpact??0,reaction/mass)
  const forward=car.speed+lever*car.pitchRate
  const across=car.lateral+lever*car.rollRate
  const effective=1/mass + lever*lever/rollInertia
  const friction=Math.min(.48*reaction/Math.max(.001,Math.hypot(forward,across)),1/effective)
  car.speed-=friction*forward/mass
  car.lateral-=friction*across/mass
  car.pitchRate-=friction*forward*lever/pitchInertia
  car.rollRate-=friction*across*lever/rollInertia
  car.yawRate*=Math.exp(-reaction*.45/mass)
  // Only an actual support polygon can come to rest. A single wing tip
  // slows through its apex too, but must continue falling afterwards.
  if (Math.hypot(car.speed,car.lateral,car.vy,car.rollRate,car.pitchRate,car.yawRate)<.12 &&
      contacts.some(p=>p.pitch<=0) && contacts.some(p=>p.pitch>=0) &&
      contacts.some(p=>p.roll<=0) && contacts.some(p=>p.roll>=0)) {
    car.restTime=(car.restTime??0)+dt
    if (car.restTime>.18) car.vy=car.pitchRate=car.rollRate=car.speed=car.lateral=car.yawRate=0
  } else car.restTime=0
}

// A sliding tyre arrested by a low obstacle has a lever arm below the
// mass centre. Transfer only the part of the closing impulse that the
// horizontal solver actually removed. A grazing hit cannot launch a car.
export function tripChassis(car, speed, lateral, impact) {
  if (!impact || car.tumbled || car.air || impact.severity<8) return
  const lost=speed*speed+lateral*lateral-car.speed*car.speed-car.lateral*car.lateral
  if (lost<=0) return
  const stop=(before,after,threshold)=>Math.sign(before)*
    Math.max(0,Math.abs(before)-Math.max(0,Math.sign(before)*after)-threshold)
  const offset=(impact.x-car.x)*Math.cos(car.yaw)+(impact.z-car.z)*Math.sin(car.yaw)
  const armFraction=Number.isFinite(offset) ? Math.min(1,Math.abs(offset)/.87) : 0
  // An oblique corner strike can tip a car that was not sliding before
  // impact. Use the actual transverse impulse and its offset from centre.
  const kick=lateral-car.lateral
  const corner=Math.sign(kick)*Math.max(0,Math.abs(kick)-8)*armFraction
  const slide=stop(lateral,car.lateral,6)
  const across=Math.abs(slide)>Math.abs(corner) ? slide : corner
  const forward=stop(speed,car.speed,impact.wall ? 23 : 32)
  const arm=impact.wall ? .29 : .18
  const roll=-mass*arm*across/rollInertia
  const pitch=-mass*arm*forward/pitchInertia
  const lift=.36*Math.hypot(across,forward)
  const energy=rollInertia*roll*roll+pitchInertia*pitch*pitch+mass*lift*lift
  if (!energy) return
  const share=Math.min(1,Math.sqrt(.35*mass*lost/energy),14/Math.max(.01,Math.abs(roll)),
    8/Math.max(.01,Math.abs(pitch)),7/lift)
  car.rollRate+=roll*share
  car.pitchRate+=pitch*share
  car.vy+=lift*share
}
