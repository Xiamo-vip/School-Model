#include "Sampling.hlsl"
Texture2DArray baseMap:register(t0);
Texture2DArray normalMap:register(t1);
Texture2DArray dataMap:register(t2);
Texture2DArray views:register(t3);
SamplerState linearClamp:register(s0);
struct In { float4 p:SV_Position; float2 uv:TEXCOORD0; float3 tint:TEXCOORD1; float3 eye:TEXCOORD2; nointerpolation uint layer:TEXCOORD3; nointerpolation float coverage:TEXCOORD4; };
float4 ArrayBlade(In i) : SV_Target {
    V20LodClip(i.p.xy,abs(i.coverage),i.coverage>=0.);
    V20Surface s=V20ReadLeaf(baseMap,normalMap,dataMap,linearClamp,V20Chart(i.uv,i.layer),i.tint,.52,1.);
    return float4(s.color*s.occlusion+s.tangentNormal*s.thickness,s.roughness);
}
float4 ArrayView(In i) : SV_Target {
    V20LodClip(i.p.xy,abs(i.coverage),i.coverage>=0.);
    return float4(V20ArrayDistant(views,linearClamp,i.uv,i.layer,i.eye,i.p.xy)*i.tint,1.);
}
