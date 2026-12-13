import './welcome.css'

const icons = {
  ride: '<path d="M4 20 9 4m6 0 5 16M12 5v2m0 4v2m0 4v3"/>',
  competition: '<path d="M4 21V4h16v12H4"/><path fill="currentColor" stroke="none" d="M4 4h4v4H4zm8 0h4v4h-4zM8 8h4v4H8zm8 0h4v4h-4zM4 12h4v4H4zm8 0h4v4h-4z"/>',
  multi: '<circle cx="9" cy="8" r="3.3"/><path d="M2.5 20v-1a6.5 5.3 0 0 1 13 0v1M15 5a3.3 3.3 0 1 1 0 6.4m3 3a5 5 0 0 1 3.5 5.5"/>',
  city: '<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zm6-3v15M15 6v15"/>',
  setup: '<path d="M4 6h4m4 0h8M4 12h9m4 0h3M4 18h2m4 0h10"/><circle cx="10" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
  arrow: '<path d="M3 12h17m-7-7 7 7-7 7"/>',
  enter: '<path d="M21 5v9H4m5-5-5 5 5 5"/>'
}
const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24">' + icons[name] + '</svg>'

// The world stays in the game's own canvas. The native modal makes the
// underlying HUD inert until an action is chosen, including on touchscreens.
export function welcome(choose) {
  const panel = document.createElement('dialog')
  panel.id = 'welcome'
  panel.setAttribute('aria-labelledby', 'welcomeTitle')
  const button = (mode,label) => '<button type="button" data-choice="' + mode + '">' +
    icon(mode) + '<span>' + label + '</span>' + icon('arrow') + '</button>'
  panel.innerHTML = `
    <div class="w-head">
      <div class="w-place"><i aria-hidden="true"></i>Lyon <span>France</span></div>
      <div class="w-tools">
        <button type="button" data-choice="city" aria-keyshortcuts="T">${icon('city')}Plan</button>
        <button type="button" data-choice="setup" aria-keyshortcuts="Escape">${icon('setup')}Réglages</button>
      </div>
    </div>
    <div class="w-body">
      <h1 id="welcomeTitle" aria-label="Rhône Rush">
        <span>Rhône</span><span>Rush<i></i><i></i><i></i></span>
      </h1>
      <div class="w-modes" role="group" aria-label="Choisir un mode">
        ${button('ride','Balade libre')}
        ${button('competition','Courses')}
        ${button('multi','Multijoueur')}
      </div>
    </div>
    <div class="w-foot">
      <div class="w-hints" aria-hidden="true">
        <kbd>↑</kbd><kbd>↓</kbd> Choisir
        <kbd>${icon('enter')}</kbd> Valider
      </div>
      <div class="w-car"><span>Porsche</span> 911 GT3 RS</div>
    </div>`

  const buttons = Array.from(panel.querySelectorAll('button'))
  const modes = buttons.slice(2)
  const controller = new AbortController()
  const options = {signal:controller.signal}
  function select(choice) {
    if (controller.signal.aborted) return
    controller.abort()
    panel.close()
    panel.remove()
    choose(choice)
  }

  for (const button of buttons) {
    button.addEventListener('click', () => select(button.dataset.choice), options)
    // A stationary pointer can fire pointerenter during the reveal animation.
    button.addEventListener('pointermove', e => {
      if(e.pointerType==='mouse' && document.activeElement!==button)button.focus({preventScroll:true})
    }, options)
  }
  panel.addEventListener('cancel', e => {
    e.preventDefault()
    select('setup')
  },options)
  window.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey) return
    // Keep the car stationary while using the game's normal driving keys.
    e.stopImmediatePropagation()
    const active = document.activeElement
    const index = buttons.indexOf(active)
    const cycle = (list,direction) => {
      const next = (list.indexOf(active)+direction+list.length)%list.length
      list[next].focus()
    }
    const horizontal = matchMedia('(max-aspect-ratio:6/5)').matches
    const vertical = index < 2 || horizontal ? buttons : modes
    if(e.key==='ArrowDown')cycle(vertical,1)
    else if(e.key==='ArrowUp')cycle(vertical,-1)
    else if(horizontal && (e.key==='ArrowLeft'||e.key==='ArrowRight')){
      cycle(index < 2 ? buttons.slice(0,2) : modes,e.key==='ArrowLeft'?-1:1)
    }
    else if(e.key==='ArrowRight')buttons[index<2 ? (index+1)%2 : 0].focus()
    else if(e.key==='ArrowLeft')buttons[index<2 ? 2 : 1].focus()
    else if(e.key==='Home')modes[0].focus()
    else if(e.key==='End')modes.at(-1).focus()
    else if(e.key==='Tab')cycle(buttons,e.shiftKey?-1:1)
    else if(e.code==='KeyT')select('city')
    else if(e.key==='Escape')select('setup')
    else if(e.key==='Enter'||e.key===' '){
      if(!e.repeat)select((buttons[index]??modes[0]).dataset.choice)
    } else return
    e.preventDefault()
  },{...options,capture:true})

  document.body.append(panel)
  panel.showModal()
  modes[0].focus({preventScroll:true})
}
