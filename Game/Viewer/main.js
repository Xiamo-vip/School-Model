/* Stand-alone viewer. Remote network requests are neither required nor accepted. */
'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const T = window.V20Lib, Trees = window.V20Trees;
  const state = { mode:'single', count:1024, variant:0, mixed:-1, forced:0, paused:false,
    backlit:false, weights:false, collider:false, rotate:false, wind:0.70 };
  const format = n => Number(n).toLocaleString('en-US');
  let renderer, camera, controls, scene, sun, sky, ground, field, contacts, variants, contactMaterial;
  let views={}, running=false, renderTick=0, lastUpdate=0, frameCount=0, rateStart=0, fps=null;
  let drawingHeight=0, drawingWidth=0;
  const frameSamples=[];
  const controlsLocked = flag => {
    for (const el of document.querySelectorAll('header button,footer button,#actions button,footer input,select')) el.disabled=flag;
  };
  function inform(title,detail,select=false){
    $('message').textContent=title;
    $('detail').textContent=detail;
    $('pick').hidden=!select;
    $('dialog').hidden=false;
  }
  function error(e) {
    running=false;
    controlsLocked(true);
    console.error(e);
    inform('载入未完成',e?.message || String(e),!variants);
  }
  function environment(){
    const hue=new T.Color(0xe3eadb);
    scene.background=hue;
    scene.fog=new T.FogExp2(hue,0.0009);
    // The small, sky-lit ground is a neutral inspection set, not additional asset geometry.
    const grass=new T.MeshStandardMaterial({color:0xafb97d,roughness:0.96,metalness:0});
    grass.onBeforeCompile = shader=>{
      shader.vertexShader = 'varying vec2 floorXZ;\n'+shader.vertexShader.replace(
        '#include <begin_vertex>','#include <begin_vertex>\nfloorXZ=(modelMatrix*vec4(transformed,1.)).xz;');
      shader.fragmentShader = `
        varying vec2 floorXZ;
        float floorHash(vec2 p) {
          vec3 a=fract(vec3(p.x,p.y,p.x)*vec3(.1031,.1030,.0973));
          a+=dot(a,a.yzx+33.33);
          return fract((a.x+a.y)*a.z);
        }
        float floorNoise(vec2 p) {
          vec2 grid=floor(p), f=fract(p);
          f=f*f*(3.-2.*f);
          return mix(mix(floorHash(grid),floorHash(grid+vec2(1,0)),f.x),
            mix(floorHash(grid+vec2(0,1)),floorHash(grid+1.),f.x),f.y);
        }
      `+shader.fragmentShader.replace('#include <map_fragment>',`
        vec2 p=floorXZ;
        float scalePx=length(fwidth(p));
        float broad=.38*floorNoise(.08*p)+.41*floorNoise(.25*p)+.21*floorNoise(p*1.34);
        float grain=.55*floorNoise(7.7*p)+.45*floorNoise(p*vec2(43.,16.7));
        grain=mix(grain,0.5,smoothstep(.01,.23,scalePx));
        diffuseColor.rgb=mix(vec3(.112,.158,.061),vec3(.303,.366,.159),broad)*(.71+.55*grain);
      `).replace('#include <fog_fragment>',`
        #include <fog_fragment>
        #ifdef USE_FOG
          float haze=smoothstep(30.,295.,vFogDepth);
          gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.89,.918,.858),haze);
        #endif
      `);
    };
    ground = new T.Mesh(new T.PlaneGeometry(10000,10000),grass);
    ground.rotation.x=-Math.PI/2;
    ground.position.y=-0.012;
    ground.receiveShadow = true;
    scene.add(ground);
    const skyMaterial=new T.ShaderMaterial({
      side:T.BackSide,depthWrite:false,depthTest:false,
      vertexShader:`varying vec3 skyVector;
        void main(){ skyVector=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
      fragmentShader:`varying vec3 skyVector;
        void main(){
          vec3 dir=normalize(skyVector);
          float t=pow(clamp(dir.y,0.,1.),.55);
          vec3 c=mix(vec3(.768,.823,.709),vec3(.206,.447,.645),t);
          c+=vec3(.145,.104,.058)*pow(clamp(dot(dir,normalize(vec3(-.73,.39,.47))),0.,1.),5.);
          gl_FragColor=vec4(c,1.);
          #include <colorspace_fragment>
        }`
    });
    sky=new T.Mesh(new T.SphereGeometry(1400,30,16),skyMaterial);
    sky.renderOrder=-10;
    sky.frustumCulled=false;
    scene.add(sky);
    scene.add(new T.HemisphereLight(0xe8f5ff,0xc7c28b,1.85));
    sun=new T.DirectionalLight(0xffefcc,2.95);
    sun.castShadow=true;
    sun.shadow.mapSize.set(2048,2048);
    sun.shadow.bias=-0.00022;
    sun.shadow.normalBias=0.021;
    sun.shadow.radius=2.3;
    scene.add(sun,sun.target);
    const blob=document.createElement('canvas');
    blob.width=blob.height=128;
    const ctx=blob.getContext('2d');
    const g=ctx.createRadialGradient(64,64,0,64,64,64);
    g.addColorStop(0,'rgba(255,255,255,.93)');
    g.addColorStop(.13,'rgba(255,255,255,.53)');
    g.addColorStop(.35,'rgba(255,255,255,.32)');
    g.addColorStop(.76,'rgba(255,255,255,.11)');
    g.addColorStop(1,'rgba(255,255,255,0)');
    ctx.fillStyle=g;ctx.fillRect(0,0,128,128);
    contactMaterial=new T.MeshBasicMaterial({map:new T.CanvasTexture(blob),color:0x182610,
      transparent:true,opacity:.79,depthWrite:false});
  }
  function updateLight(){
    const forest=state.mode==='forest';
    const radius=forest ? Math.max(28,field.height*4.7) : Math.max(4,field.variants[0].radius*1.54);
    const sign=state.backlit ? -1 : 1;
    const aim=forest ? controls.target : field.variants[0].center;
    sun.target.position.copy(aim);
    sun.position.set(-1.48,1.96,sign*1.19).multiplyScalar(radius).add(aim);
    Object.assign(sun.shadow.camera,{left:-radius,right:radius,top:radius,bottom:-radius,near:.1,far:radius*5.5});
    sun.shadow.camera.updateProjectionMatrix();
    sun.updateMatrixWorld();
    sun.target.updateMatrixWorld();
    sun.shadow.updateMatrices(sun);
  }
  function fit(){
    const single=state.mode==='single';
    const variant=field.variants[0];
    const tall=field.height;
    controls.minDistance=single ? 0.28 : 1.5;
    controls.maxDistance=single ? Math.min(1150,tall*96) : Math.min(1150,field.span*2.3);
    if(single) {
      // Fit the actual near silhouette rather than the larger depth-aligned box.
      // Respect UI margins, especially on compact phone viewports.
      const w=$('view').clientWidth, h=$('view').clientHeight;
      const panelSpace=$('metrics').hidden ? 0 : w-$('metrics').getBoundingClientRect().left+13;
      const padX=Math.max(panelSpace, w*0.065);
      const padY=w<600 ? Math.min(h*.21,85) : Math.max(26,h*.09);
      const tan=Math.tan(T.MathUtils.degToRad(camera.fov/2));
      const xTan=tan*camera.aspect*Math.max(.42,1-2*padX/w);
      const yTan=tan*Math.max(.48,1-2*padY/h);
      const backward=new T.Vector3(.19,.044,1).normalize();
      const right=new T.Vector3(0,1,0).cross(backward).normalize();
      const up=backward.clone().cross(right);
      const p=new T.Vector3();
      let distance=1;
      controls.target.copy(variant.center);
      for(const part of variant.parts[0]){
        const a=part.geometry.attributes.position;
        for(let i=0;i<a.count;i++){
          p.fromBufferAttribute(a,i).sub(controls.target);
          distance=Math.max(distance, p.dot(backward)+Math.max(Math.abs(p.dot(right))/xTan,Math.abs(p.dot(up))/yTan));
        }
      }
      camera.position.copy(backward).multiplyScalar(distance*1.015).add(controls.target);
    } else {
      controls.target.set(0,tall*.52,0);
      camera.position.set(tall*.84,tall*2.43,tall*4.2);
    }
    controls.update();
    updateLight();
    field.dirty=true;
  }
  function setup(){
    const canvas=$('view');
    renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance',alpha:false});
    renderer.outputColorSpace=T.SRGBColorSpace;
    renderer.toneMapping=T.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.05;
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=T.PCFSoftShadowMap;
    renderer.info.autoReset=false;
    renderer.debug.onShaderError=(gl,program,vertex,fragment)=>{
      const info=gl.getShaderInfoLog(vertex)+'\n'+gl.getShaderInfoLog(fragment)+'\n'+gl.getProgramInfoLog(program);
      throw new Error('WebGL 着色器编译错误：'+info.trim());
    };
    canvas.addEventListener('webglcontextlost',e=>{
      e.preventDefault();running=false;
      inform('WebGL 图形上下文已中断','等待图形设备恢复，或刷新页面。');
    });
    canvas.addEventListener('webglcontextrestored',()=>{
      if(variants){$('dialog').hidden=true;field.dirty=true;start();}
    });
    scene=new T.Scene();
    camera=new T.PerspectiveCamera(42,1,.06,1900);
    controls=new T.OrbitControls(camera,canvas);
    controls.enableDamping=true;
    controls.dampingFactor=0.11;
    controls.autoRotateSpeed=.64;
    controls.maxPolarAngle=Math.PI*.499;
    controls.minPolarAngle=Math.PI*.13;
    controls.screenSpacePanning=true;
    controls.addEventListener('change',()=>{
      if (camera.position.y<.07) camera.position.y=.07;
    });
    environment();
    for(let k=0;k<5;k++){
      const row=$('rows').insertRow();
      row.insertCell().textContent='L'+k;
      row.insertCell();row.insertCell();
      row.title=k===4?'八视角替身':'第 '+k+' 级几何体';
    }
    new ResizeObserver(()=>resize()).observe(canvas.parentElement);
    resize();
  }
  function resize(){
    const w=$('view').parentElement.clientWidth, h=$('view').parentElement.clientHeight;
    if(!w||!h) return;
    // Cap fill rate; SSE always uses the true physical drawing buffer.
    renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.7,Math.sqrt(3200000/(w*h))));
    renderer.setSize(w,h,false);
    drawingHeight=renderer.domElement.height; drawingWidth=renderer.domElement.width;
    camera.aspect=w/h;
    camera.updateProjectionMatrix();
    if(field){
      field.dirty=true;
      if(w<980 || h<430){ $('metrics').hidden=true; annotate(); }
    }
  }
  function annotate(){
    const single=state.mode==='single', selected=field.variants[0], dim=selected.dim;
    lastUpdate=0;
    document.body.dataset.view=state.mode;
    $('specimen').textContent=single ? selected.label : `${format(field.count)} 株`;
    $('species').textContent=single ? selected.latin : field.variants.length>1 ? 'Mixed stand' : selected.label;
    $('size').textContent=single ? `树高 ${dim.y.toFixed(2)} m　冠幅 ${Math.max(dim.x,dim.z).toFixed(2)} m` :
      `${field.variants.length} 款变体　自动 LOD`;
    $('bounds').hidden=!single;
    $('bounds').disabled=!selected.stats[5].batches;
    $('count').hidden=single;
    $('level').hidden=!single;
    for (const b of document.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed',b.dataset.mode===state.mode);
    for (const b of document.querySelectorAll('[data-count]')) b.setAttribute('aria-pressed',+b.dataset.count===state.count);
    for (const b of document.querySelectorAll('[data-lod]')) b.setAttribute('aria-pressed',+b.dataset.lod===state.forced);
    for (const [name,on] of Object.entries({sun:state.backlit, bounds:state.collider,weights:state.weights,
      auto:state.rotate,pause:state.paused,panel:!$('metrics').hidden})) $(name).setAttribute('aria-pressed',on);
    $('pause').textContent=state.paused?'恢复风动':'暂停风动';
    $('legend').hidden=!state.weights;
    $('wind').value=state.wind*100;
    $('strength').textContent=Math.round(state.wind*100)+'%';
  }
  function fill(){
    if(field) field.destroy();
    if(contacts) {scene.remove(contacts);contacts.geometry.dispose();contacts.dispose();}
    const single=state.mode==='single';
    const selection=single?state.variant:state.mixed;
    const selected=selection<0 ? variants : [variants[selection]];
    field=new Trees.Field(scene,selected,single?1:state.count);
    contacts=new T.InstancedMesh(new T.PlaneGeometry(1,1).rotateX(-Math.PI/2),contactMaterial,field.count);
    const m=new T.Matrix4();
    for(let i=0;i<field.count;i++){
      const p=field.populate[i], d=selected[p.type].dim;
      const r=Math.max(d.x,d.z)*p.scale*(single ? .88 : 1.24);
      contacts.setMatrixAt(i,m.makeScale(r,1,r).setPosition(p.x,-.006,p.z));
    }
    contacts.instanceMatrix.needsUpdate=true;
    scene.add(contacts);
    scene.fog.density=single ? .00072 : 1.22/Math.max(112,field.span*.64);
    $('model').replaceChildren();
    if(!single) $('model').add(new Option('混合林',-1));
    variants.forEach((v,i)=>$('model').add(new Option(v.label,i)));
    $('model').value=selection;
    annotate();
    fit();
    rateStart=0;fps=null;frameCount=0;frameSamples.length=0;
    $('fps').textContent='— FPS';
  }
  function report(stats){
    $('visible').textContent=format(stats.visible)+' / '+format(field.count);
    $('transitions').textContent=format(stats.transitions);
    $('tris').textContent=format(stats.treeTris);
    $('calls').textContent=stats.treeCalls+' / '+stats.drawCalls;
    $('shadowCalls').textContent=stats.shadowCalls;
    $('resolution').textContent=`WEBGL 2  ·  ${drawingWidth} × ${drawingHeight}`;
    for(let i=0;i<5;i++) {
      const row=$('rows').rows[i];
      row.dataset.live=stats.levels[i]?'1':'0';
      row.cells[1].textContent=format(stats.levels[i]);
      row.cells[2].textContent=format(stats.triangles[i]);
      if(field.variants.length===1) {
        const props=field.variants[0].stats[i];
        row.title=`单株 ${format(props.vertices)} 顶点 / ${format(props.tris)} 三角面 / ${props.batches} 批次`;
      } else row.title='混合变体，含过渡双级';
    }
  }
  function render(now){
    if(!running)return;
    try{
      if(rateStart && now>renderTick && document.visibilityState==='visible'){
        frameSamples.push(now-renderTick);
        if (frameSamples.length>120) frameSamples.shift();
      }
      const dt=Math.min(.1,Math.max(0,(now-renderTick)/1000));
      renderTick=now;
      if(!state.paused) Trees.uniforms.uTreeTime.value+=dt;
      controls.update(dt);
      if(state.mode==='forest') updateLight();
      sky.position.copy(camera.position);
      const batch=field.update(camera,drawingHeight,state.mode==='single'?state.forced:-1,state.collider,sun.shadow.getFrustum());
      renderer.info.reset();
      let shadows=0;
      // This callback runs after the shadow pass, before any main scene draw.
      sky.onBeforeRender=()=>{shadows=renderer.info.render.calls;};
      renderer.render(scene,camera);
      if (!rateStart) {rateStart=now;frameCount=0;} else frameCount++;
      if(now-rateStart>=800) {
        fps=frameCount*1000/(now-rateStart);
        $('fps').textContent=fps.toFixed(1)+' FPS';
        frameCount=0;rateStart=now;
      }
      views={...batch,drawCalls:renderer.info.render.calls, shadowCalls:shadows,
        totalTris:renderer.info.render.triangles, totalLines:renderer.info.render.lines,
        fps, mode:state.mode,count:field.count, windTime:Trees.uniforms.uTreeTime.value,
        wind:state.wind, paused:state.paused, forced:state.mode==='single'?state.forced:-1,
        viewport:[drawingWidth,drawingHeight], firstVariant:field.variants[0].name, materialPrograms:renderer.info.programs.length, gpuTextures:renderer.info.memory.textures};
      if(!lastUpdate||now-lastUpdate>125) { report(views);lastUpdate=now; }
      requestAnimationFrame(render);
    }catch(e){error(e);}
  }
  function start(){
    running=true;
    renderTick=performance.now();
    requestAnimationFrame(render);
  }
  function level(n){
    if(state.mode!=='single') return;
    state.forced=n;field.dirty=true;annotate();
  }
  function saveProfile(){
    const images=new Map();
    const geometry=new Map();
    for(const v of variants) for(const row of v.parts) for(const p of row){
      for(const key of ['map','normalMap','aoMap','roughnessMap','metalnessMap']){
        const t=p.mat[key];
        if(!t?.image) continue;
        const id=t.source.uuid+':'+t.colorSpace;
        if(!images.has(id)){
          const {width,height}=t.image;
          let w=width,h=height,bytes=4*w*h;
          if(t.generateMipmaps) while(w>1||h>1){
            w=Math.max(1,w>>1);h=Math.max(1,h>>1);
            bytes+=4*w*h;
          }
          images.set(id,{name:t.name,width,height,colorSpace:t.colorSpace||'linear',rgba8Bytes:bytes});
        }
      }
      const {attributes,index}=p.geometry;
      for(const attr of [...Object.values(attributes),index]){
        if(!attr || attr.isInstancedBufferAttribute) continue;
        const ar=attr.array;
        geometry.set(ar.buffer,ar.buffer.byteLength);
      }
    }
    const durations=frameSamples.slice().sort((a,b)=>a-b);
    const pct=p=>durations.length ? durations[Math.ceil(p*durations.length)-1] : null;
    const snapshot={
      schema:'V20.TreeViewer.1', timestamp:new Date().toISOString(),
      units:'m', sseHeightPx:Trees.thresholds, transitionMargin:0.12,
      camera:{eye:camera.position.toArray(),target:controls.target.toArray(),verticalFov:camera.fov},
      frame:window.V20Stats,
      controls:{...state, count:field.count, forced:views.forced},
      recentRAF:{frames:durations.length, medianMs:pct(.5), p95Ms:pct(.95)},
      textures:Array.from(images.values()),
      textureEstimateBytes:[...images.values()].reduce((n,t)=>n+t.rgba8Bytes,0),
      geometryTypedBuffersBytes:[...geometry.values()].reduce((x,y)=>x+y,0),
      notes:[
        'treeTris / treeCalls: visible tree base pass, including double submissions during dither.',
        'totalTris / drawCalls: renderer counters incl. shadows, ground, contact patches, sky and debug.',
        'Texture estimate assumes one RGBA8 mip chain per unique image source and color space. Excludes shadow, driver and framebuffer allocations.',
        'RAF timing is measured on the foreground page, not GPU timing.'
      ]
    };
    const link=document.createElement('a');
    link.href=URL.createObjectURL(new Blob([JSON.stringify(snapshot,null,2)],{type:'application/json'}));
    link.download='V20-'+state.mode+'-'+field.count+'-'+Date.now()+'.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),5000);
  }
  function bind(){
    $('save').onclick=saveProfile;
    const setMode = name=>{if(state.mode!==name){state.mode=name;fill();}};
    for (const b of document.querySelectorAll('[data-mode]')) b.onclick=()=>setMode(b.dataset.mode);
    for (const b of document.querySelectorAll('[data-count]')) b.onclick=()=>{state.count=+b.dataset.count;fill();};
    for (const b of document.querySelectorAll('[data-lod]')) b.onclick=()=>level(+b.dataset.lod);
    $('model').onchange=()=>{
      state[state.mode==='single'?'variant':'mixed']=+$('model').value;
      fill();
    };
    $('wind').oninput=()=>{
      Trees.uniforms.uTreeWind.value=state.wind=+$('wind').value/100;
      annotate();
    };
    $('fit').onclick=fit;
    $('auto').onclick=()=>{controls.autoRotate=state.rotate=!state.rotate;annotate();};
    $('pause').onclick=()=>{state.paused=!state.paused;annotate();};
    $('bounds').onclick=()=>{state.collider=!state.collider;field.dirty=true;annotate();};
    $('sun').onclick=()=>{state.backlit=!state.backlit;updateLight();field.dirty=true;annotate();};
    $('weights').onclick=()=>{state.weights=!state.weights;Trees.uniforms.uTreeDebug.value=state.weights?1:0;annotate();};
    $('panel').onclick=()=>{$('metrics').hidden=!$('metrics').hidden;annotate();};
    $('metrics').hidden=window.innerWidth<980 || window.innerHeight<560;
    document.addEventListener('visibilitychange',()=>{rateStart=0; frameCount=0;frameSamples.length=0;renderTick=performance.now();});
    window.addEventListener('keydown',e=>{
      if(!running || e.altKey || e.metaKey || e.ctrlKey || e.repeat || /^(SELECT|INPUT)$/.test(e.target.tagName)) return;
      const k=e.key.toLowerCase();
      if(k===' '&&e.target.tagName==='BUTTON')return;
      const action={f:'fit',r:'auto',c:'bounds',v:'weights',i:'panel',b:'sun',' ':'pause'}[k];
      if(action){ e.preventDefault();$(action).click(); }
      else if(/^[0-4]$/.test(k)) level(+k);
      else if(k==='a') level(-1);
    });
  }
  async function load(data){
    inform('正在解析树木','材质、风动与细节层级');
    const manager=new T.LoadingManager();
    manager.setURLModifier(url=>{
      if(/^(blob:|data:)/i.test(url))return url;
      throw new Error('请选择贴图内嵌的 Trees.glb。');
    });
    const gltf=await new T.GLTFLoader(manager).parseAsync(data,'');
    const parsed=Trees.parse(gltf.scenes.find(scene=>scene.name==='AssetLibrary') || gltf.scene);
    variants=parsed;
    state.variant=Math.max(0,variants.findIndex(v=>v.name==='Tree_Camphor_A'));
    bind();
    controlsLocked(false);
    $('dialog').hidden=true;
    fill();
    start();
  }
  async function main(){
    controlsLocked(true);
    setup();
    $('file').addEventListener('change',async e=>{
      const file=e.target.files[0]; if(!file)return;
      e.target.value='';
      try {await load(await file.arrayBuffer());} catch(ex) { error(ex); }
    });
    if (location.protocol==='file:') {
      inform('打开树木资产','选择上一级 Game 文件夹内的 Trees.glb。\n所有材质和模型仅在本机读取。',true);
      return;
    }
    const response=await fetch('../Trees.glb',{cache:'no-cache'});
    if(!response.ok) throw new Error('未找到 Game/Trees.glb，请手动选择。');
    await load(await response.arrayBuffer());
  }
  // Read-only counters for reproducible profiling and automated checks.
  Object.defineProperty(window,'V20Stats',{get:()=>({
    ...views, running, levels:views.levels?.slice(), triangles:views.triangles?.slice(),
    variants:variants?.map(v=>({name:v.name,levels:v.stats.map(s=>({...s}))})) || []
  })});
  main().catch(error);
})();
