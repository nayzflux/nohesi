// LyonTech La Doua. Local metre frames correspond to the rectified plates in
// scripts/geo/campus_grounds.py. Picked from the 2023 orthophoto, LiDAR and
// OSM. No imagery in the bundle. Positive bearings rotate east towards south.
// Pitches: type, centre on plate, outer width/length, additional rotation,
// painted width/length or number of courts & spacing. Keep the two stadium
// surfaces first so the football field sits in the middle of the dirt oval.
export const sites = [
  {
    name:'sapin', frame:[2300,-2790,320,320,-17.8],
    pitches:[
      ['track250',264,103.3,59.2,107.8],
      ['sprint',235.1,116.7,10,135.2],
      ['longJump',264,103,9.1,80.8],
      ['football',171,158.55,65.2,111.7,-90,60,100],
      ['rugby',175.2,232.2,75.2,122.2,-90,68,95],
      ['gridiron',181.5,91.3,67,89,-90,48.8,87],
      ['javelin',47.1,259.4,8.1,36,-11.6],
      ['run',106.2,164.5,3.2,20],
      ['run',106.2,199.45,3.2,20],
      ['shot',97.9,254.45,3.1,20],
    ],
    // Positions of detached mast heads, height above grade and azimuth
    // towards the field in local degrees from +v. The middle pair lights
    // both the rugby and football pitches. Move their bases clear of the
    // footpath and the southern pair off the wider service lane.
    lights:[
      [139.4,124.6,17.2,0],[204,124.7,17.2,0],
      [148.1,194.65,16.6,0,2],[202.9,194.65,16.6,0,2],
      [147.8,269.1,18,180],[202.8,269.1,17.8,180],
      [242.2,57.2,16,-65],[241.9,149.4,15.7,-110],
      [293.8,68.8,16,70],[293.9,137.7,16,110],
    ]
  },
  {name:'guillermet', frame:[2194,-2821,140,210,34.49],
    pitches:[['football',69.95,105.25,65.4,105.45,0,60,100]],
    lights:[[36.7,80.6,15.7,-90],[36.6,130.6,15.7,-90],[104.4,71.8,19.8,90],[104.4,138.7,19.8,90]]},
  {name:'coubertin', frame:[2160,-2640,135,80,-17.8],
    // One offset court and three adjoining courts. OSM 1154681104 is
    // already rendered by enclosures.js, including the gap at the gate.
    pitches:[['tennis',34.35,42,17.8,36,0,1,18],['tennis',70.5,38,53.8,35.9,0,3,18.05],
      ['sand',106.5,36.6,16.3,32.2]]},
  {name:'ostermeyer', frame:[3429,-3071,320,310,-17.8],
    pitches:[
      ['track400',167.6,149.8,94.4,165.4],
      ['dirt',168,149.8,66,105,0,66,105],
      ['football',52.6,122.35,75.3,121.1,0,68,105],
      ['rugby',260.1,113.75,76.1,109,0,68,95],
    ],
    lights:[
      [114.6,82.5,30.3,-68],[213.6,82,30.3,63],[212.9,217.6,30.3,119],[114.7,219.7,30.3,-116],
      [221.2,84.7,16.6,-90],[299.1,85.3,16.6,90],[221.2,143.1,16.6,-90],[299.2,143.3,16.6,90],
      // Southeast pole (94.3,154.3) is already a PCRS lighting fixture.
      [13.3,91,15.6,-90],[93.5,91.3,15.6,90],
    ]},
  {name:'vanel', frame:[3485,-2963,110,110,-17.8],
    pitches:[['tennis',48.25,42,53.6,35.6,0,3,18.05],['tennis',57.35,81.55,35.3,35.4,0,2,18.05],
      ['pelota',84.45,32.3,18.1,16.7]],
    lights:[[21.1,41.9,14.4,-90],[75.5,41.9,14.4,90],[39,81.3,14.4,-90],[75,81.3,14.4,90]]},
  {name:'insa', frame:[3815,-3060,320,152,-17.8],
    // Two OSM sub-pitches (1310759372/3) refine the older outline 593852761.
    pitches:[['basketball',189.45,66.45,15.8,30.1,-90,14,25.9],
      ['basketball',189.4,82.45,15.8,30.1,-90,14,25.9],
      ['beach',56.9,88.8,37.5,28.9,-90,3,11.1],['beach',210.4,100.05,15.8,24.3,-90,1,0]]},
  {name:'garden', frame:[3048,-2945,245,128,-17.8],
    pitches:[['tennis',177.9,66.9,73.75,36.6,0,4,18.8],
      ['allotment',43.6,90.9,38.2,7.7],['allotment',89,91,38,7.8]]},
  {name:'south', frame:[2820,-2429,60,75,-17.8],pitches:[['tennis',30.7,37.7,16.3,35.3,0,1,18]]},
  {name:'curie', frame:[3313.94,-2723.01,20,20,-17.8],pitches:[['forecourt',10,8,15.2,9.8]]},
  {name:'germain', frame:[3242,-2770,20,20,-17.8],pitches:[['courtGarden',10,10,9.4,15.2]]}
]

// OSM leisure=picnic_table and sport=table_tennis. No reported bearings.
// Align with nearby walks. Four positions moved 0.5–1.35 m to clear a tree,
// a façade and the full rendered path/road widths. Two more tables moved
// onto the grass by the new Galilée stair, up to 3.7 m from their OSM points.
export const tables = [
  [2605.51,-2802.36,'concrete'],[2612.16,-2804.3,'concrete'],
  [2301.6,-2444.71,'wood'],[2311.93,-2471.74,'wood'],
  [2351.58,-2608.84,'concrete'],[2353.36,-2605.14,'concrete'],
  [2211.95,-2469.9,'concrete'],[2252.33,-2465.8,'concrete'],[2248.7,-2465.45,'concrete'],
  [2501.86,-2575.03,'ping'],[3112.31,-2556.15,'wood'],[3109.26,-2552.74,'wood'],
  [3094.74,-2550.25,'wood'],[3100.37,-2551.62,'wood'],[2749.7,-2507.43,'wood'],
  [2883.46,-2555.03,'wood'],[2876.84,-2553.22,'wood'],[2881.53,-2559.55,'wood'],
  [2876.94,-2557.69,'wood'],[2879.76,-2555.14,'wood'],[3879.25,-3171.85,'wood'],[2809.98,-2391.94,'ping']
]

export function location(frame,u,v,angle=0) {
  const [x,z,w,l,degrees]=frame, yaw=degrees*Math.PI/180
  const c=Math.cos(yaw), s=Math.sin(yaw)
  return {x:x+(u-w/2)*c-(v-l/2)*s,z:z+(u-w/2)*s+(v-l/2)*c,yaw:yaw+angle*Math.PI/180}
}

export const grounds=sites.flatMap(({name,frame,pitches})=>
  pitches.map(([kind,u,v,w,l,angle,a,b])=>({name,kind,w,l,a,b,...location(frame,u,v,angle)})))
