import './timetable.css'
import { departures, findStops, lineSource, localTime, normalize, parisInstant,
  routePaths, source, timetable } from './timetable.js'
import { metres, pick } from './gps.js'

function el(tag,css,text){
  const node=document.createElement(tag)
  if(css)node.className=css
  if(text!==undefined)node.textContent=text
  return node
}
function button(css,text,action){
  const node=el('button',css,text)
  node.type='button'
  node.onclick=action
  return node
}
function link(text,url){
  const node=el('a',null,text)
  node.href=url
  node.target='_blank'
  node.rel='noopener'
  return node
}
function badge(line){
  const node=el('span','ttBadge',line.name)
  node.style.backgroundColor=line.color
  node.style.color=line.text
  node.title=line.mode+' '+line.name+' · '+line.longName
  return node
}
function shortDay(day){
  return day.slice(8)+'/'+day.slice(5,7)+'/'+day.slice(2,4)
}

const primary=route=>[1,7,0,4].includes(route.type)

// The map is a consultation layer. The active driving destination still
// uses the nearest accessible public street, never an underground platform.
export function bindTimetable({plan,project,currentGame,choose,refresh}){
  const city=document.getElementById('city')
  const directory=city.querySelector('.directory')
  const toggle=button('ttSwitch','Transports',()=>setActive(!active))
  toggle.insertAdjacentHTML('afterbegin','<svg aria-hidden="true" viewBox="0 0 24 24"><rect x="5" y="3" width="14" height="15" rx="3"/><path d="M5 11h14M8 3h8M9 15h.5M14.5 15h.5M9 18l-3 3m9-3 3 3"/></svg>')
  toggle.id='timetableSwitch'
  toggle.setAttribute('aria-pressed','false')
  toggle.setAttribute('aria-controls','timetable')
  city.querySelector('.planFrame').append(toggle)
  const panel=el('div','ttPanel')
  panel.id='timetable'
  panel.hidden=true
  directory.after(panel)
  const header=el('div','ttHead')
  const back=button('ttBack','← Arrêts',()=>{
    selected=null
    filter=null
    search()
    input.focus({preventScroll:true})
  })
  const title=el('h3','ttTitle')
  header.append(title,back)
  const input=el('input','ttSearch')
  input.type='search'
  input.placeholder='Arrêt ou ligne (D, F2, T1…)'
  input.setAttribute('aria-label','Rechercher un arrêt ou une ligne')
  input.autocomplete='off'
  const timeBox=el('div','ttTimeRow')
  const when=el('input','ttTime')
  when.type='datetime-local'
  when.min=source.from+'T00:00'
  when.max=source.to+'T23:59'
  when.setAttribute('aria-label','Date et heure de Lyon')
  const now=button('', 'Maintenant',()=>{
    setClock()
    renderBoard()
  })
  timeBox.append(when,now)
  const list=el('div','ttList')
  const footer=el('div','ttLegal')
  footer.append(link('TCL · SYTRAL Mobilités',source.catalogue),' · ',link('Licence Mobilités',source.terms),
    el('br'), 'Du '+shortDay(source.from)+' au '+shortDay(source.to)+' · ',link('Tracés ouverts',lineSource.terms))
  panel.append(header,input,timeBox,list,footer)
  let active=false,selected=null,filter=null,markers=[]
  const colors=['#101621','#f3f5ff']

  function setClock(){
    const t=localTime()
    const valid=t.date>=source.from && t.date<=source.to
    when.value=valid?t.date+'T'+t.time:source.from+'T08:00'
    now.hidden=!valid
  }
  function setActive(value){
    active=value
    toggle.setAttribute('aria-pressed',String(value))
    directory.hidden=active
    panel.hidden=!active
    markers=[]
    selected=filter=null
    if(active){
      setClock()
      search()
    }else refresh()
  }
  function explainTrace(line){
    if(!routePaths(line).length)list.append(el('p','ttNote','Horaires disponibles sans tracé sur le plan.'))
    else if(lineSource.fallback?.relations?.[line.id]){
      const info=el('p','ttNote','Tracé indicatif © ')
      info.append(link('OpenStreetMap',lineSource.fallback.url),' · arrêts vérifiés avec le GTFS')
      list.append(info)
    }
  }
  function search(){
    title.textContent='Arrêts et lignes'
    input.hidden=false
    timeBox.hidden=back.hidden=true
    list.replaceChildren()
    const text=normalize(input.value)
    filter=text?timetable().routes.find(r=>normalize(r.name)===text):null
    if(filter){
      const note=el('p','ttNote',filter.mode+' '+filter.name+' · '+filter.longName)
      list.append(note)
      explainTrace(filter)
    }
    const matches=findStops(text,currentGame().car,filter?200:40)
    list.append(el('p','ttLabel',text?'Résultats':'Près de la voiture'))
    if(!matches.length)list.append(el('p','ttNote','Aucun arrêt dans cette zone de jeu.'))
    for(const {station,distance} of matches){
      const row=button('ttRow',undefined,()=>select(station))
      row.append(badge(filter && station.routes.includes(filter)?filter:station.routes[0]),
        el('span','ttGrow',station.name),el('span','ttNote',metres(distance)))
      row.title=station.name+' · '+station.routes.map(r=>r.name).join(' ')
      list.append(row)
    }
    list.scrollTop=0
    refresh()
  }
  function select(station){
    selected=station
    if(!station.routes.includes(filter))filter=null
    Object.assign(plan,{x:station.x,z:station.z,zoom:Math.max(plan.zoom,5)})
    title.textContent='Horaires théoriques'
    back.hidden=timeBox.hidden=false
    input.hidden=true
    renderBoard()
    // Refuse the GPS fallback inside a tunnel or on a private road.
    const spot=pick(station.x,station.z)
    if(spot && !spot.segment.private && !spot.segment.tunnel){
      choose({s:spot.s,label:station.name+' · Accès rue'})
    }else{
      list.prepend(el('p','ttAlert','Accès routier introuvable. Destination GPS inchangée.'))
      refresh()
    }
  }

  function renderBoard(){
    list.replaceChildren(el('h4','ttStation',selected.name))
    const tabs=el('div','ttTabs')
    for(const line of selected.routes){
      const tab=button('',undefined,()=>{
        filter=filter===line?null:line
        renderBoard()
        refresh()
        list.querySelectorAll('.ttTabs button')[selected.routes.indexOf(line)]?.focus({preventScroll:true})
      })
      tab.append(badge(line))
      tab.setAttribute('aria-label',line.mode+' '+line.name)
      tab.setAttribute('aria-pressed',String(line===filter))
      tabs.append(tab)
    }
    list.append(tabs)
    if(now.hidden)list.append(el('p','ttAlert','Archives · La date du jour est hors de la période du réseau.'))
    if(filter)explainTrace(filter)
    const [day,hm]=(when.value||'').split('T')
    const instant=day && hm ? parisInstant(day,hm) : undefined
    if(instant===undefined||day<source.from||day>source.to){
      list.append(el('p','ttAlert','Choisis une date et une heure valides pour ce réseau.'))
      return
    }
    const events=departures(selected,instant,{route:filter,limit:30})
    if(!events.length)list.append(el('p','ttNote','Aucun départ prévu dans les 24 h couvertes.'))
    for(const item of events){
      const t=localTime(item.time)
      const row=el('div','ttRow')
      const to=item.headsign||item.route.longName
      row.append(badge(item.route),el('span','ttGrow',to),
        el('span','ttClock',(t.date===day?'':'+1 j ')+t.time))
      row.title=to+' · Arrêt '+item.platform.id
      list.append(row)
    }
    list.scrollTop=0
  }
  input.oninput=search
  input.onkeydown=e=>{
    e.stopPropagation()
    if(e.key==='Escape'){
      e.preventDefault()
      if(input.value){input.value='';search()}else setActive(false)
    }
    if(e.key==='Enter'||e.key==='ArrowDown'){
      e.preventDefault()
      const row=list.querySelector('button')
      if(e.key==='Enter')row?.click()
      else row?.focus()
    }
  }
  when.onkeydown=e=>e.stopPropagation()
  when.onchange=renderBoard

  function draw(ctx){
    const {routes,stations}=timetable()
    ctx.save()
    ctx.fillStyle='#101621a6'
    ctx.fillRect(0,0,960,960)
    ctx.lineJoin=ctx.lineCap='round'
    const lines=filter?[filter]:routes.filter(primary)
    for(const line of lines){
      const paths=routePaths(line)
      if(!paths.length)continue
      const nominal=paths.filter(t=>!t.kind||t.kind==='NOM')
      ctx.beginPath()
      for(const trace of nominal.length?nominal:paths){
        for(const points of trace.paths){
          for(let i=0;i<points.length;i+=2){
            const [x,y]=project({x:points[i],z:points[i+1]})
            if(i)ctx.lineTo(x,y)
            else ctx.moveTo(x,y)
          }
        }
      }
      ctx.lineWidth=filter?13:8
      ctx.strokeStyle=colors[0]
      ctx.stroke()
      ctx.lineWidth=filter?8:4
      ctx.strokeStyle=line.color
      ctx.stroke()
    }
    markers=[]
    const labels=[]
    const stops=selected?[selected,...stations.filter(s=>s!==selected)]:stations
    for(const station of stops){
      const main=station===selected
      if(!main && (filter?!station.routes.includes(filter):plan.zoom<2.8&&!station.routes.some(primary)))continue
      const [x,y]=project(station)
      if(x<0||y<0||x>960||y>960)continue
      const radius=main?14:filter?8:station.routes.some(primary)?6:4.5
      const ink=main?'#d3ff39':colors[1]
      ctx.beginPath()
      ctx.arc(x,y,radius,0,Math.PI*2)
      ctx.fillStyle=ink
      ctx.fill()
      ctx.lineWidth=3
      ctx.strokeStyle=colors[0]
      ctx.stroke()
      markers.push({x,y,station})
      if(!main && plan.zoom<(filter?2.5:4))continue
      if(!main && labels.some(l=>Math.abs(l.x-x)<192 && Math.abs(l.y-y)<47))continue
      labels.push({x,y,ink,text:station.name})
    }
    ctx.lineWidth=6
    ctx.font='bold 21px Barlow, sans-serif'
    ctx.textAlign='center'
    ctx.textBaseline='middle'
    for(const l of labels.reverse()){
      const x=Math.min(860,Math.max(100,l.x)), y=l.y<50?l.y+31:l.y-28
      ctx.strokeStyle=colors[0]
      ctx.strokeText(l.text,x,y,185)
      ctx.fillStyle=l.ink
      ctx.fillText(l.text,x,y,185)
    }
    ctx.restore()
  }

  function tap(x,y){
    let target, best=30
    for(const m of markers){
      const distance=Math.hypot(m.x-x,m.y-y)
      if(distance<best){best=distance;target=m.station}
    }
    if(!target)return false
    select(target)
    return true
  }
  return {draw,tap,get active(){return active}}
}
