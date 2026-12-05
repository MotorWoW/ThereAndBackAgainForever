const fs=require('fs'); const src=fs.readFileSync(require('path').join(__dirname,'..','app','shell','route.js'),'utf8').replace('.pragma library','');
const R = new Function(src + '; return {tour, plan, pathYards, wayLines, parseWay, yardsBetween};')();
// random points: compare with brute force on small n, and NN baseline on large
function rnd(n, seed){ let s=seed; const r=()=>{s=(s*16807)%2147483647; return s/2147483647}; return Array.from({length:n},(_,i)=>({u:r()*500,v:r()*500,id:i,cont:1415}));}
function perms(a){ if(a.length<=1) return [a]; return a.flatMap((x,i)=>perms([...a.slice(0,i),...a.slice(i+1)]).map(p=>[x,...p])); }
const k=[40,40]; let worst=0;
for(let t=0;t<30;t++){ const pts=rnd(7,t+1); const start={u:250,v:250};
  const got=R.pathYards(start,R.tour(start,pts,k),k);
  let best=Infinity; for(const p of perms(pts)) best=Math.min(best,R.pathYards(start,p,k));
  worst=Math.max(worst,got/best); }
console.log('n=7 vs optimal: worst ratio', worst.toFixed(4));
const big=rnd(549,7); const t0=Date.now(); const tour=R.tour({u:0,v:0},big,k); const ms=Date.now()-t0;
const ids=new Set(tour.map(p=>p.id)); console.log('n=549:', ms,'ms, all visited:', ids.size===549, 'yards', Math.round(R.pathYards({u:0,v:0},tour,k)));
// nearest neighbour only for comparison
let cur={u:0,v:0}, left=big.slice(), nn=0; while(left.length){let bi=0,bd=Infinity; left.forEach((p,i)=>{const d=R.yardsBetween(cur,p,k); if(d<bd){bd=d;bi=i}}); nn+=bd; cur=left.splice(bi,1)[0];}
console.log('nearest-neighbour alone', Math.round(nn));
const free=R.tour(null,rnd(8,3),k); console.log('free start ok', free.length===8);
const p=R.plan({u:0,v:0,cont:1415},[...rnd(5,1),...rnd(4,2).map(x=>({...x,cont:1414}))],c=>k); console.log('plan legs', JSON.stringify(p.legs.map(l=>[l.cont,l.count])));
const maps={'1429':{name:'Elwynn Forest',type:3,rect:[0,1,0,1]}};
console.log(JSON.stringify([R.parseWay('/way Elwynn Forest 42.1 65.3 Herbs',maps),R.parseWay('/way #1429 42.1, 65.3',maps),R.parseWay('elwynn 10 20',maps),R.parseWay('Nowhere 1 2',maps)]));
console.log(R.wayLines([{map:1429,x:0.41951,y:0.6573,title:'Goldshire (Elwynn Forest)'}]));
