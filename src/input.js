import { clamp } from './physics.js'

const get = id => document.getElementById(id)
export function controls(settings, save, action) {
  const keys = new Set()
  const bindings = ['steer', 'gas', 'brake']
  let signature
  let calibration
  let previous = []
  const device = get('device')
  window.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.repeat) return
    if (e.code === 'Escape' || e.code === 'KeyP') {
      e.preventDefault()
      action('pause')
      return
    }
    if (e.code === 'KeyT') {
      action('atlas')
      return
    }
    if (get('menu').open) return
    if (e.code === 'KeyB') action('explore')
    if (e.code === 'KeyV') action('cockpit')
    if (e.code === 'KeyG') action('streetview')
    if (e.code === 'KeyL') action('freecam')
    keys.add(e.code)
    if (e.code === 'KeyC') action('camera')
    if (e.code === 'KeyM') action('sound')
    if (e.code === 'KeyR') action('recover')
  })
  window.addEventListener('keyup', e => keys.delete(e.code))
  window.addEventListener('blur', () => keys.clear())

  function list(pads) {
    const ids = pads.map(pad => pad.id).join('/')
    if (ids === signature) return
    signature = ids
    device.replaceChildren(new Option('Clavier et manette automatique', ''))
    for (const pad of pads) device.add(new Option(pad.id, pad.id))
    device.value = pads.some(p => p.id === settings.device) ? settings.device : ''
    const selected = pads.find(p => p.id === device.value)
    get('bindings').hidden = !selected
    get('deviceHint').textContent = selected ? 'Choisis les axes. Centre le volant, relâche les pédales et lance le calibrage pour activer le volant.' :
      'Branche un volant puis actionne une commande. Choisis ensuite son nom dans la liste.'
    if (!selected) return
    bindings.forEach((name, i) => {
      const select = get(name)
      select.replaceChildren()
      selected.axes.forEach((v, j) => select.add(new Option('Axe ' + (j + 1), j)))
      select.value = settings.axes[name] ?? i
    })
  }
  device.onchange = () => {
    settings.device = device.value
    settings.axes = {}
    settings.limits = null
    signature = null
    calibration = null
    save()
  }
  for (const name of bindings) {
    get(name).onchange = e => {
      settings.axes[name] = Number(e.target.value)
      settings.limits = null
      save()
    }
  }
  get('calibrate').onclick = () => {
    if (calibration) {
      settings.limits = calibration
      calibration = null
      save()
      get('calibrate').textContent = 'Recalibrer'
      get('deviceHint').textContent = 'Calibrage enregistré sur cet appareil.'
    } else {
      calibration = {}
      get('calibrate').textContent = 'Enregistrer la course des axes'
    }
  }

  return function poll() {
    const pads = Array.from(navigator.getGamepads?.() || []).filter(Boolean)
    if (get('menu').open) list(pads)
    const selected = pads.find(p => p.id === settings.device)
    const pad = selected ?? pads.find(p => p.mapping === 'standard')
    const held = (...codes) => codes.some(key => keys.has(key))
    const result = {
      rewind: held('KeyF'),
      flash: held('KeyE'),
      horn: held('KeyH'),
      lookBack: held('KeyX'),
      // Held to fly the free camera faster.
      fast: held('ShiftLeft', 'ShiftRight'),
      lookX: 0, lookY: 0,
      gas: Number(held('KeyW', 'KeyZ', 'ArrowUp')),
      brake: Number(held('KeyS', 'ArrowDown', 'Space')),
      keyboardBrake: held('KeyS', 'ArrowDown'),
      steer: Number(held('ArrowRight', 'KeyD')) - Number(held('ArrowLeft', 'KeyA', 'KeyQ'))
    }
    if (selected && (get('menu').open || settings.limits)) {
      get('values').textContent = selected.axes.map((v, i) => (i + 1) + ' · ' + v.toFixed(2)).join('  /  ')
      if (calibration) get('deviceHint').textContent = 'Tourne à fond de chaque côté et enfonce chaque pédale, puis enregistre.'
      bindings.forEach((name, i) => {
        const value = selected.axes[settings.axes[name] ?? i]
        if (value === undefined) return
        if (calibration) {
          const c = calibration[name] ??= { rest: value, min: value, max: value }
          c.min = Math.min(value, c.min)
          c.max = Math.max(value, c.max)
        }
        const c = settings.limits?.[name]
        if (!c) return
        const distance = value - c.rest
        const range = distance > 0 ? c.max - c.rest : c.rest - c.min
        const position = range < 0.05 ? 0 : clamp(distance / range, -1, 1)
        if (Math.abs(position) > 0.035 && !result[name]) result[name] = i ? Math.abs(position) : position
      })
      result.wheel = !held('ArrowRight', 'KeyD', 'ArrowLeft', 'KeyQ', 'KeyA')
      result.analog = result.wheel
    } else if (pad && !selected) {
      const stick = pad.axes[0] || 0
      if (!result.steer && Math.abs(stick) > 0.08) {
        result.steer = Math.sign(stick) * ((Math.abs(stick) - 0.08) / 0.92) ** 1.35
        result.analog = true
      }
      result.gas = Math.max(result.gas, pad.buttons[7]?.value || 0)
      result.brake = Math.max(result.brake, pad.buttons[6]?.value || 0)
      result.rewind ||= Boolean(pad.buttons[4]?.pressed)
      result.flash ||= Boolean(pad.buttons[5]?.pressed)
      result.horn ||= Boolean(pad.buttons[0]?.pressed)
      const dead = v => Math.abs(v || 0) > 0.14 ? v : 0
      result.lookX = dead(pad.axes[2])
      result.lookY = dead(pad.axes[3])
      for (const [button, name] of [[9, 'pause'], [3, 'camera'], [2, 'recover']]) {
        if (pad.buttons[button]?.pressed && !previous[button]) action(name)
      }
      previous = pad.buttons.map(b => b.pressed)
    }
    return result
  }
}
