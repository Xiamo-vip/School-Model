async probe=>{
  'use strict';
  const {createPlantPass}=await import('/Engine/plant_gpu.mjs');
  const canvas=document.createElement('canvas');canvas.width=1920;canvas.height=1080;
  document.body.style.margin='0';document.body.append(canvas);
  const g=canvas.getContext('webgl2',{preserveDrawingBuffer:true,alpha:false,antialias:true,powerPreference:'high-performance'});
  if(!g)throw Error('WebGL2');
  const gpu=g.getParameter(g.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL);
  if(/warp|swiftshader|software|llvmpipe/i.test(gpu))throw Error('Hardware GPU required');
  let calls=0,indices=0,instances=0;
  const draw=g.drawElementsInstanced.bind(g);
  g.drawElementsInstanced=(primitive,n,t,o,count)=>{
     if(primitive!==g.TRIANGLES||n%3||count<1)throw Error('Empty or invalid draw');
     calls++;indices+=count*n;instances+=count;
     draw(primitive,n,t,o,count);
  };
  const source=await (await fetch('/input.json')).json();
  const expect=(await (await fetch('/reference.json')).json()).frames;
  const pass=await createPlantPass(g,{terrain:'site',shadowSize:2048,onProgress:k=>{if(!k.includes('_'))console.log(k);}});
  const sample=new Uint8Array(4);
  function tick(j,t,land=false,wind=.75,cache=false){
    const cam=source[j];calls=indices=instances=0;
    const a=performance.now();
    const f=pass.draw(cam,t,{terrain:land,wind,cache,shadows:land,shadowHz:6});
    g.readPixels(937,539,1,1,g.RGBA,g.UNSIGNED_BYTE,sample);
    const b=performance.now();
    if(g.getError()!==g.NO_ERROR||g.isContextLost())throw Error('GPU or context error '+cam.name);
    if(indices!==3*(f.triangles+f.groundTriangles+f.shadow.triangles)||calls!==f.calls+f.groundCalls+f.shadow.calls)throw Error('draws mismatch '+cam.name);
    for(const k of ['visibleRoots','triangles','transitions','submissions','vertices','drawCalls','inner','trees','offscreen','frustum']){
        if(f.stats[k]!==expect[j][k])throw Error(cam.name+' '+k+': '+f.stats[k]+' expected '+expect[j][k]);
    }
    if(pass.collisionsNear(cam.eye,24).length!==expect[j].collisionCandidates)throw Error('Collision list '+cam.name);
    return {index:j,name:cam.name,ms:b-a,gather:f.gatherMs,submit:f.mainSubmitMs,plantDraws:f.calls,arraySheets:f.viewSets,
      instancesPerSectionSum:instances,cached:f.cached,shadowCalls:f.shadow.calls,shadowTriangles:f.shadow.triangles,mainTriangles:f.triangles,plantRows:f.stats.visibleRoots,impCount:f.views,
      groundDraws:f.groundCalls,groundTris:f.groundTriangles,instanceUpload:f.streamed,expectedSections:f.stats.drawCalls};
  }
  const scan=new Uint8Array(1920*1080*4);
  function pixels(){
    g.readPixels(0,0,1920,1080,g.RGBA,g.UNSIGNED_BYTE,scan);
    let n=0,y=0,magenta=0;
    for(let i=0;i<scan.length;i+=4){
      if(scan[i+1]>scan[i]&&scan[i+1]>scan[i+2])n++;
      if(scan[i]>220&&scan[i+1]<20&&scan[i+2]>220)magenta++;
      y+=scan[i]*.2126+scan[i+1]*.7152+scan[i+2]*.0722;
    }
    return {greenDominant:n,mean:y/(1920*1080),magenta};
  }
  window.dx={tick,occlude:j=>{
        const cam=source[j],factor={terrain:true,wind:.75,shadows:false};
        const baseline=pass.draw(cam,1.35,factor);pixels();const ref=scan.slice();
        const depth=pass.referenceDepth(cam);
        const v=pass.draw(cam,1.35,{...factor,depth});pixels();
        let changed=0,peak=0;for(let i=0;i<scan.length;i+=4){
          const d=Math.max(Math.abs(scan[i]-ref[i]),Math.abs(scan[i+1]-ref[i+1]),Math.abs(scan[i+2]-ref[i+2]));
          if(d>0)changed++;peak=Math.max(peak,d);
        }
        if(g.getError()!==g.NO_ERROR)throw Error('depth pass '+cam.name);
        return {index:j,camera:cam.name,depth:[depth[0].width,depth[0].height],occludedRoots:v.stats.occluded,baselineVisible:baseline.stats.visibleRoots,
          eliminated:baseline.stats.visibleRoots-v.stats.visibleRoots,trianglesSaved:baseline.triangles-v.triangles,callsSaved:baseline.calls-v.calls,changed,peak};
     },shots:j=>({draw:tick(j,1.24,true),...pixels()}),close:()=>pass.dispose(),
     route:ids=>ids.map(j=>tick(j,.05*j)),test:(j,n,cached=false)=>Array.from({length:n},(_,k)=>tick(j,(k+1)/44,false,.75,cached)),
     day:()=>Array.from({length:64},(_,k)=>tick(0,(k+1)/30,true,.75,true)),
     wind:(j)=>{
        tick(j,0,true,0);pixels();const a=scan.slice();tick(j,0,true,0);pixels();
        let staticMatches=true,count=0,sum=0;
        for(let k=0;k<a.length;k++)if(scan[k]!==a[k])staticMatches=false;
        tick(j,1.96,true,1);pixels();
        for(let k=0;k<a.length;k+=4){
          const d=Math.abs(scan[k]-a[k])+Math.abs(scan[k+1]-a[k+1])+Math.abs(scan[k+2]-a[k+2]);
          if(d>12)count++;
          sum+=d;
        }
        return {staticMatches,changedBy12:count,meanChannelDelta:sum/(1920*1080*3)};
     }};
  return {gpu,metrics:pass.metric,attribute:g.getContextAttributes(),samples:g.getParameter(g.SAMPLES),first:tick(0,0,true),coverage:pixels()};
}
