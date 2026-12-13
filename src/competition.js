import './competition.css'
import { departureFrom } from './road.js'
import { roomWorld } from './room-world.js'
import { roomTransit } from './transit.js'
import { course, tracks } from './tracks.js'
import { metres } from './gps.js'
import { drawStreets } from './atlas.js'
import { crosses, raceTime, standings } from './race.js'

const get = id => document.getElementById(id)
const show = (id, yes) => { get(id).hidden = !yes }
function label(id,text) {
  const node=get(id)
  if (node.textContent!==text) node.textContent=text
}

function drawCourse(canvas,route){
  const c=canvas.getContext('2d'), w=canvas.width, h=canvas.height
  const {points}=route
  let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity
  for(const p of points){
    left=Math.min(left,p.x);right=Math.max(right,p.x)
    top=Math.min(top,p.z);bottom=Math.max(bottom,p.z)
  }
  const scale=Math.min((w-170)/(right-left),(h-110)/(bottom-top))
  const x=(left+right-w/scale)/2,z=(top+bottom-h/scale)/2
  c.save()
  c.fillStyle='#111b2c'
  c.fillRect(0,0,w,h)
  c.scale(scale,scale)
  c.translate(-x,-z)
  c.globalAlpha=.6
  drawStreets(c,undefined,Math.max(1,scale*15),[x,z,x+w/scale,z+h/scale])
  c.globalAlpha=1
  c.lineJoin='round'
  c.beginPath()
  for (const p of points) c.lineTo(p.x,p.z)
  for(const [color,width] of [['#0c1120',18],['#d3ff39',9]]){
    c.strokeStyle=color
    c.lineWidth=width/scale
    c.stroke()
  }
  for(const [p,color] of [[points.at(-1),'#fff'],[points[0],'#d3ff39']]){
    c.fillStyle=color
    c.strokeStyle='#101729'
    c.lineWidth=7/scale
    c.beginPath()
    c.arc(p.x,p.z,15/scale,0,Math.PI*2)
    c.fill()
    c.stroke()
  }
  c.restore()
}

const layout=`
<div id="raceModes">
  <button id="soloMode">Contre-la-montre</button>
  <button id="multiMode">Multijoueur</button>
</div>
<div class="raceGrid">
  <div id="courseList" aria-label="Parcours"></div>
  <div class="raceDetail">
    <div id="roadPrint">
      <canvas id="courseMap" width="960" height="420" aria-label="Aperçu du tracé"></canvas>
      <span id="raceKind"></span>
    </div>
    <div id="raceHeadline"><h2 id="trackTitle"></h2><strong id="personal"></strong></div>
    <p id="trackDescription"></p>
    <button id="timeTrial" class="primary">Lancer le chrono</button>
    <div id="rules" hidden>
      <label><input id="contactMode" type="checkbox"> Collisions entre pilotes</label>
      <label>Trafic <select id="roomDensity" aria-label="Trafic du salon">
        <option value="0">Aucun</option><option value="0.5">Léger</option>
        <option value="1" selected>Normal</option><option value="1.5">Dense</option>
        <option value="2">Très dense</option>
      </select></label>
    </div>
    <div id="online" hidden>
      <p>Jusqu’à 6 pilotes. Crée un salon ou rejoins tes amis avec leur code.</p>
      <div class="racePair">
        <input id="pilot" aria-label="Pseudo" maxlength="20" placeholder="Ton pseudo" autocomplete="nickname">
        <button id="hostRoom" class="primary">Créer un salon</button>
      </div>
      <div class="racePair">
        <input id="roomKey" aria-label="Code du salon" placeholder="Code du salon" maxlength="10" autocomplete="off" spellcheck="false">
        <button id="joinRoom">Rejoindre</button>
      </div>
    </div>
    <div id="meeting" hidden>
      <div class="racePair">
        <button id="copyKey" title="Copier le code du salon"></button>
        <button id="startRace" class="primary">Donner le départ</button>
      </div>
      <button id="invite">Copier le lien d’invitation</button>
      <ol id="entrants"></ol>
      <button id="exitRoom">Quitter le salon</button>
    </div>
    <p id="raceIssue" role="status"></p>
  </div>
</div>`

