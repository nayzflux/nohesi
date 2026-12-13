import { axis, crossing, length, road, width, segmentAt, zone, wrap } from './road.js'
import { guide } from './gps.js'
import { surfaceY } from './surface.js'

// Road coordinates, rather than latitude/longitude: a start on a deck or
// inside a tunnel must stay on that level. The long lap follows axis 0
// explicitly; asking the route planner to go back to the start gives 0 m.
function track(id, label, description, s, via, {reverse=false, loop=false, ring=false}={}) {
  return {id,label,description,start:{s,reverse},via,loop,ring,type:loop?'Circuit':'Sprint'}
}

export const tracks = [
  track('deux-ponts','Les deux ponts',
    'Boucle sur les quais du Rhône par les ponts de l’Université et Lafayette.',
    501800230,[612400100,607400150,502700270,502900110],{loop:true}),
  track('fourviere','Montée de Fourvière',
    'Des Minimes à la basilique par la rue des Farges et l’Antiquaille.',
    625600140,[520800040],{reverse:true}),
  track('saone','Vieux Lyon',
    'Remonte la Saône du quai Fulchiron au quai Pierre Scize.',
    615800095,[525400095]),
  track('traversee','Sous la colline',
    'Traverse Perrache puis attaque la montée du tunnel de Fourvière.',
    300,[5040],{ring:true}),
  track('gerland','Gerland',
    'Quitte le périphérique et rejoins le pont Pasteur par l’avenue Tony Garnier.',
    27720,[32420],{ring:true}),
  track('grand-tour','Grand tour de Lyon',
    'Un tour complet par Fourvière, Caluire, Laurent Bonnevay et Gerland.',
    300,[],{ring:true,loop:true})
]

const angle = a => Math.atan2(Math.sin(a),Math.cos(a))

function ringLeg(start, distance) {
  const count = Math.ceil(distance/3)
  const points = []
  let duration=0
  for(let i=0;i<=count;i++) {
    const at=i*distance/count, s=wrap(start+at)
    const p=road(s), q=segmentAt(s)
    points.push({...p,s,at,y:surfaceY(q,p.x,p.z)})
    if(i)duration+=distance/count/(q.fast?27:q.major?13.5:9)
  }
  return {points,total:distance,duration}
}

function layout(track) {
  const {start,via,loop,ring,label}=track
  const to=loop ? start.s : via.at(-1)
  let legs
  if(ring) legs=[ringLeg(start.s,loop?length:to-start.s)]
  else {
    let from=start.s
    legs=(loop?[...via,start.s]:via).map((s,i)=>{
      const leg=guide(from,i===0 && start.reverse?-1:1,s,label)
      if(!leg)throw Error('Disconnected course '+track.id+' at '+s)
      from=s
      return leg
    })
  }
  const points=[]
  let total=0,duration=0
  for(const leg of legs){
    for(let i=points.length?1:0;i<leg.points.length;i++){
      const p=leg.points[i]
      points.push({...p,at:p.at+total})
    }
    total+=leg.total
    duration+=leg.duration
  }
  // The main ring is one continuous axis, including its sharpest bends.
  // Announce real heading changes even when the street name doesn't change.
  const turns=[]
  for(let i=4;i<points.length-4;i++){
    const p=points[i], ahead=points[i+4]
    const turn=angle(ahead.yaw-points[i-4].yaw)
    if(Math.abs(turn)<.58)continue
    const last=turns.at(-1)
    if(last && p.at-last.at<28 && last.turn*turn>0){
      if(Math.abs(last.turn)>=Math.abs(turn))continue
      turns.pop()
    }
    turns.push({at:p.at,turn,name:zone(ahead.s)})
  }
  const end=road(to)
  return {label,to,x:end.x,y:end.y,z:end.z,points,turns,total,duration,index:0,off:0}
}

// Prefer the first open stretch after each tight bend. Subdivide long
// straights evenly. Keep a little room either side of every junction so
// that drivers turn before crossing the next gate, not across its posts.
function checkpoints(route) {
  const {total,points,turns}=route
  const targets=[]
  function fill(end) {
    const start=targets.at(-1)??0
    const n=Math.max(Math.ceil((end-start)/136),Math.round((end-start)/110))
    for(let j=1;j<n;j++)targets.push(start+(end-start)*j/n)
    targets.push(end)
  }
  for(const {at,turn} of turns) {
    const target=at+23
    if(Math.abs(turn)>.85 && target-(targets.at(-1)??0)>80 && total-target>80)fill(target)
  }
  fill(total)
  let index=0
  return targets.map((target,k)=>{
    let chosen=points.at(-1)
    if(k<targets.length-1) {
      while(points[index].at<target-26)index++
      let best=Infinity
      for(let i=index;i<points.length && points[i].at<=target+26;i++){
        const p=points[i]
        let clear=12
        for(const node of axis(p.s).nodes)clear=Math.min(clear,Math.abs(node.s-p.s))
        const bend=Math.abs(angle(points[i+3].yaw-points[i-3].yaw))
        const score=Math.abs(target-p.at)+3*(12-clear)+30*bend
        if(score>=best)continue
        const {x,z}=road(p.s)
        const penalty=crossing(x,z,p.s,1) ? 70 : 0
        if(score+penalty<best){best=score+penalty;chosen=p}
      }
    }
    const {s,at}=chosen
    const {x,z,yaw}=road(s), q=segmentAt(s)
    const reverse=!q.one && Math.cos(chosen.yaw-yaw)<0
    return {x,z,y:surfaceY(q,x,z),s,width:width(s),distance:at,reverse,
      yaw:yaw+(reverse?Math.PI:0)}
  })
}

// The driver and the map preview only mutate the GPS cursor. Reusing the
// surveyed points avoids recalculating the entire ring on every menu visit.
const cache=new WeakMap()
export function course(track) {
  if(!cache.has(track)){
    const route=layout(track)
    cache.set(track,{route,gates:checkpoints(route)})
  }
  const {route,gates}=cache.get(track)
  return {route:{...route},gates}
}
