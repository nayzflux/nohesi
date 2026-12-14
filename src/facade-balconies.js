// Distances in the current wall frame, with y at the top of the slab.
// Use the elevation's own placement function so each part is subject to
// the same road, tunnel and lower-storey clearance checks as the joinery.
const none=()=>false

export function balconyRelief(balconies,bands,traditional,stone,iron,support,place) {
  if(!balconies?.length)return none
  const bays=bands.flat(),built=[]
  const maxBars=Math.max(4,Math.min(32,Math.floor(92/balconies.length)))
  for(const {x,y,w,d,k,compact,onPlaced} of balconies) {
    if(!(w>=(compact?1.4:3.3) && w<=42 && d>=.33 && d<=1.4 && y>0 && y<=48))continue
    const awning=k===1,solid=k===2
    const slab=awning?.125:solid?.20:.165
    if(!support(x,y-slab*.5,w,slab))continue
    // A lower level can be re-fitted after survey quantisation. Reject
    // an entire shelf across an opening instead of drawing cut-off rails.
    if(bays.some(q=>Math.abs(q.x-x)<(q.w+w)*.5-.02 &&
      q.y+.04<y && q.y+q.h>y-slab))continue
    if(place(x,y-slab*.5,d*.5-.045,w,slab,d+.09,stone,false)===false)continue
    onPlaced?.()
    const edge=d-.065
    if(awning) {
      // Continuous metal drip edge with two small fascia returns.
      place(x,y-.125,d-.018,w,.105,.05,iron)
      for(const sign of [-1,1])place(x+sign*(w*.5-.042),y-.125,d*.48,.06,.105,d*.96,iron)
      continue
    }
    built.push({x,y,w})
    // Slabs and outlines are visible at medium distance. Keep all small
    // ironwork in the near batch and cap the number of bars per facade.
    const top=solid?.91:.94
    place(x,y+top,edge,w-.06,.063,.078,iron,false)
    if(solid) {
      // A repeated solid front on the scan suggests loggias. Evoke the
      // parapets, without making unsupported holes in the envelope.
      place(x,y+.365,edge,w-.04,.73,.11,stone,false)
      for(const sign of [-1,1])place(x+sign*(w*.5-.08),y+.365,d*.47,.11,.73,d*.94,stone)
    } else {
      place(x,y+.105,edge,w-.07,.047,.049,iron)
      if(!traditional)place(x,y+.55,edge,w-.07,.037,.046,iron)
    }
    const spacing=solid?1.6:traditional?.22:.39
    const count=Math.max(2,Math.min(maxBars,Math.round((w-.12)/spacing)))
    for(let j=0;j<=count;j++) {
      const post=j===0 || j===count || j%5===0
      const u=x+(w-.12)*(j/count-.5)
      const bottom=solid?.72:0
      place(u,y+(top+bottom)*.5,edge,post?.059:.032,top-bottom,.042,iron)
    }
    for(const sign of [-1,1]) {
      const u=x+sign*(w*.5-.06)
      place(u,y+top,edge*.5,.062,.063,edge+.04,iron)
      if(!solid)place(u,y+.105,edge*.5,.045,.047,edge,iron)
      if(traditional && !solid)
        place(u-sign*.27,y-slab-.124,d*.29,.16,.265,d*.62,stone)
    }
  }
  return built.length?q=>built.some(a=>q.y>=a.y-.08 && q.y<a.y+1.15 &&
    Math.abs(q.x-a.x)<(a.w+q.w)*.5):none
}
