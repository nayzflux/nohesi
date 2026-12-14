import test from 'node:test'
import assert from 'node:assert/strict'
import { timetable, journeys, routePaths, source, lineSource, serves, departures,
  findStops, localTime, parisInstant, serviceStart } from '../src/timetable.js'

const {routes,stations,platforms}=timetable()
const line=id=>routes.find(r=>r.id===id)
const station=id=>stations.find(s=>s.id===id)
const day=iso=>(Date.parse(iso)-Date.parse(source.from))/86400000
const snapshot=source.sha256==='784e1ad330485b102aec700e7a77fe0347b7123b917b62102f9915d65f60e80d'

test('TCL directories have separate platforms, rail modes and ferry stops in the playable bounds',()=>{
  const counts=source.coverage
  assert.deepEqual([stations.length,platforms.length,routes.length],
    [counts.stations,counts.platforms,counts.routes])
  for(const items of [stations,platforms,routes])assert.equal(new Set(items.map(v=>v.id)).size,items.length)
  for(const p of platforms){
    assert.ok(p.x>=-5760&&p.x<=7200&&p.z>=-5760&&p.z<=7680)
    assert.ok(stations[p.station].platforms.includes(p))
  }
  for(const id of ['A','B','C','D'])assert.equal(line(id).type,1)
  for(const id of ['F1','F2'])assert.equal(line(id).type,7)
  assert.equal(line('7601').type,4)
  assert.equal(line('T1').type,0)
  assert.ok(findStops('fourviere',{x:0,z:0})[0].station.routes.includes(line('F2')))
  assert.ok(findStops('F1',{x:0,z:0}).some(s=>s.station.name==='Saint-Just'))
  const metroA=findStops('a',{x:0,z:0})
  assert.ok(metroA.length>5 && metroA.every(s=>s.station.routes.includes(line('A'))))
})

test('All compiled service calendars and exact running times survive decoding',()=>{
  const days=day(source.to)
  const weights=timetable().calendars.map((_,id)=>{
    let n=0
    for(let d=0;d<=days;d++)if(serves(id,d))n++
    return n
  })
  let tripDays=0,callDays=0,entries=0,patterns=0
  for(const line of routes)for(const {stops,times} of journeys(line)){
    patterns++
    for(const {platform} of stops)assert.ok(platform.lines.includes(line.n))
    for(const {starts,arrivals,departures} of times){
      assert.equal(stops.length,arrivals.length)
      assert.equal(stops.length,departures.length)
      for(let i=0;i<stops.length;i++){
        assert.ok(arrivals[i]<=departures[i])
        if(i>0)assert.ok(departures[i-1]<=arrivals[i])
      }
      for(let k=0;k<starts.length;k+=2){
        if(k>0)assert.ok(starts[k-2]<starts[k])
        const n=weights[starts[k+1]]
        assert.ok(n>0)
        tripDays+=n
        callDays+=n*stops.length
        entries++
      }
    }
  }
  assert.equal(entries,source.coverage.departureRows)
  assert.equal(patterns,source.coverage.patterns)
  assert.equal(tripDays,source.coverage.tripDays)
  assert.equal(callDays,source.coverage.callDays)
  assert.equal(tripDays+source.coverage.duplicateTripDays,source.coverage.activeTripDays)
  assert.equal(serves(0,-1),false)
  assert.equal(serves(0,days+1),false)
  assert.deepEqual(departures(stations[0],Date.parse(source.to)+4*86400000),[])
})

test('Vieux Lyon and Fourvière offer opposite funicular departures without the arrival at the terminus',{skip:!snapshot},()=>{
  const at=parisInstant('2026-12-14','08:00')
  const board=id=>departures(station(id),at,{route:line('F2'),limit:4})
  assert.deepEqual(board('S5095').map(t=>localTime(t.time).time),['08:00','08:05','08:10','08:15'])
  assert.ok(board('S5095').every(d=>d.headsign==='Fourvière'&&d.direction===0))
  assert.ok(board('S5224').every(d=>d.headsign.startsWith('Vieux Lyon')&&d.direction===1))
  const christmas=departures(station('S5095'),parisInstant('2026-12-25','07:59'),{route:line('F1'),limit:3})
  assert.deepEqual(christmas.map(t=>localTime(t.time).time),['08:00','08:12','08:24'])
})

test('After midnight the plan also finds services with a GTFS hour beyond 24',{skip:!snapshot},()=>{
  const at=parisInstant('2026-12-14','00:01')
  const board=departures(station('S5002'),at,{route:line('A'),limit:4})
  assert.deepEqual(board.map(d=>d.day),[0,0,0,1])
  assert.deepEqual(board.map(d=>localTime(d.time).time),['00:01','00:02','00:09','00:10'])
  assert.equal(new Set(board.map(d=>d.platform.id+' '+d.time)).size,4)
})

test('Paris spring clock change uses local noon minus 12 hours as the GTFS epoch',()=>{
  assert.equal(parisInstant('2027-03-28','02:15'),undefined)
  const epoch=serviceStart(day('2027-03-28'))
  assert.equal(epoch+8*3600000,parisInstant('2027-03-28','08:00'))
  assert.equal(localTime(epoch+8*3600000).time,'08:00')
})

test('Published traces never bridge separate runs and have no coordinates outside the map',()=>{
  let fitted=0
  for(const r of routes){
    const traces=routePaths(r)
    if(traces.length)fitted++
    for(const {paths} of traces)for(const points of paths){
      assert.ok(points.length>=4&&points.length%2===0)
      for(let i=0;i<points.length;i+=2){
        assert.ok(points[i]>=-5760&&points[i]<=7200)
        assert.ok(points[i+1]>=-5760&&points[i+1]<=7680)
      }
    }
  }
  assert.ok(fitted>routes.length*.9)
  if(snapshot)assert.equal(fitted,routes.length)
  for(const id of ['A','B','C','D','F1','F2'])assert.ok(routePaths(line(id)).length>0)
  assert.deepEqual(routePaths({id:'missing'}),[])
})

test('GTFS-validated OSM alternatives retain both senses, source IDs and station access',()=>{
  const fallback=lineSource.fallback
  assert.equal(fallback.gtfs,source.sha256)
  assert.equal(lineSource.official+Object.keys(fallback.relations).length,lineSource.lines)
  if(snapshot)assert.deepEqual(Object.keys(fallback.relations).sort(),['66','RX','T7','TS'])
  for(const [id,refs] of Object.entries(fallback.relations)){
    const r=line(id), parts=routePaths(r)
    assert.deepEqual(parts.map(p=>p.id),refs)
    assert.ok(parts.every(p=>p.kind==='OSM'&&p.paths.length&&/^osm:\d+$/.test(p.id)))
    assert.deepEqual(new Set(parts.map(p=>p.direction)),new Set([0,1]))
    for(const pattern of journeys(r)){
      const paths=parts.filter(p=>p.direction===pattern.direction).flatMap(p=>p.paths)
      for(const {platform:{x,z,name}} of pattern.stops){
        let distance=Infinity
        for(const a of paths)for(let i=2;i<a.length;i+=2){
          const u=a[i-2],v=a[i-1],dx=a[i]-u,dz=a[i+1]-v
          const t=Math.max(0,Math.min(1,((x-u)*dx+(z-v)*dz)/(dx*dx+dz*dz)))
          distance=Math.min(distance,Math.hypot(x-u-t*dx,z-v-t*dz))
        }
        assert.ok(distance<81,id+' · '+name+' · '+distance+' m')
      }
    }
  }
})
