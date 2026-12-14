import survey from './map/signposts.js'

// Keep decimetre identities stable for destruction, rewind and server rules.
// Overlay only a matching source; a new observation can never replace an
// existing control at the same coordinate, even with a stale survey.
export function signpostPoints(key, points, data=survey) {
  const rows=data[key]
  if(!rows?.length)return points
  const updated=points.slice()
  for(const [kind,x,z,extra,angle,dir] of rows){
    const index=updated.findIndex(p=>p[1]===x && p[2]===z &&
      (kind==='add'?['sign','stop','give_way','traffic_signals'].includes(p[0]):p[0]===kind))
    const detail={heading:angle/1000,dir}
    if(kind==='add'){
      if(index<0)updated.push(['sign',x,z,extra,null,null,null,null,{...detail,visual:true}])
      continue
    }
    if(index<0 || (updated[index][3]||'')!==extra)continue
    const copy=updated[index].slice()
    copy[8]=detail
    updated[index]=copy
  }
  return updated
}
