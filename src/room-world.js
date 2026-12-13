import { receiveTraffic, sendHits } from './synced-traffic.js'
import { applyContact } from './duel.js'

// Keep the journal independent of the current car. Checkpoint recovery,
// teleporting or starting a new drive must not repair the rest of the city.
export function roomWorld(){
  let round, cursor=0, ack=0, currentCar, previous, clock=0
  let broken=new Map()
  const pending=new Map()

  let activeGame
  function attach(game) {
    if(activeGame && activeGame!==game)collect(activeGame)
    activeGame=game
    game.sharedTraffic=true
    game.traffic=[]
    game.elapsed=clock
    game.broken=previous=broken
  }

  function collect(game){
    if(previous!==game.broken){
      for(const [id,e] of game.broken)if(!broken.has(id)){
        pending.set(id,[id,e.key,e.vx,e.vz])
      }
      broken=previous=game.broken
    }
  }

  function report(game,room,paused){
    if(!game.sharedTraffic)attach(game)
    const {x,y,z,yaw,speed,lateral,pitch,roll,pitchRate,rollRate,vy,steer,braking}=game.car
    collect(game)
    return {
      round:room.round,cursor,ack,respawn:currentCar!==game.car,
      pose:{x,y,z,yaw,pitch,roll,pitchRate:paused?0:pitchRate,rollRate:paused?0:rollRate,steer,brake:!!braking,vy:paused?0:vy,speed:paused?0:speed,lateral:paused?0:lateral},
      damage:Array.from(pending.values()).slice(0,16),hits:sendHits(game)
    }
  }

  function receive(game,state,body,latencyMs,car){
    const changed=round!==state.round
    if(changed){
      activeGame=null
      cursor=0
      pending.clear()
      broken=new Map()
      round=state.round
      currentCar=null
    }
    // A reply from the previous car still contains valid world changes,
    // but its pending contact impulses do not apply after recovery.
    latencyMs=Math.min(200,latencyMs)
    clock=(state.now-state.createdAt+latencyMs)/1000
    if(changed||!game.sharedTraffic)attach(game)
    else if(Math.abs(clock-game.elapsed)>.16)game.elapsed=clock
    if(body.round===round)for(const [id] of body.damage??[])pending.delete(id)
    if(state.damage.length) {
      collect(game)
      broken=new Map(game.broken)
      for(const e of state.damage){
        broken.set(e.id,e)
        pending.delete(e.id)
      }
      previous=game.broken=broken
    }
    cursor=state.cursor
    for(const impact of state.impacts){
      if(impact.seq<=ack)continue
      ack=impact.seq
      if(car===game.car && !game.splash && currentCar===car)applyContact(game,impact)
    }
    if(body.pose && car===game.car)currentCar=car
    receiveTraffic(game,state.traffic,latencyMs)
    for(const p of state.players)if(p.pose)p.pose.age+=latencyMs
  }
  return {report,receive,attach}
}
