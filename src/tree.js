// Same dimensions for the standing tree, its contact volume and its fall.
export function treeProfile([,X,Z,measured,spread]) {
  const seed=Math.abs((X*73856093)^(Z*19349663))
  const h=Math.max(2.4, Number(measured)||6+seed%50/10)
  const diameter=Math.min(h*.97,Math.max(spread||h*.56,1.85))
  const thick=.105+h*.021+diameter*.009
  const tint=[0x92ac5c,0x729955,0x8aa65c,0xa2b966,0x669156,0x759964][seed%6]
  return {seed,h,diameter,thick,tint}
}
