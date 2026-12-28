// Invoked by test_dds_gpu.py on a loopback-only WebGL 2 test surface.
async args=>{
  'use strict';
  const {file,coverage}=args;
  const {uploadDDS}=await import('/dds.mjs');
  const response=await fetch('/'+file,{cache:'no-store'});
  if(!response.ok)throw Error(file+' not found');
  const g=window.ddsgl||(window.ddsgl=document.createElement('canvas').getContext('webgl2',{antialias:false,powerPreference:'high-performance'}));
  const hardware=g.getParameter(g.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL);
  if(!g||/swiftshader|software|llvmpipe|warp/i.test(hardware))throw Error('Hardware WebGL 2 required');
  const tex=uploadDDS(g,await response.arrayBuffer());
  g.bindTexture(tex.target,tex.texture);
  const a=tex.layers>1;
  const compile=(type,text)=>{
    const obj=g.createShader(type);g.shaderSource(obj,text);g.compileShader(obj);
    if(!g.getShaderParameter(obj,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(obj));return obj;
  };
  const check=()=>{const k=g.getError();if(k||g.isContextLost())throw Error(file+' GL '+k);};
  const run=(n,body,lod,floats)=>{
    const pf=floats===1?'float':'vec4';
    const prog=g.createProgram(),vs=compile(g.VERTEX_SHADER,`#version 300 es
    precision highp float;precision highp int;
    uniform highp ${a?'sampler2DArray':'sampler2D'} s;
    uniform float level;
    uniform int width0;
    out highp ${pf} rec;
    void main(){
       int i=gl_VertexID;
       ${body}
       gl_Position=vec4(0.,0.,0.,1.);gl_PointSize=1.;
    }`);
    const ps=compile(g.FRAGMENT_SHADER,'#version 300 es\nprecision highp float;out vec4 c;void main(){c=vec4(1.);}');
    g.attachShader(prog,vs);g.attachShader(prog,ps);g.transformFeedbackVaryings(prog,['rec'],g.INTERLEAVED_ATTRIBS);
    g.linkProgram(prog);if(!g.getProgramParameter(prog,g.LINK_STATUS))throw Error(g.getProgramInfoLog(prog));g.useProgram(prog);
    g.uniform1i(g.getUniformLocation(prog,'s'),0);
    g.uniform1i(g.getUniformLocation(prog,'width0'),tex.width);
    const tf=g.createTransformFeedback(),b=g.createBuffer(),out=new Float32Array(n*floats);
    g.bindTransformFeedback(g.TRANSFORM_FEEDBACK,tf);g.bindBuffer(g.TRANSFORM_FEEDBACK_BUFFER,b);
    g.bufferData(g.TRANSFORM_FEEDBACK_BUFFER,out.byteLength,g.STREAM_READ);g.bindBufferBase(g.TRANSFORM_FEEDBACK_BUFFER,0,b);
    g.enable(g.RASTERIZER_DISCARD);
    const loc=g.getUniformLocation(prog,'level'),feedback=[];
    for(const l of lod){
      g.uniform1f(loc,l);g.beginTransformFeedback(g.POINTS);g.drawArrays(g.POINTS,0,n);g.endTransformFeedback();
      g.getBufferSubData(g.TRANSFORM_FEEDBACK_BUFFER,0,out);check();
      if(floats===1){
         const area=new Uint32Array(tex.layers),side2=n/tex.layers;
         for(let i=0;i<n;i++)area[Math.floor(i/side2)]+=out[i];
         feedback.push(Array.from(area,x=>x/side2));
      }else feedback.push(Array.from(out));
    }
    g.disable(g.RASTERIZER_DISCARD);g.bindBufferBase(g.TRANSFORM_FEEDBACK_BUFFER,0,null);
    g.bindBuffer(g.TRANSFORM_FEEDBACK_BUFFER,null);g.bindTransformFeedback(g.TRANSFORM_FEEDBACK,null);
    g.deleteTransformFeedback(tf);g.deleteBuffer(b);g.useProgram(null);g.deleteProgram(prog);g.deleteShader(vs);g.deleteShader(ps);check();
    return feedback;
  };
  const samples=run(11*tex.layers*tex.mips,`
    int tap=i%11, slice=i/11/${tex.mips}, m=(i/11)%${tex.mips}, n=width0>>m;
    int x=((tap*53+slice*19+3)*n/631)%n;
    int y=((tap*83+slice*97+31)*n/761)%n;
    rec=texelFetch(s,${a?'ivec3(x,y,slice)':'ivec2(x,y)'},m);
  `,[0],4)[0];
  const mips=[0,.5,1,1.5,2,2.5,3,3.5,4,4.5,5,5.5,6];
  const area=coverage?run(128*128*tex.layers,`
    int slice=i/16384;
    vec2 t=(vec2(i%128,(i/128)%128)+.5)/128.;
    float v=textureLod(s,vec3(t,float(slice)),level).a;
    rec=step(${coverage.toFixed(6)},v);
  `,mips,1):[];
  g.bindTexture(tex.target,null);g.deleteTexture(tex.texture);check();
  return {hardware,samples,mips,area,bytes:tex.payload};
}
