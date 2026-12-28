import {receiver,noSun} from './sun.mjs';
// V20: the same two GLSL chunks as Lake/lake.js. They are compared during GPU QA.
export const treeMotion=`
    vec3 v20TreeDelta(vec3 p, vec4 w, float t, float S, vec3 origin, float strength) {
      float gust = dot(origin.xz, vec2(.087, .034));
      float surge = .66 + .34 * sin(.73*t - gust);
      float lockRoot = smoothstep(.02, .12, p.y) * clamp(9.*(w.g+w.r), 0., 1.);
      float sway = (.055*w.r + .0035*p.y) * (.55 + sin(1.42*t - gust + S));
      float q = (2.*w.a - 1.) * clamp(9.*w.g, 0., 1.);
      float B = w.g * (.037*sin(3.34*t + S) + .015*sin(5.95*t + S))
                + .009*q*cos(3.34*t + S);
      float tip = smoothstep(.48, .86, w.b);
      float F = w.b*.016*sin(14.81*t + S + tip*(6.283185307*w.a + dot(p, vec3(2.1,2.7,2.4))));
      return vec3(sway+B+F, .35*B-F, .31*sway+.51*B+.65*F) * (lockRoot*surge*strength);
    }
  `;
export const bend=`
    vec4 wLake = clamp(_wind, 0., 1.);
    mat3 trsLake = mat3(instanceMatrix);
    vec3 posLake = trsLake * transformed;
    vec3 normLake = vec3(dot(trsLake[0],trsLake[0]),dot(trsLake[1],trsLake[1]),dot(trsLake[2],trsLake[2]));
    #ifdef LAKE_TREE
      vec3 baseLake = (modelMatrix * instanceMatrix[3]).xyz;
      float rootLake = dot(baseLake.xz,vec2(.61,.77));
      vec3 offLake = v20TreeDelta(posLake, wLake, lakeTime, rootLake, baseLake, lakeStrength);
      transformed += (transpose(trsLake)*offLake) / max(normLake,vec3(.00001));
    #else
      vec3 baseLake = instanceMatrix[3].xyz;
      float yLake = max(0., transformed.y * length(trsLake[1]));
      float phaseLake = wLake.w * 6.2831853;
      float angleLake = dot((baseLake+posLake).xz,vec2(.63,-.44));
      float timeLake = lakeTime;
      float anchorLake = smoothstep(.006,.053,yLake);
      float gustLake = .73+.27*sin(.88*timeLake-angleLake*.45);
      float trunkLake = wLake.r*min(.048,yLake*.106)*(.42+sin(2.55*timeLake-angleLake));
      float twigLake = wLake.g*min(.014,yLake*.063)*sin(4.2*timeLake-angleLake+phaseLake);
      float tipLake = wLake.b*min(.006,yLake*.024)*sin(12.2*timeLake+phaseLake*3.+angleLake);
      vec3 offLake = vec3(trunkLake+twigLake+tipLake,.14*twigLake-.27*tipLake,
                          -.47*trunkLake+.32*twigLake-.65*tipLake);
      transformed += (transpose(trsLake)*offLake) * (anchorLake*gustLake*lakeStrength) / max(normLake,vec3(.00001));
    #endif
  `;

