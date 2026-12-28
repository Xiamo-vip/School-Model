/* Hanjiang V20 · engine-independent loader for Planting.json + Planting.bin.
   Only TRS and conservative group bounds are kept on the CPU. Do not realize the meshes.
   Forward +Y world up. Input viewProjection is column-major, GL clip depth -w..+w.
   Optional depth is conventional, normalized [0,1], TOP row first, cleared to 1.
   Depth must be from *current-camera opaque occluders*, not the vegetation pass.
*/
const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
export function buildMaxZ(depth,width,height) {
    if (!(width>0 && height>0 && depth.length===width*height)) throw Error('depth size');
    let levels=[{depth,width,height}];
    while (width>1||height>1) {
        const w=Math.ceil(width/2),h=Math.ceil(height/2),d=new Float32Array(w*h);
        for(let j=0;j<h;j++) for(let i=0;i<w;i++) {
            const x=2*i, y=2*j, right=Math.min(x+1,width-1), bot=Math.min(y+1,height-1);
            d[i+j*w]=Math.max(depth[x+y*width],depth[right+y*width],depth[x+bot*width],depth[right+bot*width]);
        }
        width=w;height=h;depth=d;levels.push({depth,width,height});
    }
    return levels;
}
function closed(pyramid,x0,y0,x1,y1,zmin,bias) {
    const {width,height}=pyramid[0];
    const span=Math.max((x1-x0)*width,(y1-y0)*height,1);
    const k=clamp(Math.floor(Math.log2(span)),0,pyramid.length-1);
    const level=pyramid[k];
    const x=x0*width/(2**k),y=y0*height/(2**k);
    const ax=clamp(Math.floor(x),0,level.width-1),ay=clamp(Math.floor(y),0,level.height-1);
    const bx=clamp(Math.floor(x1*width/(2**k)),0,level.width-1);
    const by=clamp(Math.floor(y1*height/(2**k)),0,level.height-1);
    for(let i=ax;i<=bx;i++) for(let j=ay;j<=by;j++) {
        if(!(zmin>level.depth[j*level.width+i]+bias)) return false;
    }
    return true;
}
// Mixed groups use a pivot-centred envelope for every mesh / tier / yaw.
// Conservative safety includes a displacement margin for strength up to 1.5.
export function prepare(manifest,binary,assets) {
    if (manifest.format!=='HanjiangRoot/1'||manifest.recordBytes!==40||binary.byteLength!==manifest.byteLength)
        throw Error('check Planting.json + Planting.bin');
    const raw=new Float32Array(binary),model=new Map(),radius=[];
    for(const a of assets) for(const p of a.prototypes) model.set(p.name,p.bounds);
    for(const b of manifest.batches) {
        let r=0;
        const names=b.microLayer?[...b.meshes,b.microLayer]:b.meshes;
        for(const n of names) {
            const box=model.get(n);if(!box)throw Error('missing '+n);
            const a=box[0],z=box[1];
            r=Math.max(r,Math.hypot(...a.map((v,j)=>Math.max(Math.abs(v),Math.abs(z[j])))));
        }
        radius[b.id]=r*1.05;
    }
    const blocks=[];let cursor=0;
    for(const [batch,x,z,off,count] of manifest.tiles) {
        if(off!==cursor||count<1) throw Error('tile stream gap');
        const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];
        const start=off/4,end=start+10*count;
        for(let j=start;j<end;j+=10) {
            const size=radius[batch]*Math.max(raw[j+7],raw[j+8],raw[j+9])+.25;
            if(!Number.isFinite(size)||size<=0) throw Error('invalid transform');
            for(let i=0;i<3;i++) {
                lo[i]=Math.min(lo[i],raw[j+i]-size);hi[i]=Math.max(hi[i],raw[j+i]+size);
            }
        }
        blocks.push({batch,x,z,lo,hi,count,off,trs:raw.subarray(start,end)});
        cursor+=40*count;
    }
    if(cursor!==binary.byteLength)throw Error('unread placements');
    return {manifest,blocks};
}
export function select(bank,m,pyramid=null,bias=.00025) {
    if(m.length!==16) throw Error('expected column-major clip matrix');
    const keep=[];let roots=0,offscreen=0,occluded=0;
    for(const block of bank.blocks) {
        let outside=63,near=false,u=1,v=1,U=0,W=0,zmin=1;
        const a=block.lo,b=block.hi;
        for(let j=0;j<8;j++) {
            const x=(j&1)?b[0]:a[0],y=(j&2)?b[1]:a[1],z=(j&4)?b[2]:a[2];
            const X=m[0]*x+m[4]*y+m[8]*z+m[12],Y=m[1]*x+m[5]*y+m[9]*z+m[13];
            const Z=m[2]*x+m[6]*y+m[10]*z+m[14],w=m[3]*x+m[7]*y+m[11]*z+m[15];
            outside&=(X<-w?1:0)|(X>w?2:0)|(Y<-w?4:0)|(Y>w?8:0)|(Z<-w?16:0)|(Z>w?32:0);
            if(w<=0.0001||Z<=-w){near=true;continue;}
            if(!pyramid)continue;
            const sx=.5+.5*X/w,sy=.5-.5*Y/w;
            u=Math.min(u,sx);U=Math.max(U,sx);v=Math.min(v,sy);W=Math.max(W,sy);zmin=Math.min(zmin,.5+.5*Z/w);
        }
        if(outside){offscreen+=block.count;continue;}
        if(pyramid&&!near&&closed(pyramid,Math.max(u,0),Math.max(v,0),Math.min(U,1),Math.min(W,1),zmin,bias)) {
            occluded+=block.count;continue;
        }
        keep.push(block);roots+=block.count;
    }
    return {keep,roots,offscreen,occluded};
}
