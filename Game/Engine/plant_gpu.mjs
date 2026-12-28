/* V20 | Direct WebGL 2 reference: plant-only main pass, optional LakeEast terrain.
   Run on a dedicated WebGL 2 context. No website, dependency, framework or automatic loop.
   All plant vertices come from the shipped GLBs. The embedded PNGs are not decompressed.
   Supply a camera like Reports/BenchCameras.json. This module owns GL state until dispose().
*/
import {uploadDDS} from '../TexturesDX/dds.mjs';
import {prepare} from './stream.mjs';
import {createQueue} from './instances.mjs';
import {bodyVS,bodyFS} from './gpu-shaders.mjs';
import {createSite} from './context.mjs';
import {createSun,castFS} from './sun.mjs';

async function disk(name){
    const u=new URL('../'+name,import.meta.url);
    const r=await fetch(u,{cache:'no-store'});
    if(!r.ok)throw Error(name+' '+r.status);
    return r.arrayBuffer();
}
const text=bytes=>JSON.parse(new TextDecoder().decode(bytes));
const check=(v,tag)=>{if(!v)throw Error('V20 GPU: '+tag);};
const colors=['texBC','texN','texORM','atlasBC','atlasN','atlasORM','views'];
const slots={POSITION:0,NORMAL:1,TEXCOORD_0:2,TANGENT:3,_WIND:4,COLOR_0:5};
function program(g,kind,sun=false,cast=false) {
    const p=g.createProgram();
    for(const [type,source]of [[g.VERTEX_SHADER,bodyVS(kind)],[g.FRAGMENT_SHADER,cast?castFS(kind):bodyFS(kind,sun)]]){
        const s=g.createShader(type);g.shaderSource(s,source);g.compileShader(s);
        check(g.getShaderParameter(s,g.COMPILE_STATUS),kind+': '+g.getShaderInfoLog(s));
        g.attachShader(p,s);g.deleteShader(s);
    }
    g.linkProgram(p);check(g.getProgramParameter(p,g.LINK_STATUS),kind+': '+g.getProgramInfoLog(p));
    g.useProgram(p);
    const u=key=>g.getUniformLocation(p,key);
    colors.forEach((s,i)=>g.uniform1i(u(s),i));
    return {p,kind,vp:u('vp'),eye:u('eye'),t:u('lakeTime'),strength:u('lakeStrength'),
            base:u('base'),factors:u('factors'),mist:u('mist')};
}
export async function createPlantPass(g,{read=disk,terrain=false,calibrated=true,shadowSize=0,onProgress=()=>{}}={}){
    check(g&&g.drawElementsInstanced,'WebGL 2 needed');
    const j=async name=>text(await read(name+'.json'));
    const root='TexturesDX/',mapping=await j(root+'Bindings');
    const names=['Trees','Hills','Understory'];
    const catalog=await Promise.all(names.map(j));
    const [manifest,raw,lv]=await Promise.all([j('Planting'),read('Planting.bin'),read(root+'LeafLayer.bin')]);
    check(mapping.format==='HJ20-DDS/1'&&lv.byteLength===mapping.layers.bytes,'Bindings mismatch');
    const trs=new Float32Array(raw);
    const q=createQueue(prepare(manifest,raw,catalog),catalog,calibrated?await j('Engine/LodErrors'):null);
    const programs=new Map(),textures=new Map(),models=new Map(),buffers=[],vaos=[],ground=[];
    const metric={roots:manifest.total,drawables:0,geometry:0,cellBytes:0,ddsBytes:0,arrays:0,slots:0,staticBuffers:0};
    let disposed=false,site=null,cache=null;
    const castPrograms=new Map(),sun=shadowSize?createSun(g,shadowSize):null;
    function release(){
        if(disposed)return;
        g.bindVertexArray(null);g.bindBuffer(g.ARRAY_BUFFER,null);g.useProgram(null);
        if(site)site.dispose();if(sun)sun.dispose();
        for(const a of castPrograms.values())g.deleteProgram(a.p);
        for(const a of textures.values())g.deleteTexture(a.texture);
        for(const a of programs.values())g.deleteProgram(a.p);
        for(const b of buffers)g.deleteBuffer(b);
        for(const v of vaos)g.deleteVertexArray(v);
        models.clear();textures.clear();programs.clear();disposed=true;
    }
    const buffer=()=>{const b=g.createBuffer();buffers.push(b);return b;};
    function vao(){const v=g.createVertexArray();vaos.push(v);g.bindVertexArray(v);return v;}
    function fixed(a,target=g.ARRAY_BUFFER){
        const b=buffer();g.bindBuffer(target,b);g.bufferData(target,a,g.STATIC_DRAW);metric.staticBuffers++;
    }
    function attr(i,n,type=g.FLOAT,norm=false,stride=0,start=0){
        g.enableVertexAttribArray(i);g.vertexAttribPointer(i,n,type,norm,stride,start);
    }
    function group(name) {return {name,sections:[],vbo:buffer(),temp:new Float32Array(48)};}
    const far=group('Shared views');
    function instanceLink(b){
        g.bindBuffer(g.ARRAY_BUFFER,b.vbo);
        for(let i=0;i<3;i++){attr(i+7,4,g.FLOAT,false,48,i*16);g.vertexAttribDivisor(i+7,1);}
    }
    function loadLib(lib,data,land=false) {
        const m=mapping.libraries[lib],h=new DataView(data),n=h.getUint32(12,true);
        check(h.getUint32(0,true)===0x46546c67&&h.getUint32(8,true)===data.byteLength,'GLB '+lib);
        const doc=text(new Uint8Array(data,20,n)),ofs=n+28;
        function slice(i){
            const ac=doc.accessors[i],view=doc.bufferViews[ac.bufferView];
            const k={VEC2:2,VEC3:3,VEC4:4,SCALAR:1}[ac.type],type=ac.componentType;
            const size=({5121:1,5123:2,5125:4,5126:4}[type])*k*ac.count;
            check(!view.byteStride&&size<=view.byteLength,'stream '+i);
            const bytes=new Uint8Array(data,ofs+(view.byteOffset||0)+(ac.byteOffset||0),size);
            return {bytes,k,ac,type};
        }
        for(const obj of doc.meshes){
            const name=obj.name;
            if(land!==name.startsWith('Ground_')||name.endsWith('_Collision'))continue;
            const bill=name.endsWith('_Impostor');
            const b=bill?far:group(name);
            if(land){
                ground.push(b);
                b.temp.set([...doc.extras.rootInGameMetres,1,0,0,0,1,1,1,1,0]);
                g.bindBuffer(g.ARRAY_BUFFER,b.vbo);g.bufferData(g.ARRAY_BUFFER,b.temp.subarray(0,12),g.STATIC_DRAW);
            }else if(!bill)models.set(name,b);
            for(let i=0;i<obj.primitives.length;i++){
                const prim=obj.primitives[i],mat=doc.materials[prim.material],prop=m.materials[prim.material];
                check((prim.mode??4)===4,'triangles '+name);
                const mode=bill?'BILL':prop.mode==='blade'?'CROWN':land?(prop.mode==='factor'?'UNTEXTURED':'TERRAIN'):
                      name.startsWith('Tree_')?'SOLID':'HERB';
                if(bill) {
                    const pos=slice(prim.attributes.POSITION).ac;
                    check(prop.mode==='view'&&pos.count===4&&pos.min[1]===0,'billboard '+name);
                    models.set(name,{bill:true,w:pos.max[0]-pos.min[0],h:pos.max[1],base:prop.base});
                    if(far.sections.length)continue;
                }
                if(!programs.has(mode))programs.set(mode,program(g,mode,!!sun));
                if(sun&&!land&&!bill&&!castPrograms.has(mode))castPrograms.set(mode,program(g,mode,false,true));
                const v=vao(),pbr=mat.pbrMetallicRoughness;
                for(const [att,slot]of Object.entries(slots))if(att in prim.attributes){
                    const s=slice(prim.attributes[att]);
                    if(bill&&att==='POSITION'){
                        const a=new Float32Array(s.bytes.slice().buffer);
                        for(let j=0;j<4;j++){a[3*j]=Math.sign(a[3*j])*.5;a[3*j+1]=a[3*j+1]>0?1:0;}
                        fixed(a);
                    }else fixed(s.bytes);
                    metric.geometry+=s.bytes.byteLength;
                    attr(slot,s.k,s.type,!!s.ac.normalized);
                }
                if(prop.mode==='blade'){
                    const a=m.layers[name][i];
                    check(a.count===doc.accessors[prim.attributes.POSITION].count,'missing leaf layer '+name);
                    fixed(new Uint8Array(lv,a.byteOffset,a.count));attr(6,1,g.UNSIGNED_BYTE);metric.cellBytes+=a.count;
                }
                instanceLink(b);
                const ind=slice(prim.indices);fixed(ind.bytes,g.ELEMENT_ARRAY_BUFFER);metric.geometry+=ind.bytes.byteLength;
                const backlight=mode==='CROWN'?1:mode==='HERB'||prop.color==='PalmLeaf_BC7'?.65:0;
                b.sections.push({v,mode,p:programs.get(mode),prop,count:ind.ac.count,format:ind.type,
                                 base:(pbr.baseColorFactor||[1,1,1]).slice(0,3),
                                 factors:[mat.normalTexture?.scale??1,mat.occlusionTexture?.strength??1,pbr.roughnessFactor??1,backlight],
                                 cull:!mat.doubleSided&&!bill});
                metric.slots++;
            }
        }
        g.bindVertexArray(null);
    }
    function bind(slot,key){
        const d=textures.get(key);g.activeTexture(g.TEXTURE0+slot);g.bindTexture(d.target,d.texture);
    }
    function resize(b,n){if(b.temp.length<12*n)b.temp=new Float32Array(12*Math.max(n,2*b.temp.length/12));}
    function fill(b,start,batch,sprite=null){
        const record=b.temp;
        for(let i=0;i<batch.count;i++){
            const row=batch.ids[i]*10,k=(start+i)*12;
            record[k]=trs[row];record[k+1]=trs[row+1];record[k+2]=trs[row+2];record[k+3]=batch.clip[i];
            record[k+4]=trs[row+3];record[k+5]=trs[row+4];record[k+6]=trs[row+5];record[k+7]=trs[row+6];
            record[k+8]=trs[row+7]*(sprite?sprite.w:1);record[k+9]=trs[row+8]*(sprite?sprite.h:1);
            record[k+10]=trs[row+9];record[k+11]=sprite?sprite.base:0;
        }
    }
    function send(b,n){
        g.bindBuffer(g.ARRAY_BUFFER,b.vbo);g.bufferData(g.ARRAY_BUFFER,b.temp.subarray(0,n*12),g.STREAM_DRAW);
    }
    function shadows(view,t,wind){
        const frame=q.gather(view),now=view.eye;
        let calls=0,triangles=0;
        bind(3,'Leaf_BC7');
        for(const p of castPrograms.values()){
            g.useProgram(p.p);g.uniformMatrix4fv(p.vp,false,view.viewProjection);g.uniform1f(p.t,t);
            g.uniform3fv(p.eye,view.eye);g.uniform1f(p.strength,wind);
        }
        for(const batch of frame.draws){
            if(batch.name.startsWith('Meadow_')&&!/^Meadow_(Acorus|Miscanthus|Iris|Nephrolepis|Salvia)/.test(batch.name))continue;
            const b=models.get(batch.name.replace(/^(Tree_.*)_LOD0$/,'$1_LOD1'));
            if(b.bill)continue;
            resize(b,batch.count);fill(b,0,batch);let n=0;
            for(let i=0;i<batch.count;i++){
                const k=i*12,alpha=b.temp[k+3];
                if(alpha>=0?alpha<.5:alpha<=-.5)continue;
                if(batch.name.startsWith('Meadow_')&&(b.temp[k]-now[0])**2+(b.temp[k+2]-now[2])**2>17*17)continue;
                if(n!==i)b.temp.copyWithin(n*12,k,k+12);
                n++;
            }
            if(!n)continue;
            send(b,n);
            for(const d of b.sections){
                g.useProgram(castPrograms.get(d.mode).p);
                g.bindVertexArray(d.v);g.drawElementsInstanced(g.TRIANGLES,d.count,d.format,0,n);
                calls++;triangles+=n*d.count/3;
            }
        }
        g.bindVertexArray(null);g.useProgram(null);
        cache=null;
        return {calls,triangles};
    }
    function draw(camera,time,options={}){
        if(disposed)throw Error('Pass released');
        const sunInfo=sun?.update(camera,time,options.wind??.75,shadows,options.shadows!==false,options.shadowHz??6);
        const start=performance.now();
        const unchanged=!!cache&&!options.depth&&options.cache!==false&&
          cache.height===camera.height&&cache.fovY===camera.fovY&&cache.impostors===camera.impostors&&
          camera.eye.every((x,i)=>x===cache.eye[i])&&camera.viewProjection.every((x,i)=>x===cache.matrix[i]);
        const frame=unchanged?cache.frame:q.gather(camera,options.depth||null),now=performance.now();
        if(!unchanged)cache=options.depth||options.cache===false?null:{eye:[...camera.eye],matrix:[...camera.viewProjection],
           height:camera.height,fovY:camera.fovY,impostors:camera.impostors,frame};
        let last=null,bound=null,triangles=0,calls=0,views=0,viewSets=0,groundCalls=0,groundTriangles=0;
        const strength=options.wind??.75;
        check(Number.isFinite(time)&&strength>=0&&strength<=1.5,'wind/time');
        const viewport=options.viewport||[0,0,g.drawingBufferWidth,g.drawingBufferHeight];
        g.viewport(...viewport);g.enable(g.DEPTH_TEST);g.depthFunc(g.LEQUAL);g.depthMask(true);
        g.disable(g.BLEND);g.disable(g.SCISSOR_TEST);g.frontFace(g.CCW);g.cullFace(g.BACK);
        if(options.clear!==false){
            g.clearColor(.803,.847,.861,1);g.clearDepth(1);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
        }
        if(site&&options.terrain!==false){
            const step=site.draw(camera);groundCalls+=step.calls;groundTriangles+=step.triangles;
        }
        g.vertexAttrib4f(5,1.,1.,1.,1.);g.vertexAttrib4f(3,1.,0.,0.,1.);
        bind(3,'Leaf_BC7');bind(4,'Leaf_BC5');bind(5,'Leaf_ORMT');bind(6,'View_BC7');
        for(const p of programs.values()){
            g.useProgram(p.p);if(sun)sun.bind(p.p);g.uniformMatrix4fv(p.vp,false,camera.viewProjection);g.uniform3fv(p.eye,camera.eye);
            g.uniform1f(p.t,time);g.uniform1f(p.strength,strength);g.uniform1f(p.mist,options.mist??.0038);
        }
        function render(b,n,land=false){
            for(const d of b.sections){
                if(last!==d.p){g.useProgram(d.p.p);last=d.p;}
                if(d.prop.mode==='surface'&&bound!==d.prop.color){
                    bind(0,d.prop.color);bind(1,d.prop.normal);bind(2,d.prop.packed);bound=d.prop.color;
                }
                g.uniform3fv(d.p.base,d.base);g.uniform4fv(d.p.factors,d.factors);
                if(d.cull)g.enable(g.CULL_FACE);else g.disable(g.CULL_FACE);
                g.bindVertexArray(d.v);
                g.drawElementsInstanced(g.TRIANGLES,d.count,d.format,0,n);
                if(land){groundCalls++;groundTriangles+=d.count*n/3;}else{calls++;triangles+=n*d.count/3;}
            }
        }
        if(terrain&&options.terrain!==false)for(const b of ground)render(b,1,true);
        for(const batch of frame.draws)if(models.get(batch.name).bill)views+=batch.count;
        resize(far,views);
        let written=0;
        for(const batch of frame.draws){
            const b=models.get(batch.name);
            if(b.bill){if(!unchanged)fill(far,written,batch,b);written+=batch.count;viewSets++;continue;}
            if(!unchanged){resize(b,batch.count);fill(b,0,batch);send(b,batch.count);}render(b,batch.count);
        }
        if(views){if(!unchanged)send(far,views);render(far,views);}
        g.bindVertexArray(null);g.useProgram(null);g.bindBuffer(g.ARRAY_BUFFER,null);g.activeTexture(g.TEXTURE0);
        const expected=frame.stats;
        check(views===written&&triangles===expected.triangles&&calls===expected.drawCalls-Math.max(0,viewSets-1),'draw counts');
        return {stats:expected,calls,triangles,views,viewSets,groundCalls,groundTriangles,cached:unchanged,shadow:sunInfo,streamed:unchanged?0:expected.submissions*48,
                gatherMs:now-start,mainSubmitMs:performance.now()-now};
    }
    try {
        const need=new Set(['View_BC7',...mapping.leafArrays]);
        for(const name of names){
            const a=mapping.libraries[name];
            check(a.sha256===catalog[names.indexOf(name)].sha256,'library version');
            for(const slot of a.materials)if(slot.mode==='surface')for(const key of ['color','normal','packed'])need.add(slot[key]);
        }
        if(terrain==='site')need.add('Sward_BC7');
        else if(terrain)for(const key of ['Sward_BC7','Sward_BC5','Sward_ORM'])need.add(key);
        for(const f of need){
            const t=uploadDDS(g,await read(root+f+'.dds'),true);
            textures.set(f,t);metric.ddsBytes+=t.payload;if(t.layers>1)metric.arrays++;
            onProgress(f);
        }
        const af=g.getExtension('EXT_texture_filter_anisotropic');
        if(af){
            const k=Math.min(4,g.getParameter(af.MAX_TEXTURE_MAX_ANISOTROPY_EXT));
            for(const f of mapping.leafArrays){
                const u=textures.get(f);
                g.bindTexture(u.target,u.texture);
                g.texParameterf(u.target,af.TEXTURE_MAX_ANISOTROPY_EXT,k);
                g.bindTexture(u.target,null);
            }
        }
        for(const name of names){loadLib(name,await read(name+'.glb'));onProgress(name);}
        if(terrain==='site'){
            site=createSite(g,await read('Site.glb'),textures.get('Sward_BC7'),sun);
            metric.contextBytes=site.bytes;metric.contextCells=site.cells;
        }else if(terrain)loadLib('LakeEast',await read('LakeEast.glb'),true);
        metric.drawables=models.size;
        check(models.size===217&&g.getError()===g.NO_ERROR,'GL initialization');
        return {draw,metric,collisionsNear:q.collisionsNear,referenceDepth:site?.referenceDepth,dispose:release};
    } catch(e) {release();throw e;}
}
