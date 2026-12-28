/* Hanjiang V20. API-independent CPU reference for the complete planted campus.
   Prepare once; feed the current GL column-major view-projection (clip depth -1..1).
   Each output draw references stable 40-byte rows, never a realized forest.
   Arrays are reused on the next call. Consume before calling gather() again.
   No dependencies, no network, no rendering side effects.
*/
import {select} from './stream.mjs';
export const HEIGHT_CUTS=Object.freeze([550,230,84,27]);
export const ERROR_PX=Object.freeze([7,4.2,3.6,1.55]);
export function fitCuts(errors,budget=ERROR_PX) {
    if(!errors)return [...HEIGHT_CUTS];
    if(errors.length!==4||budget.length!==4)throw Error('Expected four adjacent transitions');
    const out=[];
    for(let j=0;j<4;j++){
        if(!(errors[j]>0&&budget[j]>0&&Number.isFinite(errors[j]+budget[j])))throw Error('Invalid silhouette error or tolerance');
        out.push(Math.min(HEIGHT_CUTS[j],j===0?Infinity:.77*out[j-1],budget[j]/(1.12*errors[j])));
    }
    return out;
}
// Returns fine,coarse and fraction to draw with fine geometry. Equal IDs -> submit once.
export function levels(px,cuts,allowImpostor=true,out=[0,0,1]){
    const n=!allowImpostor&&cuts.length===4?3:cuts.length;
    for(let j=0;j<n;j++) {
        const t=px/cuts[j];
        if(t<=.88)continue;
        out[0]=j;
        if(t>=1.12){out[1]=j;out[2]=1;return out;}
        const a=(t-.88)/.24;
        out[1]=j+1;out[2]=a*a*(3.-2.*a);
        return out;
    }
    out[0]=n;out[1]=n;out[2]=1;return out;
}
// A fixed root rank for distance thinning; unrelated to time, camera yaw or tile iteration order.
function rank(x) {
    x=Math.imul(x^(x>>>16),0x7feb352d);
    x=Math.imul(x^(x>>>15),0x846ca68b);
    return ((x^(x>>>16))>>>0)/4294967296;
}
function planes(m){
    const p=new Float64Array(24);
    for(let j=0;j<6;j++){
        const s=(j&1)?-1:1,u=j>>1;
        for(let i=0;i<4;i++)p[4*j+i]=m[4*i+3]+s*m[4*i+u];
        const r=Math.hypot(p[4*j],p[4*j+1],p[4*j+2]);
        if(!(r>1e-10))throw Error('Expected finite perspective near/far');
        for(let i=0;i<4;i++)p[4*j+i]/=r;
    }
    return p;
}
function visible(p,x,y,z,r) {
    for(let i=0;i<24;i+=4)if(p[i]*x+p[i+1]*y+p[i+2]*z+p[i+3]<-r)return false;
    return true;
}
function maxima(box){
    let sq=0;
    for(let j=0;j<3;j++)sq+=Math.max(box[0][j]**2,box[1][j]**2);
    return Math.sqrt(sq);
}
const DIST={lawn:[40,79],flower:[51,92],tussock:[56,105],fern:[54,105],shrub:[100,189],
    azalea:[104,190],waterside:[110,240],weave:[98,200]};
