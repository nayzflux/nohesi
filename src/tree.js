import { treeRecord,treeHabit } from './tree-botany.js'

// Same dimensions for the standing tree, its contact volume and its fall.
export function treeDimensions([,X,Z,measured,spread]) {
  const seed=Math.abs((X*73856093)^(Z*19349663))
  const h=Math.max(2.4, Number(measured)||6+seed%50/10)
  const diameter=Math.min(h*.97,Math.max(spread||h*.56,1.85))
  const thick=.105+h*.021+diameter*.009
  return {seed,h,diameter,thick}
}

// Keep the same colour when a tree leaves the near field or topples.
// Only the close-up renderer needs the crown shape and branching profile.
const colors=[0x92ac5c,0x729955,0x8aa65c,0xa2b966,0x669156,0x759964]
export function treeProfile(point, detailed=false) {
  const tree=treeDimensions(point)
  const record=treeRecord(point)
  const habit=record&&treeHabit(record,tree.h)
  tree.tint=habit?.tint??colors[tree.seed%6]
  if(detailed)tree.habit=habit
  return tree
}
