// WebGL 2 transform feedback audit. Invoke from check_wind_gpu.py in an empty, offline page.
// The exact delivered Lake vertex path is spliced into the vertex shader by the runner.
args=>{
  'use strict';
  const {head,bend,total,anchors}=args;
  const c=document.createElement('canvas'); c.width=c.height=2;
  const g=c.getContext('webgl2',{antialias:false,powerPreference:'high-performance'});
  if(!g) throw Error('WebGL 2 required');
  const info=g.getExtension('WEBGL_debug_renderer_info');
  const gpu=info?g.getParameter(info.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER);
  if(/swiftshader|llvmpipe|software|warp/i.test(gpu))throw Error('Hardware GPU required: '+gpu);
  const compile=(type,text)=>{
    const s=g.createShader(type);g.shaderSource(s,text);g.compileShader(s);
    if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s));return s;
  };
  const p=g.createProgram(), vs=`#version 300 es
    precision highp float;
    layout(location=0) in vec3 P0;
    layout(location=1) in vec4 W0;
    layout(location=2) in vec3 P1;
    layout(location=3) in vec4 W1;
    layout(location=4) in vec3 P2;
    layout(location=5) in vec4 W2;
    layout(location=6) in vec3 P3;
    layout(location=7) in vec4 W3;
    layout(location=8) in mat4 instanceMatrix;
    uniform float lakeTime,lakeStrength;
    out vec3 outRel,outAbs;
    out float outDist,outErr;
    const mat4 modelMatrix=mat4(1.);
    #define LAKE_TREE
    ${head}
    void main(){
      vec3 transformed=P0;
      vec4 _wind=W0;
      if(gl_VertexID==1){transformed=P1;_wind=W1;}
      if(gl_VertexID==2){transformed=P2;_wind=W2;}
      if(gl_VertexID==3){transformed=P3;_wind=W3;}
      ${bend}
      outRel=mat3(instanceMatrix)*transformed;
      outAbs=(instanceMatrix*vec4(transformed,1.)).xyz;
      outDist=length(offLake);
      outErr=length(outRel-posLake-offLake);
      gl_Position=vec4(0.,0.,0.,1.);gl_PointSize=1.;
    }
  `;
  g.attachShader(p,compile(g.VERTEX_SHADER,vs));
  g.attachShader(p,compile(g.FRAGMENT_SHADER,'#version 300 es\nprecision highp float;out vec4 color;void main(){color=vec4(1.);}'));
  g.transformFeedbackVaryings(p,['outRel','outAbs','outDist','outErr'],g.INTERLEAVED_ATTRIBS);
  g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));
  g.useProgram(p);
  const tick=g.getUniformLocation(p,'lakeTime'),force=g.getUniformLocation(p,'lakeStrength');
  const size=44, vbo=g.createBuffer(),out=g.createBuffer(),fbo=g.createTransformFeedback();
  const received=new Float32Array(total*32),wt=new Float64Array(anchors*3);
  g.bindBuffer(g.ARRAY_BUFFER,vbo);g.bufferData(g.ARRAY_BUFFER,total*size*4,g.STATIC_DRAW);
  const attr=(j,n,k)=>{
     g.enableVertexAttribArray(j);g.vertexAttribPointer(j,n,g.FLOAT,false,size*4,k*4);g.vertexAttribDivisor(j,1);
  };
  for(let j=0;j<4;j++){attr(2*j,3,7*j);attr(2*j+1,4,7*j+3);attr(8+j,4,28+4*j);}
  g.bindTransformFeedback(g.TRANSFORM_FEEDBACK,fbo);
  g.bindBuffer(g.TRANSFORM_FEEDBACK_BUFFER,out);
  g.bufferData(g.TRANSFORM_FEEDBACK_BUFFER,received.byteLength,g.STREAM_READ);
  g.bindBufferBase(g.TRANSFORM_FEEDBACK_BUFFER,0,out);
  g.enable(g.RASTERIZER_DISCARD);
  function ok(){
    const x=g.getError();if(x||g.isContextLost())throw Error('GPU error '+x);
  }
  window.appendPins=([mode,offset,data])=>{
    const buf=atob(data),bytes=new Uint8Array(buf.length);for(let k=0;k<buf.length;k++)bytes[k]=buf.charCodeAt(k);
    if(mode==='wt')new Uint8Array(wt.buffer).set(bytes,offset);
    else g.bufferSubData(g.ARRAY_BUFFER,offset,bytes);
    ok();
  };
  const dist=(offset,i)=>{
     const a=wt[i*3],b=wt[i*3+1],c=wt[i*3+2];
     const x=received[offset+24]-(a*received[offset]+b*received[offset+8]+c*received[offset+16]);
     const y=received[offset+25]-(a*received[offset+1]+b*received[offset+9]+c*received[offset+17]);
     const z=received[offset+26]-(a*received[offset+2]+b*received[offset+10]+c*received[offset+18]);
     return Math.sqrt(x*x+y*y+z*z)*1000;
  };
  window.runPins=([strength,n])=>{
    const local=new Float64Array(anchors),global=new Float64Array(anchors);
    let peak=0,inverse=0,root=0;
    g.uniform1f(force,strength);
    for(let t=0;t<n;t++){
       g.uniform1f(tick,.137*t);
       g.beginTransformFeedback(g.POINTS);
       g.drawArraysInstanced(g.POINTS,0,4,total);
       g.endTransformFeedback();
       g.getBufferSubData(g.TRANSFORM_FEEDBACK_BUFFER,0,received);
       ok();
       for(let j=0;j<anchors;j++){
         local[j]=Math.max(local[j],dist(j*32,j));global[j]=Math.max(global[j],dist(j*32+3,j));
       }
       for(let k=6;k<received.length;k+=8){
          if(k>=anchors*32)root=Math.max(root,received[k]);
          peak=Math.max(peak,received[k]);
          inverse=Math.max(inverse,received[k+1]);
       }
    }
    local.sort();global.sort();
    if(!Number.isFinite(local[anchors-1]+global[anchors-1]+peak+inverse+root))throw Error('Non-finite TF results');
    return {strength,samples:n,contactSamples:n*anchors,vertexInvocations:4*n*total,maxDisplacementM:peak,
        maxRootDisplacementM:root,maxRoundtripMm:1000*inverse,maxRelativeGapMm:local[anchors-1],
        p99RelativeGapMm:local[Math.ceil(.99*anchors)-1],maxWorldGapMm:global[anchors-1],
        p99WorldGapMm:global[Math.ceil(.99*anchors)-1],worldOverPointFiveMm:global.filter(x=>x>.5).length};
  };
  ok();return {gpu,version:g.getParameter(g.VERSION),glsl:g.getParameter(g.SHADING_LANGUAGE_VERSION)};
}