// Prefixes are fine-pass coverage factors. A negative value marks the complementary pass:
// abs(value) goes to V20LodClip(...,abs(value), value>=0). Never interpolate between records.
function add(bucket,row,coverage){
    const i=bucket.count++;
    if(i===bucket.ids.length) {
        const n=i*2,U=new Uint32Array(n),F=new Float32Array(n);
        U.set(bucket.ids);F.set(bucket.clip);bucket.ids=U;bucket.clip=F;
    }
    bucket.ids[i]=row;bucket.clip[i]=coverage;
}
export function createQueue(bank,catalog,metric=null,options={}){
    const models=new Map(),buckets=new Map();
    if(metric && metric.format!=='HJ20-SSE/1')throw Error('LodErrors.json format');
    for(const lib of catalog)for(const a of lib.prototypes){
        if(a.name.startsWith('Tree_')&&metric&&!Object.values(metric.input_sha256).includes(lib.sha256))throw Error('Mismatched tree library and error table');
        models.set(a.name,a);
    }
    function get(name) {
        const a=models.get(name);
        if(!a)throw Error('Unknown asset '+name);
        if(!buckets.has(name))buckets.set(name,{name,triangles:a.triangles,vertices:a.render_vertices,sections:a.draw_sections,
            count:0,ids:new Uint32Array(64),clip:new Float32Array(64)});
        return buckets.get(name);
    }
    const batches=bank.manifest.batches.map(b=>{
        const first=b.meshes[0],tree=!!b.collision,shrub=first.startsWith('Shrub_');
        const all=b.meshes.map(get),micro=b.microLayer?get(b.microLayer):null;
        let radius=0;
        for(const a of micro?[...all,micro]:all)radius=Math.max(radius,maxima(models.get(a.name).bounds));
        const bbox=models.get(first).bounds,h=bbox[1][1]-bbox[0][1];
        const label=first.replace(/_LOD0$/,'');
        const errors=tree&&metric?metric.errors[label]:null;
        if(tree&&(all.length!==5||(metric&&!errors)))throw Error('Missing tree LOD data '+label);
        const cuts=tree?fitCuts(errors,options.budget):all.length===1?[]:[shrub?46:27];
        if(cuts.length!==all.length-1)throw Error('Unexpected non-tree levels '+first);
        const range=b.kind==='weave'&&!shrub?[32,74]:(DIST[b.kind]||(shrub?[86,163]:[53,108]));
        return {tree,all,cuts,micro,range,h,r:radius*1.05,proxy:b.collision,kind:b.kind};
    });
    const levelsTemp=[0,0,0];
    function gather(camera,depth=null){
        const {viewProjection:m,eye,fovY,height}=camera;
        if(m?.length!==16||!m.every(Number.isFinite)||!(fovY>0&&fovY<Math.PI&&height>0&&Number.isFinite(height))
          ||eye?.length!==3||!eye.every(Number.isFinite))throw Error('Invalid camera');
        const p=planes(m),f=height/(2*Math.tan(fovY*.5));
        const blocks=select(bank,m,depth);
        for(const b of buckets.values())b.count=0;
        const rootsByLOD=[0,0,0,0,0];
        let frustum=0,thinned=0,visibleRoots=0,trees=0,transitions=0,inner=0;
        for(const block of blocks.keep){
            const a=batches[block.batch],t=block.trs,first=block.off/40;
            for(let i=0,o=0;i<block.count;i++,o+=10){
                const x=t[o],y=t[o+1],z=t[o+2],row=first+i;
                const dx=x-eye[0],dy=y-eye[1],dz=z-eye[2],d2=dx*dx+dy*dy+dz*dz;
                const maxScale=Math.max(t[o+7],t[o+8],t[o+9]);
                if(!visible(p,x,y,z,a.r*maxScale+.25)){frustum++;continue;}
                if(!a.tree) {
                    const d=a.range[0]+rank(row)*(a.range[1]-a.range[0]);
                    if(d2>d*d){thinned++;continue;}
                }
                const zf=m[3]*x+m[7]*y+m[11]*z+m[15];
                // The upper bound uses the largest scale, including wide-crown non-uniform TRS.
                const px=a.h*maxScale*f/Math.max(.01,zf);
                const billboard=camera.impostors!==false && dy*dy<.75*d2;
                const L=levels(px,a.cuts,billboard,levelsTemp),mix=L[2];
                if(mix>0)add(a.all[L[0]],row,mix);
                if(L[0]!==L[1]&&mix<1.){
                    // Only emit two rows if both have non-zero coverage.
                    add(a.all[L[1]],row,mix===0?1:-mix);
                    if(mix>0)transitions++;
                }
                if(a.tree){trees++;rootsByLOD[mix>=.5?L[0]:L[1]]++;}
                if(a.micro){
                    const limit=17+rank(row^0x4532abef)*20;
                    if(d2<limit*limit){inner++;add(a.micro,row,1);}
                }
                visibleRoots++;
            }
        }
        const draws=[];let triangles=0,vertices=0,drawCalls=0,submissions=0;
        for(const b of buckets.values())if(b.count){
            draws.push(b);drawCalls+=b.sections;triangles+=b.count*b.triangles;vertices+=b.count*b.vertices;submissions+=b.count;
        }
        const stats={roots:bank.manifest.total,offscreen:blocks.offscreen,occluded:blocks.occluded,frustum,thinned,
            visibleRoots,trees,rootsByLOD,transitions,inner,submissions,drawCalls,triangles,vertices};
        if(stats.roots!==blocks.offscreen+blocks.occluded+frustum+thinned+visibleRoots||submissions!==visibleRoots+transitions+inner)
            throw Error('Lost or duplicated roots');
        return {draws,stats};
    }
    // Physics broad phase uses a query radius around the foot, independent of the eye or view direction.
    // Choose the query radius to include player reach, maximum trunk radius and one movement step.
    function collisionsNear(point,metres=24){
        if(point.length!==3||!point.every(Number.isFinite)||!Number.isFinite(metres)||metres<0)throw Error('Collision query');
        const v=[];
        for(const block of bank.blocks){
            const a=batches[block.batch];
            if(!a.proxy)continue;
            let reject=false;
            for(let j=0;j<3;j++)if(point[j]+metres<block.lo[j]||point[j]-metres>block.hi[j]){reject=true;break;}
            if(reject)continue;
            const t=block.trs;
            for(let i=0,o=0;i<block.count;i++,o+=10) {
                const d2=(t[o]-point[0])**2+(t[o+1]-point[1])**2+(t[o+2]-point[2])**2;
                if(d2<=metres*metres)v.push({mesh:a.proxy,row:block.off/40+i});
            }
        }
        return v;
    }
    return {gather,collisionsNear};
}
