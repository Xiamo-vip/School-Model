import {prepare,select,buildMaxZ} from '../Game/Engine/stream.mjs';
import assert from 'node:assert/strict';
import {readFileSync as bytes,writeFileSync,existsSync,copyFileSync,renameSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
const path=n=>new URL('../Game/'+n,import.meta.url);
const json=n=>JSON.parse(bytes(path(n)));
const stream=json('Planting.json'),buf=bytes(path('Planting.bin'));
assert.equal(createHash('sha256').update(buf).digest('hex'),stream.hash);
const set=prepare(stream,buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength),['Trees','Hills','Understory'].map(n=>json(n+'.json')));
assert.equal(set.blocks.reduce((a,b)=>a+b.count,0),stream.total);
const lake=bytes(path('LakeEast.glb')),doc=JSON.parse(lake.subarray(20,20+lake.readUInt32LE(12)).toString());
function matrix(node) {
    const [x,y,z,w]=node.rotation,{yfov,aspectRatio,znear,zfar}=doc.cameras[node.camera].perspective;
    const eye=node.translation.map((p,j)=>p+doc.extras.rootInGameMetres[j]);
    // Rows of the inverse camera rotation
    const r=[1-2*y*y-2*z*z,2*x*y+2*z*w,2*x*z-2*y*w];
    const u=[2*x*y-2*z*w,1-2*x*x-2*z*z,2*y*z+2*x*w];
    const f=[2*x*z+2*y*w,2*y*z-2*x*w,1-2*x*x-2*y*y];
    const dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0);
    for(const a of [r,u,f])a.push(-dot(a,eye));
    const p=1/Math.tan(yfov/2),q=p/aspectRatio;
    const b=(zfar+znear)/(znear-zfar),c=2*zfar*znear/(znear-zfar);
    const M=[];
    for(let i=0;i<4;i++)M.push(q*r[i],p*u[i],b*f[i]+(i===3?c:0),-f[i]);
    return M;
}
const width=513,height=289;
const depth=new Float32Array(width*height).fill(1),sky=buildMaxZ(depth.slice(),width,height);
for(let y=0;y<height;y++)for(let x=0;x<width*.48;x++)depth[y*width+x]=.25;
const half=buildMaxZ(depth,width,height),block=buildMaxZ(new Float32Array(width*height),width,height);
const qa={method:'Planting.bin groups in six LakeEast cameras, zfar=280 m. Conservative group visibility before per-plant distances. Three artificial normalized depth fixtures (clear, left 48%, solid). Not real building occlusion or rendered frame counts.',
    stream:stream.hash,roots:stream.total,groups:set.blocks.length,results:[]};
for(const node of doc.nodes.filter(n=>n.camera!==undefined)) {
    const m=matrix(node),a=select(set,m),b=select(set,m,sky),c=select(set,m,half),d=select(set,m,block);
    assert(a.roots>0&&a.offscreen>0&&a.occluded===0);
    assert.deepEqual(a.keep.map(x=>x.off),b.keep.map(x=>x.off));
    assert(c.roots<=b.roots&&d.roots<=c.roots&&d.occluded>0);
    for(const run of [a,b,c,d]) assert.equal(run.roots+run.offscreen+run.occluded,stream.total);
    qa.results.push({camera:node.name,visibleBatches:b.keep.length,frustumCandidates:b.roots,rejectedByFrustum:b.offscreen,clearRejected:b.occluded,leftRejected:c.occluded,solidRejected:d.occluded,nearCrossings:d.roots});
}
assert.equal(qa.results.length,6);
assert(qa.results.every(x=>x.leftRejected>0));
const dest=new URL('../Reports/Streaming.json',import.meta.url);
if(process.argv.includes('--refresh')&&existsSync(dest)) {
    const dir=new URL('../../work/v20/bak/',import.meta.url); mkdirSync(dir,{recursive:true});
    copyFileSync(dest,new URL('Streaming.'+Date.now()+'.json',dir));
    const tmp=new URL('../Reports/Streaming.tmp',import.meta.url);
    writeFileSync(tmp,JSON.stringify(qa,null,2)); renameSync(tmp,dest);
}
if(!existsSync(dest))writeFileSync(dest,JSON.stringify(qa,null,2));
assert.deepEqual(JSON.parse(bytes(dest)),qa);
console.log('STREAM_OK',qa.roots,qa.groups,qa.results.length,qa.results[0]);
