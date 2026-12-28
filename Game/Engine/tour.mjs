import {createPlantPass} from './plant_gpu.mjs';
const $=id=>document.getElementById(id),canvas=$('view'),UI=$('interface'),labels=[
 '湖东草坪','樱枝与湖面','樱下草径','林下花境','湖岸林带','湖区鸟瞰','拓展场下口',
 '坡脚蕨丛','上坡石阶','配电房外','慢行道','树穴与地被','外围行道树','山麓林缘'];
const fmt=n=>n.toLocaleString('zh-CN'),two=i=>String(i).padStart(2,'0');
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const keys=new Set(),controls=$('camera');
let g,pass,sky,eye,cam=0,yaw,pitch,fovY,far,stations,active=false,failed=false,request=0;
let last=0,time=0,frames=0,origin=0,wind=!reduce,sun=true,drag,notice=0,lastShadow=0;
function info(s){$('message').textContent=s;$('message').classList.add('on');clearTimeout(notice);notice=setTimeout(()=>$('message').classList.remove('on'),1400);}
function sync() {
  $('sun').setAttribute('aria-pressed',String(sun));$('wind').setAttribute('aria-pressed',String(wind));
  $('stats').setAttribute('aria-pressed',String(!$('panel').hidden));
}
function refresh(){if(active&&!request&&!document.hidden)request=requestAnimationFrame(draw);}
function jump(i){
    cam=(i+labels.length)%labels.length;const a=stations[cam],m=a.viewProjection;
    eye=[...a.eye];pitch=Math.asin(Math.max(-1,Math.min(1,m[7])));yaw=Math.atan2(m[3],-m[11]);
    fovY=a.fovY;far=Math.max(280,a.zfar);
    // Advance past foreground twigs at the inspection cameras. The benchmark
    // and the paired Blender comparisons retain the measured camera poses.
    if(a.name==='Walk'){position(0,2.35,.86);pitch=-.32;fovY=.778;}
    if(a.name==='Stair'){position(0,2.65,1.35);pitch=-.276;fovY=.695;}
    if(a.name==='Well'){position(0,-.43,.13);pitch=-.044;fovY=.548;}
    $('number').textContent=two(cam+1);$('title').textContent=labels[cam];controls.value=String(cam);
    lastShadow=0;refresh();
}
function pose(){
    const cp=Math.cos(pitch),sp=Math.sin(pitch),cy=Math.cos(yaw),sy=Math.sin(yaw);
    const r=[cy,0,sy],u=[-sy*sp,cp,cy*sp],f=[sy*cp,sp,-cy*cp];
    const p=1/Math.tan(fovY*.5),q=p*canvas.height/canvas.width;
    const near=.042,A=(far+near)/(far-near),B=-2*far*near/(far-near);
    const m=[];
    for(const v of [r,u,f])v.push(-v[0]*eye[0]-v[1]*eye[1]-v[2]*eye[2]);
    for(let i=0;i<4;i++)m.push(r[i]*q,u[i]*p,f[i]*A+(i===3?B:0),f[i]);
    return {eye,viewProjection:m,height:canvas.height,fovY,r,u,f,q,p};
}
function skyPass(){
    const v=`#version 300 es
    out vec2 c;
    void main(){c=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);gl_Position=vec4(c,1.,1.);}`;
    const f=`#version 300 es
    precision highp float;
    in vec2 c;
    uniform mat3 dir;
    out vec4 color;
    float r(vec2 u){
      vec3 p=fract(vec3(u.xyx)*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);
    }
    float noise(vec2 a){
      vec2 w=fract(a);w=w*w*(3.-2.*w);vec2 i=floor(a);
      return mix(mix(r(i),r(i+vec2(1.,0.)),w.x),mix(r(i+vec2(0.,1.)),r(i+1.),w.x),w.y);
    }
    void main(){
      vec3 d=normalize(dir*vec3(c,1.));float t=max(0.,d.y);
      vec3 sky=mix(vec3(.820,.876,.894),vec3(.284,.558,.801),pow(t,.58));
      vec2 uv=d.xz/max(t+.08,.055)*1.47+vec2(-2.,1.);
      float mist=noise(uv)*.52+noise(uv*2.12)*.28+noise(uv*4.3)*.13+noise(uv*9.14)*.07;
      float w=smoothstep(.47,.75,mist)*smoothstep(.02,.38,t);
      sky=mix(sky,vec3(.98,.974,.94),w*.84);
      float warm=pow(max(0.,dot(d,normalize(vec3(-.45,.83,.35)))),7.);
      color=vec4(mix(sky,vec3(1.,.953,.85),warm*.47),1.);
    }`;
    const p=g.createProgram();
    for(const [t,s]of [[g.VERTEX_SHADER,v],[g.FRAGMENT_SHADER,f]]){
        const o=g.createShader(t);g.shaderSource(o,s);g.compileShader(o);g.attachShader(p,o);g.deleteShader(o);
    }
    g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));
    const loc=g.getUniformLocation(p,'dir');
    return a=>{
      g.disable(g.DEPTH_TEST);g.disable(g.CULL_FACE);g.depthMask(true);
      g.viewport(0,0,canvas.width,canvas.height);g.clearDepth(1);g.clear(g.DEPTH_BUFFER_BIT);
      g.useProgram(p);
      const R=a.r,U=a.u,F=a.f;
      g.uniformMatrix3fv(loc,false,[R[0]/a.q,R[1]/a.q,R[2]/a.q,U[0]/a.p,U[1]/a.p,U[2]/a.p,F[0],F[1],F[2]]);
      g.drawArrays(g.TRIANGLES,0,3);g.useProgram(null);
    };
}
function position(dx,dz,dy=0){
    eye[0]+=dx*Math.cos(yaw)+dz*Math.sin(yaw)*Math.cos(pitch);
    eye[1]+=dy+dz*Math.sin(pitch);
    eye[2]+=dx*Math.sin(yaw)-dz*Math.cos(yaw)*Math.cos(pitch);
}
function resize(){
    const px=Math.min(window.devicePixelRatio||1,1.5,1920/innerWidth,1080/innerHeight);
    const w=Math.max(2,Math.round(innerWidth*px)),h=Math.max(2,Math.round(innerHeight*px));
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
    $('hint').textContent=innerWidth>760?'拖动环视　滚轮进退　W A S D 移动　Q E 升降　H 隐藏':'拖动环视，双指缩放，点「机位」切换';
    refresh();
}
function panel(f,now) {
    if(f.shadow?.refresh)lastShadow=f.shadow.triangles;
    if(!origin||now-origin>3000){origin=now;frames=0;}
    frames++;
    if(now-origin>750){
       $('speed').textContent=(frames*1000/(now-origin)).toFixed(1)+' FPS';frames=0;origin=now;
    }
    if(!wind&&!keys.size&&!drag){$('speed').textContent='静止';origin=0;}
    if($('panel').hidden)return;
    $('size').textContent=canvas.width+' × '+canvas.height;
    $('visible').textContent=fmt(f.stats.visibleRoots)+' / '+fmt(f.stats.roots);
    $('trees').textContent=fmt(f.stats.trees)+' / '+fmt(f.stats.transitions);
    $('tris').textContent=fmt(f.triangles);$('calls').textContent=fmt(f.calls);
    $('sprites').textContent=fmt(f.views)+' / '+(f.views?'1':'0');
    $('base').textContent=fmt(f.groundTriangles);$('shadow').textContent=sun?fmt(lastShadow):'关闭';
}
function draw(now){
    request=0;
    if(!active||document.hidden)return;
    try{
      const dt=last?Math.min(.09,(now-last)*.001):0;last=now;
      const step=(keys.has('ShiftLeft')||keys.has('ShiftRight')?13:3.4)*dt;
      const dir=(r,l)=>Number(keys.has(r))-Number(keys.has(l));
      position(step*dir('KeyD','KeyA'),step*dir('KeyW','KeyS'),step*dir('KeyE','KeyQ'));
      if(wind)time+=dt;
      const c=pose();sky(c);
      const f=pass.draw(c,time,{terrain:true,shadows:sun,wind:wind?.7:0,clear:false,shadowHz:5});
      panel(f,now);
      if(!UI.dataset.ready){
        const err=g.getError();
        if(err!==g.NO_ERROR)throw Error('WebGL: '+err);
        $('load').hidden=true;UI.hidden=false;UI.dataset.ready='yes';
      }
      if(wind||keys.size)refresh();
    }catch(e){fail(e);}
}
function fail(e){
    if(failed)return;failed=true;active=false;console.error(e);
    $('load').hidden=false;UI.hidden=true;$('retry').hidden=false;
    $('state').textContent='此模式需要显卡加速';
    $('stage').textContent='请使用启用硬件加速的新版 Edge 或 Chrome，或用 Blender 打开 Campus.blend。'+String(e.message||e).slice(0,150);
}
function activate(id){
    switch(id){
      case 'wind':wind=!wind;info(wind?'风动已开启':'风动已关闭');break;
      case 'sun':sun=!sun;info(sun?'局部树影已开启':'局部树影已关闭');break;
      case 'stats':$('panel').hidden=!$('panel').hidden;break;
      case 'reset':jump(cam);info('回到原位');break;
      case 'prev':jump(cam-1);break;
      case 'next':jump(cam+1);break;
      case 'full':if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>info('浏览器未开启全屏'));break;
    }
    sync();refresh();
}
function events(){
    controls.onchange=()=>{jump(Number(controls.value));controls.blur();};
    for(const id of ['wind','sun','stats','full','prev','next','reset'])$(id).onclick=()=>{activate(id);$(id).blur();};
    const motion=new Set(['KeyW','KeyA','KeyS','KeyD','KeyQ','KeyE','ShiftLeft','ShiftRight']);
    addEventListener('keydown',e=>{
       if(!active||e.metaKey||e.altKey||e.ctrlKey||e.target===controls)return;
       if(motion.has(e.code)){e.preventDefault();keys.add(e.code);refresh();return;}
       if(e.repeat)return;
       if(e.code==='KeyH'){UI.hidden=!UI.hidden;return;}
       if(e.key==='Escape'){UI.hidden=false;$('panel').hidden=true;sync();return;}
       if(e.target.tagName==='BUTTON'&&(e.code==='Space'||e.code==='Enter'))return;
       const map={ArrowLeft:'prev',ArrowRight:'next',Space:'wind',KeyI:'stats',KeyF:'full',KeyR:'reset'};
       if(map[e.code]){e.preventDefault();activate(map[e.code]);}
       if(/^[1-9]$/.test(e.key))jump(Number(e.key)-1);
    });
    addEventListener('keyup',e=>{keys.delete(e.code);refresh();});
    const touch=new Map();
    function distance(){const [a,b]=touch.values();return Math.hypot(a.x-b.x,a.y-b.y);}
    canvas.onpointerdown=e=>{
        canvas.focus();canvas.setPointerCapture(e.pointerId);
        drag=true;touch.set(e.pointerId,{x:e.clientX,y:e.clientY});
    };
    canvas.onpointermove=e=>{
        const a=touch.get(e.pointerId);if(!a)return;
        if(touch.size===2){
            const d=distance();touch.set(e.pointerId,{x:e.clientX,y:e.clientY});
            if(d>1)fovY=Math.max(.44,Math.min(1.45,fovY*d/Math.max(distance(),1)));
        }else{
            yaw-=(e.clientX-a.x)*.003;pitch=Math.max(-1.505,Math.min(1.505,pitch+(e.clientY-a.y)*.003));
            a.x=e.clientX;a.y=e.clientY;
        }
        refresh();
    };
    canvas.onpointercancel=canvas.onpointerup=canvas.onlostpointercapture=e=>{touch.delete(e.pointerId);drag=!!touch.size;refresh();};
    canvas.onwheel=e=>{e.preventDefault();position(0,-Math.max(-2,Math.min(2,e.deltaY*.008)));refresh();};
    addEventListener('resize',resize);
    addEventListener('blur',()=>{keys.clear();drag=false;touch.clear();});
    document.addEventListener('visibilitychange',()=>{last=0;origin=0;refresh();});
    addEventListener('pagehide',e=>{if(!e.persisted){active=false;pass.dispose();}});
}
$('retry').onclick=()=>location.reload();
async function main(){
    for(let i=0;i<labels.length;i++)controls.add(new Option(two(i+1)+'　'+labels[i],i));
    g=canvas.getContext('webgl2',{alpha:false,antialias:true,powerPreference:'high-performance',preserveDrawingBuffer:true});
    if(!g||!g.getExtension('EXT_texture_compression_bptc')||!g.getExtension('EXT_texture_compression_rgtc'))throw Error('WebGL 2 / BC7 / BC5');
    canvas.onwebglcontextlost=e=>{e.preventDefault();fail(Error('WebGL context lost'));};
    resize();sync();sky=skyPass();
    stations=await (await fetch('/Reports/BenchCameras.json')).json();
    let counter=0;
    pass=await createPlantPass(g,{terrain:'site',shadowSize:2048,onProgress:key=>{
       const count=++counter;
       $('stage').textContent=count<24?'正在载入分级纹理　'+count+' / 23':count<26?'正在载入树木与林下植物':'正在准备校区底景';
       $('progress').style.width=Math.round(95*count/26)+'%';
    }});
    events();active=true;jump(0);
}
main().catch(fail);
