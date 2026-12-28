// Optional V20 Site.glb main/depth pass. Single-purpose GL state, no DOM or framework.
// It provides approximate architecture and matching opaque depth for vegetation QA,
// not a replacement for the complete campus. Bind a dedicated WebGL2 context.
import {receiver,noSun} from './sun.mjs';
import {buildMaxZ} from './stream.mjs';
const vertex=`#version 300 es
precision highp float;
layout(location=0) in vec3 xyz;layout(location=1) in vec4 color;
uniform mat4 vp;
out vec3 world;out vec3 albedo;
void main(){world=xyz;albedo=color.rgb;gl_Position=vp*vec4(xyz,1.);}`;
const fragment=sun=>`#version 300 es
precision highp float;precision highp int;
in vec3 world;in vec3 albedo;out vec4 frag;
uniform int role;uniform int depthOut;
uniform sampler2D lawn;uniform vec3 eye;
${sun?receiver:noSun}
void main(){
  if(depthOut==1){
    uint v=uint(ceil(gl_FragCoord.z*16777215.));
    frag=vec4(vec3(v>>16u,(v>>8u)&255u,v&255u)/255.,1.);return;
  }
  vec3 sky=vec3(.69,.785,.835);
  vec3 color=albedo,ray=eye-world;float dist=length(ray);
  if(role==1){
    vec2 u=world.xz/3.195;
    vec3 sample1=texture(lawn,u).rgb;
    vec3 sample2=texture(lawn,mat2(.80,.60,-.60,.80)*u*.51).rgb;
    color=mix(sample1,sample2,.26)*vec3(.69,.84,.77);
  }
  if(role==2){
    float rim=pow(1.-abs(normalize(ray).y),4.);
    float w=.018*sin(14.*world.z+sin(.42*world.x)+.42*sin(2.*world.x));
    color=mix(color,sky,.09+rim*.58)+vec3(w);
  }
  color*=mix(vec3(.36,.424,.488),vec3(1.),sunAmount(world));
  color=mix(sky,max(color,vec3(.0)),exp(-pow(dist*.0038,2.)));
  color=color*(1.+.23*color)/(.94+color*.64);
  frag=vec4(mix(color*12.92,1.055*pow(color,vec3(.41666667))-.055,step(vec3(.0031308),color)),1.);
}`;
function visible(m,min,max){
    let mask=63;
    for(let j=0;j<8;j++){
       const x=j&1?max[0]:min[0],y=j&2?max[1]:min[1],z=j&4?max[2]:min[2];
       const a=m[0]*x+m[4]*y+m[8]*z+m[12],b=m[1]*x+m[5]*y+m[9]*z+m[13];
       const c=m[2]*x+m[6]*y+m[10]*z+m[14],d=m[3]*x+m[7]*y+m[11]*z+m[15];
       mask&=(a< -d?1:0)|(a>d?2:0)|(b< -d?4:0)|(b>d?8:0)|(c< -d?16:0)|(c>d?32:0);
       if(!mask)return true;
    }
    return false;
}
export function createSite(g,bin,lawn,sun=null){
    const head=new DataView(bin),n=head.getUint32(12,true),base=28+n;
    if(head.getUint32(0,true)!==0x46546c67||head.getUint32(8,true)!==bin.byteLength)throw Error('Site GLB');
    const doc=JSON.parse(new TextDecoder().decode(new Uint8Array(bin,20,n)));
    const stages=g.createProgram(),cells=[],buffers=[];
    for(const [src,type]of [[vertex,g.VERTEX_SHADER],[fragment(sun),g.FRAGMENT_SHADER]]){
        const s=g.createShader(type);g.shaderSource(s,src);g.compileShader(s);
        if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s));
        g.attachShader(stages,s);g.deleteShader(s);
    }
    g.linkProgram(stages);
    if(!g.getProgramParameter(stages,g.LINK_STATUS))throw Error(g.getProgramInfoLog(stages));
    const uni=n=>g.getUniformLocation(stages,n);
    const U={vp:uni('vp'),eye:uni('eye'),role:uni('role'),lawn:uni('lawn'),depth:uni('depthOut')};
    function store(idx){
        const a=doc.accessors[idx],v=doc.bufferViews[a.bufferView];
        const b=g.createBuffer();buffers.push(b);
        g.bindBuffer(v.target,b);g.bufferData(v.target,new Uint8Array(bin,base+v.byteOffset,v.byteLength),g.STATIC_DRAW);
        return a;
    }
    for(const m of doc.meshes){
        const p=m.primitives[0],v=g.createVertexArray();g.bindVertexArray(v);
        const pos=store(p.attributes.POSITION);
        g.enableVertexAttribArray(0);g.vertexAttribPointer(0,3,g.FLOAT,false,0,0);
        store(p.attributes.COLOR_0);
        g.enableVertexAttribArray(1);g.vertexAttribPointer(1,4,g.UNSIGNED_BYTE,true,0,0);
        const ix=store(p.indices);cells.push({v,role:p.material,n:ix.count,type:ix.componentType,low:pos.min,high:pos.max});
    }
    g.bindVertexArray(null);
    function draw(cam,depth=false){
        let calls=0,triangles=0;
        g.useProgram(stages);if(sun)sun.bind(stages);g.disable(g.CULL_FACE);g.disable(g.BLEND);g.enable(g.DEPTH_TEST);g.depthMask(true);
        g.uniformMatrix4fv(U.vp,false,cam.viewProjection);g.uniform3fv(U.eye,cam.eye);g.uniform1i(U.role,0);
        g.uniform1i(U.lawn,0);g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,lawn.texture);
        g.uniform1i(U.depth,depth?1:0);
        for(const b of cells)if(visible(cam.viewProjection,b.low,b.high)){
            g.uniform1i(U.role,b.role);g.bindVertexArray(b.v);
            g.drawElementsInstanced(g.TRIANGLES,b.n,b.type,0,1);calls++;triangles+=b.n/3;
        }
        g.bindVertexArray(null);g.useProgram(null);
        return {calls,triangles};
    }
    // Validation path only: readback stalls the rendering pipeline. A production engine
    // should supply its existing opaque depth pyramid or dispatch the tests in compute.
    function referenceDepth(cam,w=g.drawingBufferWidth,h=g.drawingBufferHeight){
        if(w%4||h%4)throw Error('QA width and height must be multiples of four');
        const output=g.createFramebuffer(),rt=g.createRenderbuffer(),db=g.createRenderbuffer();
        const prior=g.getParameter(g.FRAMEBUFFER_BINDING),was=g.isEnabled(g.DITHER);
        const pix=new Uint8Array(w*h*4);
        try{
            g.bindFramebuffer(g.FRAMEBUFFER,output);
            g.bindRenderbuffer(g.RENDERBUFFER,rt);g.renderbufferStorage(g.RENDERBUFFER,g.RGBA8,w,h);
            g.framebufferRenderbuffer(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.RENDERBUFFER,rt);
            g.bindRenderbuffer(g.RENDERBUFFER,db);g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT24,w,h);
            g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,db);
            if(g.checkFramebufferStatus(g.FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw Error('Depth FBO');
            g.viewport(0,0,w,h);g.disable(g.DITHER);g.disable(g.SCISSOR_TEST);g.depthMask(true);
            g.clearColor(1,1,1,1);g.clearDepth(1);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
            draw(cam,true);
            g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,pix);
        }finally{
            g.bindFramebuffer(g.FRAMEBUFFER,prior);g.deleteFramebuffer(output);
            g.bindRenderbuffer(g.RENDERBUFFER,null);g.deleteRenderbuffer(db);g.deleteRenderbuffer(rt);
            if(was)g.enable(g.DITHER);
        }
        const depth=new Float32Array((w/4)*(h/4));
        for(let j=0;j<h;j++){
            const k=((h-1-j)>>2)*(w/4);
            for(let i=0,t=4*j*w;i<w;i++,t+=4){
                const a=k+(i>>2),f=(65536*pix[t]+256*pix[t+1]+pix[t+2])/16777215;
                depth[a]=Math.max(depth[a],f);
            }
        }
        return buildMaxZ(depth,w/4,h/4);
    }
    function dispose(){for(const o of cells)g.deleteVertexArray(o.v);for(const b of buffers)g.deleteBuffer(b);g.deleteProgram(stages);}
    return {draw,referenceDepth,dispose,cells:cells.length,bytes:doc.buffers[0].byteLength};
}
