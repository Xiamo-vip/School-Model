/* V20 end-to-end instance/Tier/physics smoke test. Node 18+, no GPU or rendering implicit. */
import {prepare,buildMaxZ} from '../Game/Engine/stream.mjs';
import {createQueue,levels,fitCuts,ERROR_PX} from '../Game/Engine/instances.mjs';
import {readFileSync,writeFileSync,renameSync,openSync,readSync,closeSync,mkdirSync,copyFileSync,existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const url=p=>new URL('../'+p,import.meta.url),bytes=p=>readFileSync(url(p));
const sha=b=>createHash('sha256').update(b).digest('hex'),json=p=>JSON.parse(bytes(p));
const stream=json('Game/Planting.json'),file=bytes('Game/Planting.bin'),data=file.buffer.slice(file.byteOffset,file.byteOffset+file.byteLength);
assert.equal(stream.hash,sha(file));
const raw=new Float32Array(data);
const catalog=['Trees','Hills','Understory'].map(n=>json('Game/'+n+'.json'));
const bank=prepare(stream,data,catalog);
const err=json('Game/Engine/LodErrors.json'),queue=createQueue(bank,catalog,err),standard=createQueue(bank,catalog);
const geometry=new Map(catalog.flatMap(a=>a.prototypes.map(o=>[o.name,o])));
const palette=new Uint16Array(stream.total);
for(const b of stream.batches)palette.fill(b.id,b.offset/40,b.offset/40+b.count);
assert.equal(Object.keys(err.errors).length,29);
const policy={};
for(const [name,e]of Object.entries(err.errors)) {
    const c=fitCuts(e);
    for(let i=0;i<4;i++){
        assert(c[i]*1.12*e[i]<=ERROR_PX[i]+1e-9);
        if(i)assert(c[i]*1.12<c[i-1]*.88);
        const mid=levels(c[i],c);
        assert.equal(mid[0],i);assert.equal(mid[1],i+1);assert(Math.abs(mid[2]-.5)<1e-8);
        assert.deepEqual(levels(c[i]*1.121,c),[i,i,1]);assert.deepEqual(levels(c[i]*.879,c),[i+1,i+1,1]);
    }
    assert.deepEqual(levels(0,c,false),[3,3,1]);
    policy[name]=c.map(x=>Number(x.toFixed(4)));
}
const norm=q=>q.map(a=>a/Math.hypot(...q));
function axes(quat) {
    const [x,y,z,w]=norm(quat);
    return [[1-2*y*y-2*z*z,2*x*y+2*z*w,2*x*z-2*y*w],
      [2*x*y-2*z*w,1-2*x*x-2*z*z,2*y*z+2*x*w],
      [2*x*z+2*y*w,2*y*z-2*x*w,1-2*x*x-2*y*y]];
}
function camera(name,eye,axis,fovY,zfar=280,znear=.042,height=1080) {
    for(let j=0;j<3;j++)assert(Math.abs(Math.hypot(...axis[j])-1)<.00001);
    const [r,u,f]=axis;
    for(const a of [r,u,f])a.push(-a.reduce((v,x,i)=>v+x*eye[i],0));
    const p=1/Math.tan(fovY/2),q=p*9/16,A=(zfar+znear)/(znear-zfar),B=2*znear*zfar/(znear-zfar),vp=[];
    for(let i=0;i<4;i++)vp.push(q*r[i],p*u[i],A*f[i]+(i===3?B:0),-f[i]);
    return {name,eye,height,fovY,zfar,viewProjection:vp};
}
function lake() {
    const f=openSync(url('Game/LakeEast.glb'),'r'),hdr=Buffer.alloc(20);
    readSync(f,hdr,0,20,0);const buf=Buffer.alloc(hdr.readUInt32LE(12));
    readSync(f,buf,0,buf.length,20);closeSync(f);
    const doc=JSON.parse(buf);
    return doc.nodes.filter(n=>n.camera!==undefined).map(n=>{
        const p=doc.cameras[n.camera].perspective;
        assert(Math.abs(p.aspectRatio-16/9)<.00001);
        return camera(n.name,n.translation.map((x,j)=>x+doc.extras.rootInGameMetres[j]),axes(n.rotation),p.yfov,p.zfar,p.znear);
    });
}
const convert=([x,y,z])=>[x,z,-y],vertical=lens=>2*Math.atan(36*9/(32*lens));
function contacts() {
    return Object.entries(json('Reports/ContactCameras.json').V20.cameras).map(([name,c])=>{
        const col=k=>convert(c.matrix.map(row=>row[k]));
        return camera(name,col(3),[col(0),col(1),col(2)],vertical(c.lens),c.far,.025);
    });
}
function route(){
    const mx=bytes('Tools/MX.npy'),start=10+mx.readUInt16LE(8);
    assert(mx.toString('latin1',10,start).includes("'descr': '<f8'")&&mx.length-start===11997*64);
    return Array.from({length:64},(_,j)=>{
        const frame=Math.round(j*11996/63);
        const [x,y,z,qw,qx,qy,qz,lens]=Array.from({length:8},(_,i)=>mx.readDoubleLE(start+64*frame+8*i));
        return camera('MX'+frame,convert([x,y,z]),axes([qx,qy,qz,qw]).map(convert),vertical(lens),360,.035);
    });
}
// Independent physical radius search (no block bounds); the radius query cannot depend on the viewing direction.
function exact(eye,rad) {
    const ids=[];
    for(const b of stream.batches)if(b.collision){
        const base=b.offset/40;
        for(let i=base;i<base+b.count;i++){
            const o=i*10;
            if((eye[0]-raw[o])**2+(eye[1]-raw[o+1])**2+(eye[2]-raw[o+2])**2<=rad*rad)ids.push(i);
        }
    }
    return ids;
}
function audit(res){
    let sub=0,tris=0,verts=0,draws=0,extra=0,dual=0;
    const rows=new Map();
    for(const b of res.draws){
        const proto=geometry.get(b.name);
        assert(!b.name.endsWith('_Collision')&&b.count>0&&b.count<=b.ids.length);
        sub+=b.count;draws+=proto.draw_sections;tris+=proto.triangles*b.count;verts+=proto.render_vertices*b.count;
        for(let i=0;i<b.count;i++){
            const id=b.ids[i],group=stream.batches[palette[id]],alpha=b.clip[i];
            assert(id<stream.total&&Math.abs(alpha)<=1&&alpha!==0);
            if(group.microLayer===b.name){assert.equal(alpha,1);extra++;continue;}
            const lod=group.meshes.indexOf(b.name);assert(lod>=0);
            const old=rows.get(id);
            if(!old)rows.set(id,[lod,alpha]);
            else {
                assert.equal(Math.abs(lod-old[0]),1);
                assert.equal(alpha,-old[1]);assert((alpha>0)===(lod<old[0]));
                old[1]=0;dual++;
            }
        }
    }
    for(const [,a] of rows.values())assert(a===0||a===1);
    for(const [k,v]of Object.entries({submissions:sub,vertices:verts,triangles:tris,drawCalls:draws,visibleRoots:rows.size,inner:extra,transitions:dual}))assert.equal(res.stats[k],v);
    return rows;
}
const frames=[...lake(),...contacts(),...route()];
const expected=json('Reports/Streaming.json').results;
const unculled=createQueue({...bank,blocks:bank.blocks.map(b=>({...b,lo:[-1e5,-1e5,-1e5],hi:[1e5,1e5,1e5]}))},catalog,err);
// Exercise inputs crossing the near plane, full occlusion and clearing at non-power-of-two resolution.
const clean=buildMaxZ(new Float32Array(129*67).fill(1),129,67);
const dark=buildMaxZ(new Float32Array(129*67).fill(0),129,67);
const report={method:'CPU-side submissions at 1920x1080, no lighting, shadows or architecture. Six LakeEast cameras plus eight matched inspection cameras and 64 MX samples. Dynamic SSE at strength-independent rest shape. Billboard suppressed above 60 degrees. Plants beyond per-kind range use a stable density rank. Primitive draws count per visible mesh section, not per root; vertices include UV splits. Physics candidates in a 24 m world-space sphere independently checked against all trunks. Not a benchmark of rendered frames.',
    shader:sha(bytes('Game/Engine/V20Foliage.hlsl')),calibration:sha(bytes('Game/Engine/LodErrors.json')),source:sha(bytes('Game/Engine/instances.mjs')),stream:stream.hash,budgetPx:ERROR_PX,
    models:policy,roots:stream.total,fullPassChecked:0,depthVerified:0,frames:[]};
for(let j=0;j<frames.length;j++){
    const cam=frames[j],a=queue.gather(cam),s=a.stats;
    const seen=audit(a);
    const near=queue.collisionsNear(cam.eye);
    assert.deepEqual(near.map(x=>x.row),exact(cam.eye,24));
    for(const q of near)assert.equal(q.mesh,stream.batches[palette[q.row]].collision);
    if(j<6){
        assert.equal(s.offscreen,expected[j].rejectedByFrustum);
        assert.deepEqual(queue.gather(cam,clean).stats,s);
        assert(queue.gather(cam,dark).stats.visibleRoots<=s.visibleRoots);
        report.depthVerified++;
    }
    if(j<14||j%4===0||j===77){
        const all=unculled.gather(cam),brute=audit(all);
        assert.equal(all.stats.offscreen,0);
        assert.deepEqual(seen,brute);
        report.fullPassChecked++;
    }
    const base=standard.gather(cam).stats;
    assert.equal(s.visibleRoots,base.visibleRoots);
    assert.equal(s.trees,base.trees);
    assert.equal(s.inner,base.inner);
    report.frames.push({camera:cam.name,far:cam.zfar,...s,collisionCandidates:near.length,fixed:{drawCalls:base.drawCalls,triangles:base.triangles,transitions:base.transitions}});
}
assert.equal(report.frames.length,78);
// Retain the exact GL-column-major test inputs for the optional compressed GPU audit.
const cameraFile=url('Reports/BenchCameras.json');
if(process.argv.includes('--save-camera-inputs')&&!existsSync(cameraFile)) {
    const scratch=url('Reports/BenchCameras.writing');
    writeFileSync(scratch,JSON.stringify(frames,null,1),{flag:'wx'});renameSync(scratch,cameraFile);
}
if(existsSync(cameraFile)) assert.deepEqual(frames,json('Reports/BenchCameras.json'));
const out=url('Reports/Submission.json'),tmp=url('Reports/Submission.writing');
if(process.argv.includes('--refresh')){
    if(existsSync(out)){
        const base=url('../work/v20/bak/');mkdirSync(base,{recursive:true});
        copyFileSync(out,new URL('Submission.'+Date.now()+'.json',base));
    }
    writeFileSync(tmp,JSON.stringify(report,null,1));renameSync(tmp,out);
}
assert.deepEqual(report,json('Reports/Submission.json'));
console.log('QUEUE_OK',stream.total,report.frames.length,report.fullPassChecked,report.depthVerified);
console.log('REF2',report.frames[0]);
