/* Reproduce the 78 plant-only submissions and attribute their vertices, triangles
   and draw calls to the submitted prototypes. Not a hardware time estimator. */
import {prepare} from '../Game/Engine/stream.mjs';
import {createQueue} from '../Game/Engine/instances.mjs';
import {readFileSync,existsSync,writeFileSync,renameSync,copyFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const root=p=>new URL('../'+p,import.meta.url);
const sums={};
function bytes(p){
  const v=readFileSync(root(p));sums[p]=createHash('sha256').update(v).digest('hex');return v;
}
const load=p=>JSON.parse(bytes(p));
const stream=load('Game/Planting.json'),file=bytes('Game/Planting.bin');
assert.equal(stream.hash,sums['Game/Planting.bin']);
const cat=['Trees','Hills','Understory'].map(k=>load('Game/'+k+'.json'));
const geo=new Map(cat.flatMap(a=>a.prototypes.map(p=>[p.name,p])));
const data=file.buffer.slice(file.byteOffset,file.byteOffset+file.byteLength);
const bank=prepare(stream,data,cat);
const metric=load('Game/Engine/LodErrors.json'),queue=createQueue(bank,cat,metric);
const details=new Set(stream.batches.map(k=>k.microLayer).filter(Boolean));
const lawn=new Set(stream.batches.filter(k=>k.kind==='lawn').flatMap(k=>k.meshes));
function label(n) {
  if(n.startsWith('Tree_'))return n.slice(n.lastIndexOf('_')+1);
  if(n.startsWith('Shrub_'))return 'Shrub';
  if(details.has(n))return 'Micro';
  if(lawn.has(n))return 'Turf';
  return 'Herbs';
}
const cameras=load('Reports/BenchCameras.json'),actual=load('Reports/CampusGPU.json');
const stats=load('Reports/Submission.json');
function counter(dest,k) {return dest[k]??={submissions:0,triangles:0,vertices:0,calls:0};}
const all={},top={},frames=[];
for(const [i,cam]of cameras.entries()){
  const baseline=actual.route[i],groups={},frame=queue.gather(cam);
  assert.equal(cam.name,baseline.name);assert.equal(stats.frames[i].triangles,baseline.mainTriangles);
  let bill=false;
  for(const b of frame.draws){
    const n=b.name,m=geo.get(n),group=label(n),imp=group==='Impostor';
    const dc=imp?Number(!bill):m.draw_sections;
    if(imp)bill=true;
    for(const v of [counter(groups,group),counter(all,group)]){
      v.triangles+=m.triangles*b.count;v.vertices+=m.render_vertices*b.count;
      v.calls+=dc;v.submissions+=b.count;
    }
    const t=top[n]??={submissions:0,triangles:0};
    t.submissions+=b.count;t.triangles+=m.triangles*b.count;
  }
  const sum=k=>Object.values(groups).reduce((n,v)=>n+v[k],0);
  assert.equal(sum('triangles'),baseline.mainTriangles);assert.equal(sum('calls'),baseline.plantDraws);
  assert.equal(sum('vertices'),stats.frames[i].vertices);assert.equal(sum('submissions'),stats.frames[i].submissions);
  frames.push({index:i,name:cam.name,groups});
}
for (const k of ['Engine/stream.mjs','Engine/instances.mjs']) bytes('Game/'+k);
bytes('Tools/plant_costs.mjs');
const result={method:'Main plant pass, 1920x1080. Includes separate roles for duplicate transition and grass details. No shadow / terrain; no timing proxy. Views unweighted, use repeated across views rather than unique root counts. CPU queue totals match all GPU main triangles and calls.',sums,all,top:Object.fromEntries(Object.entries(top).sort((a,b)=>b[1].triangles-a[1].triangles)),frames};
const path=root('Reports/Costs.json');
if(!existsSync(path)||process.argv.includes('--refresh')) {
  if(existsSync(path)){
    const folder=root('../work/v20/bak/');mkdirSync(folder,{recursive:true});
    copyFileSync(path,new URL('Costs.'+Date.now()+'.json',folder));
  }
  const tmp=root('Reports/Costs.writing');
  writeFileSync(tmp,JSON.stringify(result,null,1)+'\n',{flag:'wx'});renameSync(tmp,path);
}
assert.deepEqual(result,JSON.parse(readFileSync(path)));
console.log('COSTS_OK',frames.length,Object.keys(top).length);
console.table(all);
console.table(frames[0].groups);
console.table(frames[8].groups);
