#include "V20Foliage.hlsl"
cbuffer Frame : register(b0) {
    float4x4 vp;
    float3 origin; float t;
    float3 eye; float scale;
    float3 sunlight; float phase;
    float3 direction; float height;
    float4 optical;
};
struct Vtx {float3 p:POSITION;float3 n:NORMAL;float2 uv:TEXCOORD0;float4 w:TEXCOORD1;};
struct Inter {float4 p:SV_Position;float2 uv:TEXCOORD0;float3 n:NORMAL;float3 ray:TEXCOORD1;float3 bands:TEXCOORD2;};
Inter TestVertex(Vtx v) {
    Inter o;
    float3 p=v.p+origin+V20Displacement(v.p,origin,v.w,t,phase,scale);
    o.p=mul(vp,float4(p,1.));
    o.bands=V20Levels(V20ScreenHeight(height,optical.x,optical.y,optical.z));
    o.uv=v.uv;o.n=v.n;o.ray=eye-p;
    return o;
}
Inter TestCalibrated(Vtx v) {
    Inter o=TestVertex(v);
    float size=V20ScreenHeight(height,optical.x,optical.y,optical.z);
    // The caller binds the four per-variant errors; test with the supplied optical vector.
    o.bands=V20LevelsSSE(size,abs(optical),direction.y<.87);
    return o;
}
Texture2D colorMap : register(t0);
SamplerState texSampler : register(s0);
float4 TestLeaf(Inter v,bool face:SV_IsFrontFace):SV_Target {
    float4 c=colorMap.Sample(texSampler,v.uv);
    V20MaskClip(v.uv,c.a,float2(2048.,2048.),.34);
    V20LodClip(v.p.xy,v.bands.z,optical.w>.5);
    c.rgb+=V20ThinSheet(c.rgb,normalize(v.n)*(face?1.:-1.),normalize(direction),normalize(v.ray),sunlight,.5);
    return float4(c.rgb,1.);
}
float4 TestBillboard(Inter v):SV_Target {
    float4 c=V20Billboard(colorMap,texSampler,v.uv,eye-origin,v.p.xy);
    V20LodClip(v.p.xy,v.bands.z,v.bands.x>3.5);
    return float4(c.rgb,1.);
}
