// Same street key for LYVIA addresses, PVO records and IGN road names.
// The server must not load the playable street graph to compare surveys.
export const fold=s=>String(s??'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim()
export const street=s=>fold(s).replace(/[^a-z0-9]+/g,' ').replace(/\bst\b/g,'saint').trim()

export function inside(x,z,ring) {
  let hit=false
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const [a,b]=ring[i],[c,d]=ring[j]
    if((b>z)!==(d>z)&&x<a+(c-a)*(z-b)/(d-b))hit=!hit
  }
  return hit
}