// Mode: CROWN / BILL / SOLID / HERB / TERRAIN / UNTEXTURED.
// One draw per visible mesh section, except for all billboard variants which share one quad.
export function bodyVS(kind){
return `#version 300 es
#define ${kind}
precision highp float;precision highp int;
#if defined(CROWN) || defined(SOLID) || defined(BILL)
#define LAKE_TREE
#endif
layout(location=0) in vec3 position;
layout(location=1) in vec3 normal;
layout(location=2) in vec2 uv;
layout(location=3) in vec4 tangent;
layout(location=4) in vec4 _wind;
layout(location=5) in vec4 color;
layout(location=6) in float leafLayer;
layout(location=7) in vec4 iOrigin;
layout(location=8) in vec4 iRotation;
layout(location=9) in vec4 iSize;
uniform mat4 vp;
uniform vec3 eye;
uniform float lakeTime,lakeStrength;
out vec2 tex;
out vec3 vTint;
out vec3 vNormal;
out vec4 axis;
out vec3 toEye;
flat out vec2 id;
const mat4 modelMatrix=mat4(1.);
vec3 turn(vec3 v, vec4 q){return v+2.*cross(q.xyz,cross(q.xyz,v)+q.w*v);}
${treeMotion}
void main(){
    vec3 origin=iOrigin.xyz,scale=iSize.xyz;
    vec4 q=iRotation;
    mat3 basis=mat3(turn(vec3(1.,0.,0.),q),turn(vec3(0.,1.,0.),q),turn(vec3(0.,0.,1.),q));
    vec3 transformed=position;
    tex=uv;vTint=color.rgb;id=vec2(iOrigin.w,0.);
    #ifdef BILL
      vec3 ray=transpose(basis)*(eye-origin);
      float sector=fract(atan(ray.x,ray.z)/6.283185307)*8.;
      id.y=iSize.w+min(7.9999,sector);
      vec2 face=normalize(ray.xz);
      transformed=vec3(position.x*face.y,position.y,-position.x*face.x);
      scale.z=scale.x;
      tex=uv*vec2(4.,2.);
    #elif defined(CROWN)
      id.y=leafLayer;
      tex=clamp(4.*uv-vec2(mod(leafLayer,4.),mod(floor(leafLayer*.25),4.)),0.,1.);
    #endif
    mat4 instanceMatrix=mat4(vec4(basis[0]*scale.x,0.),vec4(basis[1]*scale.y,0.),vec4(basis[2]*scale.z,0.),vec4(origin,1.));
    #if !defined(TERRAIN) && !defined(UNTEXTURED)
       ${bend}
       float dither=fract(52.9829189*fract(dot(origin.xz,vec2(.06711056,.00583715))));
       vTint*=mix(vec3(.89,.94,.90),vec3(1.11,1.04,1.035),dither);
    #endif
    vec3 wp=origin+mat3(instanceMatrix)*transformed;
    vNormal=normalize(basis*(normal/scale));
    axis=vec4(normalize(mat3(instanceMatrix)*tangent.xyz),tangent.w);
    toEye=eye-wp;
    gl_Position=vp*vec4(wp,1.);
}`;
}
export function bodyFS(kind,sun){
return `#version 300 es
#define ${kind}
precision highp float;precision highp int;precision highp sampler2DArray;
uniform sampler2D texBC,texN,texORM;
uniform sampler2DArray atlasBC,atlasN,atlasORM,views;
uniform vec3 base;
uniform vec4 factors; // normal scale, occlusion strength, roughness factor, thin-sheet response
uniform float mist;
uniform vec3 eye;
${sun?receiver:noSun}
in vec3 vTint;
in vec2 tex;
in vec3 vNormal;
in vec4 axis;
in vec3 toEye;
flat in vec2 id;
out vec4 frag;
float pattern(vec2 x){return fract(52.9829189*fract(dot(floor(x),vec2(.06711056,.00583715))));}
vec3 tangentNormal(vec2 enc){
    vec2 xy=enc*2.-1.;
    float z=sqrt(max(1.e-5,1.-dot(xy,xy)));
    return normalize(vec3(xy*factors.x,z));
}
void main(){
    vec2 dx=dFdx(tex),dy=dFdy(tex);
    if(abs(id.x)<1.){
       bool fine=pattern(gl_FragCoord.xy)<abs(id.x);
       if(fine!=(id.x>=0.))discard;
    }
    vec3 rgb;
    float light;
    #ifdef BILL
        float k=mod(id.y,8.);
        float pick=step(pattern(gl_FragCoord.yx+vec2(8.3,20.2)),smoothstep(.29,.71,fract(k)));
        float layer=floor(id.y/8.)*8.+mod(floor(k)+pick,8.);
        vec4 v=textureGrad(views,vec3(tex,layer),dx,dy);
        if(v.a<.414)discard;
        light=sunAmount(eye-toEye);
        rgb=v.rgb*vTint*(.72+.28*light);
    #else
        vec3 c;vec4 p;vec3 n=normalize(vNormal);
        #ifdef CROWN
            vec3 chart=vec3(tex,id.y);
            float m=1.-smoothstep(9.,72.,dot(toEye,toEye));
            // A mild near bias helps the fine flower structures, with no far alpha gain.
            dx*=1.-.32*m; dy*=1.-.32*m;
            vec4 a=textureGrad(atlasBC,chart,dx,dy);
            if(a.a<.34)discard;
            c=a.rgb;
            p=textureGrad(atlasORM,chart,dx,dy);
            vec2 encoded=textureGrad(atlasN,chart,dx,dy).rg;
            float petal=smoothstep(.015,.096,c.r-c.g)*step(.085,c.b);
            encoded=.5+(encoded-.5)*(1.+m*(.35+petal*1.30));
        #elif defined(UNTEXTURED)
            c=vec3(1.);p=vec4(1.,1.,0.,.5);
        #else
            c=textureGrad(texBC,tex,dx,dy).rgb;
            p=vec4(textureGrad(texORM,tex,dx,dy).rgb,.5);
            vec2 encoded=textureGrad(texN,tex,dx,dy).rg;
        #endif
        #ifndef UNTEXTURED
            vec3 T=normalize(axis.xyz-n*dot(n,axis.xyz));
            n=normalize(mat3(T,cross(n,T)*axis.w,n)*tangentNormal(encoded));
        #endif
        if(!gl_FrontFacing)n=-n;
        light=sunAmount(eye-toEye);
        vec3 V=normalize(toEye),L=normalize(vec3(-.45,.83,.35));
        vec3 H=normalize(L+V);
        float ao=mix(1.,p.r,factors.y);
        float rough=clamp(p.g*factors.z,.32,1.);
        float ndl=dot(n,L),nh=max(dot(n,H),0.);
        float facing=max(dot(-L,V),0.);
        vec3 ambient=mix(vec3(.23,.211,.166),vec3(.47,.57,.72),n.y*.5+.5)*ao;
        vec3 solar=vec3(1.30,1.17,.95)*light;
        ambient*=mix(.8,1.,light);
        float f=(.108+.13*facing*facing*facing)*max(-ndl,0.)*factors.w*mix(1.28,.72,p.a);
        float alpha=rough*rough, a2=alpha*alpha,den=nh*nh*(a2-1.)+1.;
        float spec=.010*a2/(den*den+.0001);
        rgb=c*base*vTint*(ambient+solar*(max(ndl,0.)+vec3(1.13,1.03,.75)*f));
        rgb+=solar*(spec*max(ndl,0.)*ao);
        #ifdef CROWN
            // Thin, pale petals pass softer light to the camera-facing side.
            float back=max(-ndl,0.);
            vec3 wrap=c*base*vTint*(vec3(.93,.97,1.0)*ao*.35+
              solar*(.36+.32*max(ndl,0.)+.16*back)*mix(1.13,.86,p.a));
            rgb=mix(rgb,wrap,m*(.12+.50*petal));
            // Small light contrast along petal cups restores shape in the lit and back faces.
            vec2 relief=encoded-.5;
            float bevel=clamp(.80+.98*(c.g-.13)+dot(relief,vec2(.44,-.37)),.46,1.26);
            rgb*=mix(1.,bevel,m*petal);
        #endif
    #endif
    vec3 sky=vec3(.69,.785,.835); float d=length(toEye)*mist;
    rgb=mix(sky,max(rgb,vec3(0.)),exp(-d*d));
    rgb=rgb*(1.+.23*rgb)/(.94+rgb*.64);
    frag=vec4(mix(rgb*12.92,1.055*pow(rgb,vec3(.4166667))-.055,step(vec3(.0031308),rgb)),1.);
}`;
}
