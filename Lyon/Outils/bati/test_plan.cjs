// Exercer le chargement, les filtres et la sélection du document autonome sans accès réseau.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const html=fs.readFileSync(path.resolve(__dirname,'../../Cache/bati/Plan-Lyon.html'),'utf8');
const source=html.split('<script>')[1].split('</script>')[0];
const elements=new Map();
class Trace{
 constructor(){this.rings=[]}
 moveTo(x,y){this.rings.push([[x,y]])}
 lineTo(x,y){this.rings.at(-1).push([x,y])}
 closePath(){}
}
const context={
 setTransform(){},fillRect(){},fill(){},stroke(){},isPointInPath(p,x,y){
  let inside=false;
  for(const a of p.rings){
   for(let i=0,j=a.length-1;i<a.length;j=i++){
    if((a[i][1]>y)!==(a[j][1]>y)&&x<(a[j][0]-a[i][0])*(y-a[i][1])/(a[j][1]-a[i][1])+a[i][0])inside=!inside;
   }
  }
  return inside
 }
};
function element(id){
 if(!elements.has(id))elements.set(id,{children:[],dataset:{},style:{},textContent:'',checked:true,value:'now',
  clientWidth:1365,clientHeight:780,
  append(...args){this.children.push(...args)},remove(){},replaceChildren(){this.children=[]},
  addEventListener(){},getContext(){return context}});
 return elements.get(id)
}
element('data').textContent=html.split('type="application/octet-stream">')[1].split('</script>')[0];
const fixture={
 document:{getElementById:element,createElement:n=>element(Symbol(n))},
 window:{addEventListener(){}},devicePixelRatio:1,Path2D:Trace,requestAnimationFrame:()=>1,
 DecompressionStream,Response,Blob,atob,Uint8Array,console
};
async function exercise(){
 await load();
 if(rows.length!==160576||!dataReady)throw Error('Paquet incomplet');
 preset(4);draw();
 if(!visible.some(r=>r[0]===3)||visible.some(r=>r[0]===4))throw Error('Îlot actuel');
 const x=(844482-843000)*10,y=(6519422-6519000)*10;
 pick(W/2+(x-X)*K,H/2-(y-Y)*K);
 if(!selected||selected[1]!==1275866178)throw Error('Sélection de la tour');
 $('epoch').value='then';updateFlags();draw();
 if(!visible.some(r=>r[0]===4)||visible.some(r=>r[0]===3))throw Error('Îlot antérieur');
 if(rows.filter(r=>activeFlags[r[0]]).length!==156715)throw Error('Nombre de bâtiments 2018');
 $('epoch').value='now';updateFlags();
 if(rows.filter(r=>activeFlags[r[0]]).length!==160563)throw Error('Nombre de bâtiments cumulés');
 $('patch').checked=false;updateFlags();
 if(rows.filter(r=>activeFlags[r[0]]).length!==160554)throw Error('Nombre de bâtiments avant reprises');
 $('patch').checked=true;updateFlags();
 for(let i=0;i<6;i++){preset(i);draw();console.log(presets[i][0],visible.length)}
 if(rivers.length<100||borders.length!==67)throw Error('Couches géographiques');
 console.log('Inventaire et sélection géographique vérifiés');
}
const full=source.slice(0,source.lastIndexOf('load().catch'))+'('+exercise.toString()+')()';
vm.runInNewContext(full,fixture).catch(err=>{console.error(err);process.exitCode=1});

