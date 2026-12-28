/* Local, read-only viewer. The model and libraries are never fetched from a CDN. */
'use strict';
(() => {
  const T=window.V20Lib, L=window.LakeRuntime;
  const $=id=>document.getElementById(id), all=selector=>document.querySelectorAll(selector);
  const fmt=n=>n.toLocaleString('en-US');
  const mobile=matchMedia('(pointer:coarse)').matches;
  const state={camera:'Ref2',mode:mobile?'eco':'balanced',paused:matchMedia('(prefers-reduced-motion: reduce)').matches,
    wind:.75,warm:false,enabled:{tree:true,shrub:true,meadow:true,sward:true}};
  let renderer,scene,sun,ambient,sky,camera,controls,field;
  let running=false,loaded=false,dirty=true,forceShadow=true,serial=0,request=0;
  let stamp=0,deadline=0,lastShadow=0,rateStart=0,frames=0,rate=null,reported=0;
  let shadowPass,lastPass,stats;
  const aim=new T.Vector3(),sunDir=new T.Vector3();
  const setLock=on=>all('header button,footer button,footer input,footer select').forEach(b=>b.disabled=on);
  function dialog(title,detail,choose=false,waiting=true) {
    $('dialog').hidden=false;
    $('message').textContent=title;$('detail').textContent=detail;
    $('choose').hidden=!choose;$('progress').hidden=!waiting;
  }
  function error(e) {
    console.error(e);
    running=false;cancelAnimationFrame(request);
    setLock(true);document.body.classList.remove('clean','ready');
    $('metrics').hidden=true;
    dialog('载入未完成',e?.message||String(e),!!renderer&&!loaded,false);
  }
  function environment() {
    scene=new T.Scene();
    scene.background=new T.Color(0xdfe8df);
    scene.fog=new T.FogExp2(scene.background,.0045);
    // A two-triangle, view-aligned background. No fake geometry or buildings.
    const backdrop=new T.ShaderMaterial({
      uniforms:{sunDir:{value:sunDir},sunset:{value:0}},
      depthTest:false,depthWrite:false,
      vertexShader:`
        varying vec3 skyRay;
        void main() {
          vec3 v=vec3(position.x/projectionMatrix[0][0],(position.y+projectionMatrix[2][1])/projectionMatrix[1][1],-1.);
          skyRay=transpose(mat3(viewMatrix))*v;
          gl_Position=vec4(position.xy,1.,1.);
        }`,
      fragmentShader:`
        varying vec3 skyRay; uniform vec3 sunDir; uniform float sunset;
        void main() {
          vec3 dir=normalize(skyRay);
          float elev=pow(clamp(dir.y,0.,1.),.5);
          vec3 high=mix(vec3(.18,.407,.634),vec3(.37,.47,.535),sunset);
          vec3 low=mix(vec3(.803,.865,.795),vec3(.925,.743,.554),sunset);
          vec3 color=mix(low,high,elev);
          color=mix(color,vec3(.476,.569,.511),smoothstep(0.,.98,-dir.y)*.75);
          color+=vec3(.32,.225,.118)*pow(max(dot(dir,sunDir),0.),7.);
          gl_FragColor=vec4(color,1.);
          #include <colorspace_fragment>
        }`
    });
    sky=new T.Mesh(new T.PlaneGeometry(2,2),backdrop);
    sky.frustumCulled=false;sky.renderOrder=-10000;
    sky.onBeforeRender=()=>{
      // The first main-view draw follows the shadow pass in Three.js r180.
      shadowPass={calls:renderer.info.render.calls,triangles:renderer.info.render.triangles};
    };
    ambient=new T.HemisphereLight(0xe4f3ff,0xcebf96,1.86);
    sun=new T.DirectionalLight(0xfff0d6,3.06);
    sun.castShadow=true;
    Object.assign(sun.shadow.camera,{left:-39,right:39,top:39,bottom:-39,near:.5,far:175});
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.bias=-.000115;
    sun.shadow.normalBias=.013;
    scene.add(sky,ambient,sun,sun.target);
    lighting();
  }
  function lighting(){
    const warm=state.warm;
    sunDir.set(...(warm?[.83,.73,-.58]:[.66,1.26,-.72])).normalize();
    sun.target.position.set(0,1,0);
    sun.position.copy(sunDir).multiplyScalar(87).add(sun.target.position);
    sun.color.setHex(warm?0xffc38b:0xfff6e8);
    sun.intensity=warm?3.52:3.16;
    ambient.intensity=warm?1.77:2.09;
    sky.material.uniforms.sunset.value=warm?1:0;
    scene.background.setHex(warm?0xf2dfcd:0xdfe8df);
    scene.fog.color.copy(scene.background);
    dirty=forceShadow=true;
  }
  function quality(){
    const mode=L.modes[state.mode];
    if(sun.shadow.mapSize.x!==mode.shadow){
      if(sun.shadow.map){sun.shadow.map.dispose();sun.shadow.map=null;}
      sun.shadow.mapSize.set(mode.shadow,mode.shadow);
    }
    sun.shadow.normalBias=state.mode==='eco'?.025:state.mode==='fine'?.009:.013;
    dirty=forceShadow=true;
    resize();
    resetRate();
  }
  function resize() {
    if(!renderer)return;
    const w=$('stage').clientWidth,h=$('stage').clientHeight;
    if(!w||!h)return;
    const mode=L.modes[state.mode];
    renderer.setPixelRatio(Math.min(devicePixelRatio||1,mode.dpr,Math.sqrt(mode.px/(w*h))));
    renderer.setSize(w,h,false);
    if(camera){
      const source=field.cameras[state.camera];
      camera.aspect=w/h;
      // Keep the embedded vertical lens on desktop. Reveal additional vertical
      // space in portrait mode instead of squeezing the original image.
      const factor=state.camera==='Overview'?source.aspect:1.25;
      const tan=Math.tan(T.MathUtils.degToRad(source.fov/2))*Math.max(1,factor/camera.aspect);
      camera.fov=Math.min(108,T.MathUtils.radToDeg(2*Math.atan(tan)));
      // The embedded Overview crops the base at y_NDC = -1.121. Offset the
      // principal point only, preserving the original camera transform.
      if(state.camera==='Overview')camera.setViewOffset(w,h,0,h*.12/Math.max(1,factor/camera.aspect),w,h);
      camera.updateProjectionMatrix();
    }
    dirty=true;
  }
  function view(name) {
    controls?.dispose();
    const source=field.cameras[name];
    state.camera=name;
    camera=source.clone(false);
    source.getWorldDirection(aim);
    aim.multiplyScalar(L.defaults[name]).add(source.position);
    controls=new T.OrbitControls(camera,$('canvas'));
    controls.target.copy(aim);
    controls.enableDamping=true;controls.dampingFactor=.15;
    controls.rotateSpeed=.65;controls.zoomSpeed=.92;controls.panSpeed=.76;
    controls.minDistance=.16;controls.maxDistance=128;
    controls.minPolarAngle=.035;controls.maxPolarAngle=Math.PI*.73;
    controls.maxTargetRadius=48;
    controls.addEventListener('change',()=>{
      if(camera.position.y<.057)camera.position.y=.057;
      dirty=true;
    });
    controls.update();resize();
    all('[data-camera]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.camera===name));
    dirty=forceShadow=true;
    resetRate();
  }
  function setup() {
    if (!T?.GLTFLoader||!T.OrbitControls)throw new Error('请保留同级 Viewer 文件夹及其中的 three-r180.js。');
    const canvas=$('canvas');
    renderer=new T.WebGLRenderer({canvas,antialias:!mobile,alpha:false,powerPreference:'high-performance'});
    renderer.outputColorSpace=T.SRGBColorSpace;
    renderer.toneMapping=T.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.02;
    renderer.shadowMap.enabled=true;renderer.shadowMap.autoUpdate=false;
    renderer.shadowMap.type=T.PCFSoftShadowMap;
    renderer.info.autoReset=false;
    renderer.debug.onShaderError=(gl,p,v,f)=>{
      const log=gl.getShaderInfoLog(v)+'\n'+gl.getShaderInfoLog(f)+'\n'+gl.getProgramInfoLog(p);
      throw new Error('WebGL 着色器编译失败：'+log.trim());
    };
    canvas.addEventListener('webglcontextlost',e=>{
      e.preventDefault();running=false;cancelAnimationFrame(request);setLock(true);
      document.body.classList.remove('clean');
      dialog('图形设备已中断','等待设备恢复，或刷新后再试。',false,false);
    });
    canvas.addEventListener('webglcontextrestored',()=>{
      if(loaded){$('dialog').hidden=true;setLock(false);dirty=forceShadow=true;start();}
    });
    environment();quality();
    new ResizeObserver(resize).observe($('stage'));
  }
  function report(){
    const x=stats;
    $('resolution').textContent='WebGL 2   '+x.width+' × '+x.height+'   '+x.camera+(x.shiftY?' · 构图微调':'');
    $('roots').textContent=fmt(field.totals.roots);
    $('sward').textContent=fmt(field.totals.counts.sward);
    $('visible').textContent=fmt(x.visible)+' / '+fmt(field.totals.instances);
    $('batches').textContent=fmt(x.batches)+' / '+fmt(field.totals.groups);
    $('triangles').textContent=fmt(x.vegetationTris);
    $('mainCalls').textContent=fmt(x.mainCalls);
    $('shadowCalls').textContent=x.shadowCalls?fmt(x.shadowCalls):'沿用';
    $('totalTris').textContent=fmt(x.totalTris);
  }
  function resetRate() {
    rateStart=frames=reported=deadline=0;rate=null;
    $('rate').textContent=(state.paused||!state.wind)?'静止':'— FPS';
  }
  function frame(t) {
    if(!running || document.hidden)return;
    try {
      const mode=L.modes[state.mode];
      const animating=!state.paused && state.wind>0;
      if(t+.7<deadline&&!dirty){request=requestAnimationFrame(frame);return;}
      const elapsed=Math.max(0,Math.min(.1,(t-stamp)*.001));
      stamp=t;
      controls.update(elapsed);
      if(!animating&&!dirty){request=requestAnimationFrame(frame);return;}
      deadline=Math.max(t-4,deadline)+1000/mode.hz;
      if(animating)L.uniforms.lakeTime.value+=elapsed;
      L.uniforms.lakeStrength.value=state.wind;
      field.update(camera,state.enabled,state.mode);
      scene.fog.density=.155/Math.max(26,camera.position.length()+4);
      const refresh=forceShadow||t-lastShadow>=1000/mode.shadowHz-.7;
      renderer.shadowMap.needsUpdate=refresh;
      if(refresh)lastShadow=t;
      sky.position.copy(camera.position);
      renderer.info.reset();shadowPass=null;
      renderer.render(scene,camera);
      if(!shadowPass)throw new Error('绘制计数器未初始化。');
      if(shadowPass.calls)lastPass=shadowPass;
      const r=renderer.info.render;
      if(!rateStart){rateStart=t;frames=0;}
      else if(animating){
        frames++;
        if(t-rateStart>720){
          rate=frames*1000/(t-rateStart);rateStart=t;frames=0;
          $('rate').textContent=rate.toFixed(1)+' FPS';
        }
      }
      stats={frame:++serial, camera:state.camera,eye:camera.position.toArray(),target:controls.target.toArray(),
        rotation:camera.quaternion.toArray(),shiftY:(camera.view?.offsetY||0)/$('stage').clientHeight,yfov:T.MathUtils.degToRad(camera.fov),near:camera.near,far:camera.far,
        width:$('canvas').width,height:$('canvas').height,
        mode:state.mode,wind:state.wind,windTime:L.uniforms.lakeTime.value,paused:state.paused,warm:state.warm,
        enabled:{...state.enabled},...field.stats,mainCalls:r.calls-shadowPass.calls,mainTris:r.triangles-shadowPass.triangles,
        shadowCalls:shadowPass.calls,shadowTris:shadowPass.triangles,lastShadowPass:lastPass,shadowRefreshed:refresh,
        totalCalls:r.calls,totalTris:r.triangles,fps:rate,gpuTextures:renderer.info.memory.textures};
      if(dirty||!reported||t-reported>380){report();reported=t;}
      dirty=forceShadow=false;
      request=requestAnimationFrame(frame);
    }catch(e){error(e);}
  }
  function start(){
    cancelAnimationFrame(request);
    running=true;stamp=performance.now();resetRate();dirty=true;
    request=requestAnimationFrame(frame);
  }
  function syncUI() {
    for(const b of all('[data-layer]')){
      const key=b.dataset.layer;
      b.setAttribute('aria-pressed',state.enabled[key]);
      b.querySelector('use').setAttribute('href',state.enabled[key]?'#eye':'#eye-off');
      b.querySelector('em').textContent=fmt(field.totals.counts[key]);
    }
    $('strength').value=state.wind*100;$('windValue').textContent=Math.round(state.wind*100)+'%';
    $('quality').value=state.mode;
    $('light').setAttribute('aria-pressed',state.warm);
    $('light').querySelector('span').textContent=state.warm?'斜阳':'日照';
    $('freeze').setAttribute('aria-pressed',state.paused);
    $('freeze').querySelector('use').setAttribute('href',state.paused?'#play':'#pause');
    $('freeze').title=state.paused?'恢复风动（空格）':'暂停风动（空格）';
    $('freeze').setAttribute('aria-label',$('freeze').title);
    $('panel').setAttribute('aria-expanded',!$('metrics').hidden);
  }
  function exportFrame(){
    if(!stats)return;
    const raw={schema:'Hanjiang.V20.Lake/1',timestamp:new Date().toISOString(),...window.LakeStats,
      note:'The main pass includes terrain and two sky triangles. Shadow-map cache hits have zero shadow calls. Counts refer to frustum submissions, not occlusion.'};
    const file=new Blob([JSON.stringify(raw,null,2)],{type:'application/json'});
    const link=document.createElement('a');
    link.href=URL.createObjectURL(file);link.download='LakeEast-'+state.camera+'-'+Date.now()+'.json';
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
  }
  function bind() {
    all('[data-camera]').forEach(b=>b.onclick=()=>view(b.dataset.camera));
    all('[data-layer]').forEach(b=>b.onclick=()=>{
      const key=b.dataset.layer;
      state.enabled[key]=!state.enabled[key];dirty=forceShadow=true;syncUI();resetRate();
    });
    $('export').onclick=exportFrame;
    $('strength').oninput=()=>{
      state.wind=+$('strength').value/100;dirty=forceShadow=true;syncUI();resetRate();
    };
    $('freeze').onclick=()=>{state.paused=!state.paused;dirty=forceShadow=true;syncUI();resetRate();};
    $('light').onclick=()=>{state.warm=!state.warm;lighting();syncUI();};
    $('quality').onchange=()=>{state.mode=$('quality').value;quality();};
    $('panel').onclick=()=>{$('metrics').hidden=!$('metrics').hidden;syncUI();};
    $('closePanel').onclick=()=>{$('metrics').hidden=true;syncUI();};
    $('clean').onclick=()=>{document.body.classList.toggle('clean');resize();};
    $('canvas').ondblclick=()=>{
      if(document.body.classList.contains('clean'))$('clean').click();else view(state.camera);
    };
    document.addEventListener('visibilitychange',()=>{
      cancelAnimationFrame(request);
      if(!document.hidden&&running)start();
    });
    document.addEventListener('keydown',e=>{
      if(!running || e.ctrlKey||e.altKey||e.metaKey||e.repeat)return;
      const key=e.key.toLowerCase();
      if(key==='escape') {
        document.body.classList.remove('clean');$('metrics').hidden=true;syncUI();resize();return;
      }
      if(/^(INPUT|SELECT)$/.test(e.target.tagName))return;
      if(key===' '&&e.target.tagName==='BUTTON')return;
      const action={i:'panel',h:'clean',b:'light',' ':'freeze'}[key];
      if(action){e.preventDefault();$(action).click();return;}
      if(/^[1-6]$/.test(key))view(L.byView[+key-1]);
      if(key==='f')view(state.camera);
    });
    syncUI();
  }
  async function load(data) {
    dialog('正在打开湖东草地','解析植被实例、地形与材质');
    const manager=new T.LoadingManager();
    manager.setURLModifier(url=>{
      if(/^(blob:|data:)/i.test(url))return url;
      throw new Error('请使用贴图内嵌的 LakeEast.glb。');
    });
    let missing=false;
    manager.onError=()=>{missing=true;};
    const gltf=await new T.GLTFLoader(manager).parseAsync(data,'');
    if(missing)throw new Error('贴图解析未完成，请重新选择完整文件。');
    field=new L.Field(gltf);
    scene.add(field.root);
    loaded=true;
    view('Ref2');bind();setLock(false);start();
    $('dialog').hidden=true;
    document.body.classList.add('ready');
  }
  async function boot() {
    setLock(true);
    if(!T?.WebGLRenderer)throw new Error('请保留相邻的 Viewer 文件夹。');
    setup();
    $('choose').onclick=()=>$('file').click();
    $('file').onchange=async e=>{
      const file=e.target.files[0];e.target.value='';if(!file)return;
      try{await load(await file.arrayBuffer());}catch(ex){error(ex);}
    };
    if(location.protocol==='file:') {
      dialog('打开湖东草地','选择上一级 Game 文件夹内的 LakeEast.glb。\n地形、花草与材质只在本机读取。',true,false);
      return;
    }
    const res=await fetch('../LakeEast.glb',{cache:'no-store'});
    if(!res.ok)throw new Error('未找到 Game/LakeEast.glb，请手动选择。');
    await load(await res.arrayBuffer());
  }
  Object.defineProperty(window,'LakeStats',{get:()=>structuredClone({
    running,model:field?.totals,...stats
  })});
  boot().catch(error);
})();
