/* Local vegetation shadow. Camera-snapped orthographic tile, bounded caster budget,
   mip-aware foliage, cached between refreshes. Compare sampler, no color attachment.
   Draw only the plant layer into the map. Context and grass act as receivers. */
export const receiver=`
uniform highp sampler2DShadow v20Depth;
uniform mat4 sunVP;
uniform float penumbra;
float sunAmount(vec3 p){
    if(penumbra<=0.)return 1.;
    vec3 q=(sunVP*vec4(p,1.)).xyz;
    float edge=1.-smoothstep(.79,.985,max(max(abs(q.x),abs(q.y)),abs(q.z)));
    if(edge<=0.)return 1.;
    vec3 t=q*.5+.5; t.z-=.000235;
    vec2 a=vec2(.42,1.08)*penumbra,b=vec2(a.y,-a.x);
    float x=texture(v20Depth,vec3(t.xy+a,t.z))+texture(v20Depth,vec3(t.xy-a,t.z))+
            texture(v20Depth,vec3(t.xy+b,t.z))+texture(v20Depth,vec3(t.xy-b,t.z));
    return mix(1.,.25*x,edge);
}
`;
export const noSun='float sunAmount(vec3 p){return 1.;}';
export const castFS=mode=>`#version 300 es
precision highp float;
uniform highp sampler2DArray atlasBC;
in vec2 tex;
flat in vec2 id;
void main(){
   ${mode==='CROWN'?'if(texture(atlasBC,vec3(tex,id.y)).a<.34)discard;':''}
}
`;
const norm=v=>{const k=1/Math.hypot(...v);return v.map(x=>x*k);};
const sun=norm([-.45,.83,.35]),x=norm([sun[2],0,-sun[0]]),y=norm([-x[2]*sun[1],x[2]*sun[0]-x[0]*sun[2],x[0]*sun[1]]);
const R=32.0,Z=72.;
function shadowCamera(aim){
    const v=[];
    const off=(u,d)=>-(aim[0]*u[0]+aim[1]*u[1]+aim[2]*u[2])/d;
    for(let i=0;i<3;i++)v.push(x[i]/R,y[i]/R,-sun[i]/Z,0);
    v.push(off(x,R),off(y,R),off(sun,-Z),1);
    // 15 px per metre yields LOD1-3; clamp in the caster to no finer than L1.
    return {eye:aim,viewProjection:v,fovY:Math.PI/2,height:30,impostors:false};
}
function focus(cam){
    const d=cam.viewProjection,t=Math.min(32,Math.max(12,cam.eye[1]-1.5)/Math.max(.58,-d[7]));
    return [0,1,2].map(i=>cam.eye[i]+d[i*4+3]*t);
}
export function createSun(g,res=2048){
    if(![1024,2048,3072,4096].includes(res)||res>g.getParameter(g.MAX_TEXTURE_SIZE))throw Error('Shadow map dimensions');
    const tex=g.createTexture(),fb=g.createFramebuffer();
    const original=g.getParameter(g.FRAMEBUFFER_BINDING);
    g.activeTexture(g.TEXTURE7);g.bindTexture(g.TEXTURE_2D,tex);
    g.texStorage2D(g.TEXTURE_2D,1,g.DEPTH_COMPONENT24,res,res);
    const set=(k,v)=>g.texParameteri(g.TEXTURE_2D,k,v);
    set(g.TEXTURE_COMPARE_FUNC,g.LEQUAL);set(g.TEXTURE_COMPARE_MODE,g.COMPARE_REF_TO_TEXTURE);
    set(g.TEXTURE_MIN_FILTER,g.LINEAR);set(g.TEXTURE_MAG_FILTER,g.LINEAR);
    set(g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE);set(g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE);
    g.bindFramebuffer(g.FRAMEBUFFER,fb);
    g.framebufferTexture2D(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.TEXTURE_2D,tex,0);
    g.drawBuffers([g.NONE]);g.readBuffer(g.NONE);
    if(g.checkFramebufferStatus(g.FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw Error('Shadow FBO');
    g.bindFramebuffer(g.FRAMEBUFFER,original);g.bindTexture(g.TEXTURE_2D,null);g.activeTexture(g.TEXTURE0);
    let prev=null,when=-1,force=-1,enabled=false;
    const bindings=new Map();
    function bind(prog){
        if(!bindings.has(prog))bindings.set(prog,['v20Depth','penumbra','sunVP'].map(k=>g.getUniformLocation(prog,k)));
        const [depth,blur,matrix]=bindings.get(prog);
        g.uniform1i(depth,7);g.uniform1f(blur,enabled?1.55/res:0);
        if(enabled)g.uniformMatrix4fv(matrix,false,prev.viewProjection);
    }
    function update(camera,seconds,wind,render,enabledNow=true,rate=6){
        enabled=enabledNow;
        let stats={refresh:false,calls:0,triangles:0};
        const pt=focus(camera);
        const shift=!prev||Math.hypot(...pt.map((v,i)=>v-prev.eye[i]))>5.;
        if(enabled&&(shift||force!==wind||seconds<when||(wind>0&&rate>0&&seconds-when>=1./rate))){
            // Preserve the stable tile while the sun and local target are unchanged.
            if(shift)prev=shadowCamera(pt.map(v=>Math.round(v*2)/2));
            const fb0=g.getParameter(g.FRAMEBUFFER_BINDING);
            try{
                g.activeTexture(g.TEXTURE7);g.bindTexture(g.TEXTURE_2D,null);g.activeTexture(g.TEXTURE0);
                g.bindFramebuffer(g.FRAMEBUFFER,fb);g.viewport(0,0,res,res);g.depthMask(true);
                g.enable(g.DEPTH_TEST);g.disable(g.CULL_FACE);g.disable(g.SCISSOR_TEST);
                g.disable(g.BLEND);g.depthFunc(g.LESS);g.clearDepth(1.);g.clear(g.DEPTH_BUFFER_BIT);
                g.enable(g.POLYGON_OFFSET_FILL);g.polygonOffset(1.25,1.75);
                stats={refresh:true,...render(prev,seconds,wind)};
                when=seconds;force=wind;
            }finally{
                g.disable(g.POLYGON_OFFSET_FILL);g.bindFramebuffer(g.FRAMEBUFFER,fb0);
            }
        }
        g.activeTexture(g.TEXTURE7);g.bindTexture(g.TEXTURE_2D,tex);g.activeTexture(g.TEXTURE0);
        return stats;
    }
    return {bind,update,dispose(){g.deleteTexture(tex);g.deleteFramebuffer(fb);bindings.clear();}};
}
