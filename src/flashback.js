import { copyPatrol } from './police.js'

export const duration = 8

// Only simulation data belongs in the history. Settings and saved records
// survive rewinds. Each snapshot is consumed when it becomes the live state.
export function flashback() {
  const history = []
  let cursor = 0

  function remember(game) {
    cursor = game.elapsed
    const previous = history.at(-1)
    if (previous && game.elapsed - previous.elapsed < 1 / 35) return
    const { car, traffic, location, score } = game
    history.push({
      ...game,
      car: { ...car, wheels: car.wheels.map(w => ({ ...w })) },
      honks: [...game.honks],
      traffic: traffic.map(t => ({ ...t })),
      location: { ...location },
      score: { ...score },
      police: game.police && copyPatrol(game.police)
    })
    while (cursor - history[0].elapsed > duration) history.shift()
  }

  function rewind(game, dt) {
    if (!history.length) return game
    cursor = Math.max(history[0].elapsed, cursor - dt * 2)
    let restored = game
    while (history.length && history.at(-1).elapsed >= cursor) restored = history.pop()
    restored.score.record = game.score.record
    return restored
  }

  function available() {
    return history.length ? Math.max(0, cursor - history[0].elapsed) : 0
  }

  function reset(game) {
    history.length = 0
    remember(game)
  }

  return { remember, rewind, reset, available }
}