export function competition({game, reset, open, toast, unguide}) {
  const root=get('competition')
  root.innerHTML=layout
  const panel=document.createElement('div')
  panel.id='racePanel'
  panel.innerHTML=`<div id="raceClock"><b id="stopwatch"></b><span id="gateCount"></span></div>
    <div id="raceMessage"></div><div id="positionBoard"></div>`
  get('hud').append(panel)
  panel.hidden=true
  let selected=tracks[0], multi=false, room=null, run=null, busy=false, awaiting=false
  let stamp=0, previousList='', failures=0, generation=0
  let shared=null, paused=false
  const localRecords={}
  const invite=new URLSearchParams(location.hash.slice(1)).get('salon')
  if(invite&&/^[a-z0-9]{10}$/i.test(invite))get('roomKey').value=invite.toUpperCase()
  try {
    Object.assign(localRecords,JSON.parse(localStorage.getItem('rhone-times-v1')))
    get('pilot').value=localStorage.getItem('rhone-pilot') || ''
  } catch { /* Optional storage */ }
  const mine=()=>room && room.host===room.id
  function select(track) {
    if(!room && !!selected!==!!track)get('roomDensity').value=track?'0':'1'
    selected=track
    for(const button of get('courseList').children) {
      button.setAttribute('aria-pressed',String((track?.id??'free')===button.dataset.course))
    }
    const itinerary=track && course(track)
    label('trackTitle',track?.label ?? 'Balade libre')
    label('personal',track && localRecords[track.id] ? 'Record · '+raceTime(localRecords[track.id]) : '')
    label('trackDescription',track?.description ?? 'Partez ensemble sur les quais. Le plan reste disponible pour vous retrouver en ville.')
    show('roadPrint',!!track)
    if(itinerary){
      label('raceKind',track.type+'  /  '+itinerary.gates.length+' portes')
      drawCourse(get('courseMap'),itinerary.route)
    }
  }
  let listed=false
  function refresh() {
    if(!listed) {
      listed=true
      for(const [i,t] of [...tracks,null].entries()){
        const button=document.createElement('button')
        button.dataset.course=t?.id??'free'
        button.innerHTML='<i></i><b></b><small></small>'
        button.children[0].textContent=t?'0'+(i+1):'∞'
        button.children[1].textContent=t?.label??'Balade libre'
        button.children[2].textContent=t?metres(course(t).route.total):'Lyon'
        button.onclick=()=>select(t)
        get('courseList').append(button)
      }
    }
    for(const button of get('courseList').children){
      button.hidden=!multi && button.dataset.course==='free'
      button.disabled=!!room || busy
    }
    show('raceModes',!room && !run)
    show('courseList',!room && !run)
    root.classList.toggle('joined',!!room||!!run)
    get('soloMode').setAttribute('aria-pressed',String(!multi))
    get('multiMode').setAttribute('aria-pressed',String(multi))
    show('timeTrial',!multi)
    label('timeTrial',run?'Relancer le chrono':'Lancer le chrono')
    show('online',multi&&!room)
    show('rules',multi)
    show('invite',!!room && (!room.track||room.startAt===null))
    const locked=busy||!!room&&(!mine()||room.startAt!==null)
    get('contactMode').disabled=get('roomDensity').disabled=locked
    if(room && !busy){
      get('contactMode').checked=room.collisions
      get('roomDensity').value=String(room.density)
    }
    show('meeting',!!room||!!run)
    show('copyKey',!!room)
    show('entrants',!!room)
    show('startRace',!!room)
    label('exitRoom',room?'Quitter le salon':'Retour en balade')
    if(room) {
      label('copyKey','Code · '+room.room)
      label('startRace',!room.track?'Prendre la route':!mine()?room.startAt?'Retour en piste':'En attente de l’hôte':room.startAt?'Retour au salon':'Donner le départ')
      get('startRace').disabled=busy || (!!room.track&&!mine()&&!room.startAt)
    }
    for(const id of ['timeTrial','soloMode','multiMode'])get(id).disabled=busy
    get('hostRoom').disabled=get('joinRoom').disabled=busy||location.protocol==='file:'
    select(selected)
  }
  function chooseMode(mode) {
    if(!room&&!run){
      multi=mode??multi
      if(!multi&&!selected)selected=tracks[0]
      label('raceIssue',multi&&location.protocol==='file:'?'Ouvre la version servie par npm run preview pour jouer à plusieurs.':'')
    }
    refresh()
  }
  get('roomDensity').value='0'
  get('contactMode').onchange=get('roomDensity').onchange=()=>{if(room&&mine())send('options')}
  get('soloMode').onclick=()=>chooseMode(false)
  get('multiMode').onclick=()=>chooseMode(true)
  for(const id of ['pilot','roomKey']) get(id).onkeydown=e=>{
    e.stopPropagation()
    if(e.key==='Enter') get(id==='pilot'?'hostRoom':'joinRoom').click()
  }

  function begin(at) {
    const {route,gates}=course(selected)
    run={route,gates,at,elapsed:0,gate:0,finish:null}
    reset(selected.start,route)
    shared?.attach(game())
    document.body.classList.add('racing')
    panel.hidden=false
    get('menu').close()
  }
  get('timeTrial').onclick=()=>begin(null)
  function leave() {
    const last=room
    room=run=shared=null
    roomTransit(false)
    if(invite && location.hash.includes('salon='))history.replaceState(null,'',location.pathname+location.search)
    generation++
    busy=awaiting=false
    previousList=''
    document.body.classList.remove('racing')
    panel.hidden=true
    if(last) sendLeave(last)
    unguide()
    label('raceIssue','')
  }
  get('exitRoom').onclick=()=>{
    leave()
    reset(null)
    refresh()
  }
  function sendLeave({room,token}){
    fetch('/api/race',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action:'leave',room,token})}).catch(()=>{})
  }
  window.addEventListener('pagehide',()=>{if(room)sendLeave(room)})
  function names() {
    const rows=standings(room)
    const list=rows.map(p=>[p.id,p.rank,p.pose?.gate,p.finishMs]).join('|')+room.host+room.startAt
    if(list===previousList)return
    previousList=list
    for(const id of ['entrants','positionBoard']){
      const parent=get(id)
      parent.replaceChildren()
      for(const p of rows){
        const row=document.createElement(id==='entrants'?'li':'div')
        row.className=p.id===room.id?'self':''
        const value=document.createElement('b')
        value.textContent=p.finishMs!=null ? raceTime(p.finishMs) : room.startAt ?
          (p.pose?.gate??0)+' / '+(run?.gates.length??'–') : p.id===room.host?'Hôte':'Prêt'
        row.append((room.startAt?p.rank+'  ':'')+p.name+(room.startAt && p.id===room.host && id==='entrants'?' · Hôte':''),value)
        parent.append(row)
      }
    }
  }

  // At most one poll in flight. A late reply cannot resurrect a room
  // after leaving it, nor rewind a start received by a newer request.
  async function send(action) {
    if(busy || (action==='sync' && (!room || awaiting)))return
    const seq=generation
    const sync=action==='sync'
    if(sync)awaiting=true
    else {
      busy=true
      label('raceIssue','')
      refresh()
    }
    const car=game().car
    const body={action,room:room?.room,token:room?.token}
    if(action==='create'||action==='join'){
      body.name=get('pilot').value.trim()||'Pilote'
      if(action==='create')body.track=selected?.id??null
      else body.room=get('roomKey').value.trim().toUpperCase()
    }
    if(action==='create'||action==='options'){
      body.collisions=get('contactMode').checked
      body.density=Number(get('roomDensity').value)
    }
    if(sync){
      Object.assign(body,shared.report(game(),room,paused))
      Object.assign(body.pose,{gate:run?.gate??0,finished:run?.finish!=null})
    }
    const sent=performance.now()
    const controller=new AbortController()
    const timeout=setTimeout(()=>controller.abort(),sync?4500:20000)
    try{
      const response=await fetch('/api/race',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(body),signal:controller.signal})
      const data=await response.json()
      if(seq!==generation) {
        if(response.ok && (action==='create'||action==='join'))sendLeave(data)
        return
      }
      if(sync && (busy || sent<stamp))return
      if(!response.ok)throw Object.assign(new Error(data.error),{code:data.code})
      const first=!room
      const changed=data.host!==room?.host||data.density!==room?.density||data.collisions!==room?.collisions
      const resetRace=room && room.round!==data.round && !data.startAt
      const started=!!data.startAt && data.startAt!==room?.startAt
      stamp=sent
      room=data
      if(failures) label('raceIssue','')
      failures=0
      if(first) {
        try{localStorage.setItem('rhone-pilot',body.name)}catch{}
        selected=tracks.find(t=>t.id===room.track)??null
        if(room.track&&!selected){leave();throw Object.assign(new Error('Parcours inconnu. Actualise le jeu.'),{code:'track'})}
        shared=roomWorld()
        roomTransit(true)
        reset(selected?.start??departureFrom(''),null)
        panel.hidden=false
      }
      if(started)begin((sent+performance.now())/2+room.startAt-room.now)
      if(resetRace) {
        run=null
        document.body.classList.remove('racing')
        reset(selected.start,null)
        open()
      }
      shared.receive(game(),data,body,(performance.now()-sent)*.5,car)
      if(sync&&(changed||started))refresh()
      names()
    }catch(error){
      if(seq!==generation)return
      if(sync && ++failures<3 && !['missing','session'].includes(error.code))return
      const message=error.code&&typeof error.code==='string'?error.message:'Serveur de jeu inaccessible. Vérifie ta connexion et l’adresse du salon.'
      if(sync&&['missing','session'].includes(error.code)){
        leave()
        reset(null)
        open()
      }
      label('raceIssue',message)
      if(sync&&failures===3)toast('Connexion au salon interrompue')
    }finally{
      clearTimeout(timeout)
      if(seq===generation) {
        if(sync) awaiting=false
        else {busy=false;refresh()}
      }
    }
  }
  setInterval(()=>{if(room)send('sync')},65)
  get('joinRoom').onclick=()=>send('join')
  get('hostRoom').onclick=()=>send('create')
  get('startRace').onclick=()=>{
    if(!room.track||room.startAt&&!mine()) get('menu').close()
    else send(room.startAt?'reset':'start')
  }
  get('copyKey').onclick=async()=>{
    try {
      await navigator.clipboard.writeText(room.room)
      label('raceIssue','Code copié')
    } catch { label('raceIssue','Code à partager sur le même serveur · '+room.room) }
  }
  get('invite').onclick=async()=>{
    const url=new URL(location.pathname,location.origin)
    url.hash='salon='+room.room
    const hint=['localhost','127.0.0.1','[::1]'].includes(url.hostname)?' · Lien limité à ce PC':''
    try {
      await navigator.clipboard.writeText(url.href)
      label('raceIssue','Lien copié'+hint)
    } catch { label('raceIssue',url.href+hint) }
  }
  function recover() {
    if (!run||run.finish!=null) return
    const last=run.gates[run.gate-1]
    run.route.index=last?Math.max(0,run.route.points.findIndex(p=>p.at>=last.distance)):0
    reset(last??selected.start,run.route)
    shared?.attach(game())
  }
  function tick(now,dt,blocked,ready) {
    paused=!!blocked
    if(!room&&!run)return
    const car=game().car
    let time=0, message=''
    if(run){
      if(room)time=now-run.at
      else {
        if(run.at===null&&ready)run.at=now
        else if(run.at!==null&&!paused)run.elapsed+=dt
        time=run.elapsed-3000
      }
      if(time>=0 && run.finish==null && !paused && !game().splash) {
        const g=run.gates[run.gate]
        if(run.last && crosses(g,run.last,car)){
          if(++run.gate===run.gates.length){
            run.finish=time
            if(!room){
              localRecords[selected.id]=Math.min(localRecords[selected.id]??Infinity,time)
              try{localStorage.setItem('rhone-times-v1',JSON.stringify(localRecords))}catch{}
            }else send('sync')
            unguide()
            refresh()
          }
        }
      }
      run.last={x:car.x,y:car.y,z:car.z}
      const next=run.gates[run.gate]
      const result=room?.players.find(p=>p.id===room.id)?.finishMs??run.finish
      if(result!=null)message='Arrivée · '+raceTime(result)
      else if(time<0)message=String(Math.ceil(-time/1000))
      else if(time<950)message='Partez !'
      else if(next && (car.x-next.x)*Math.sin(next.yaw)-(car.z-next.z)*Math.cos(next.yaw)>6 &&
        Math.hypot(car.x-next.x,car.z-next.z)<45)message='Porte manquée · R pour revenir'
      label('stopwatch',raceTime(result??time))
      label('gateCount',run.gate+' / '+run.gates.length+'  ·  '+(run.finish!=null?'Fin':next===run.gates.at(-1)?'Arrivée':'Portes'))
    } else {
      label('stopwatch',room.room)
      label('gateCount',room.players.length+' / 6 pilotes')
      if(room.track)message='En attente du départ'
    }
    label('raceMessage',message)
    show('positionBoard',!!room)
    return {car,collisions:room?.collisions??false,gate:run?.gates[run.gate],last:run?.gate===run?.gates.length-1,
      players:room?.players.filter(p=>p.id!==room.id&&p.pose)??[],
      frozen:run?time<0:!!room.track}
  }
  return {chooseMode,leave,tick,recover,invited:!!get('roomKey').value,
    restore:()=>shared?.attach(game()),get pending(){return busy},get racing(){return !!run||!!room?.track},get connected(){return !!room}}
}
