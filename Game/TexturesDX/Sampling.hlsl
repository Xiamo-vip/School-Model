#ifndef V20_DX_ARRAYS_INCLUDED
#define V20_DX_ARRAYS_INCLUDED
#include "../Engine/V20Foliage.hlsl"
// Use glTF UV0 (top-left). The byte comes from LeafLayer.bin for this primitive.
// A layer number is constant across the triangle. Do not floor(4 * uv) at the vertex.
float3 V20Chart(float2 uv0, uint index)
{
    uint cell=index & 15u;
    return float3(saturate(uv0*4.-float2(cell & 3u,cell>>2u)),float(index));
}
// Positive tangent-space Z; decode XY once. For an engine that expects -Y apply
// the sign exactly once when converting coordinate conventions (not automatically for D3D).
float3 V20BC5(float2 xy,float normalScale,float greenSign)
{
    xy=xy*2.-1.;
    float z=sqrt(saturate(1.-dot(xy,xy)));
    return normalize(float3(xy*float2(1.,greenSign)*normalScale,max(1.e-4,z)));
}
struct V20Surface
{
    float3 color;
    float3 tangentNormal;
    float occlusion;
    float roughness;
    float thickness;
};
// Leaf bank only. Set SRV to sRGB on base, UNORM on both data arrays.
// Clamp sampler, full trilinear filtering, MaxLOD=6. Pass wind and shadowing separately.
V20Surface V20ReadLeaf(Texture2DArray baseMap,Texture2DArray normalMap,Texture2DArray dataMap,
                       SamplerState s,float3 chart,float3 tint,float normalScale,float greenSign)
{
    V20Surface v;
    float2 dx=ddx(chart.xy),dy=ddy(chart.xy);
    float4 c=baseMap.SampleGrad(s,chart,dx,dy);
    clip(c.a-.34);
    float4 ormt=dataMap.SampleGrad(s,chart,dx,dy);
    v.color=c.rgb*tint;
    v.tangentNormal=V20BC5(normalMap.SampleGrad(s,chart,dx,dy).rg,normalScale,greenSign);
    v.occlusion=lerp(1.,ormt.r,.7);
    v.roughness=ormt.g;
    v.thickness=ormt.a;
    // glTF metallicFactor=0. Ignore BC block blue quantization.
    return v;
}
// Eight views per species. baseSlice = Bindings.json:viewFirst[asset].
// The incoming UV only addresses the original padded first tile. The derivatives
// are independent of angle and screen-space dithering. Already coverage calibrated.
float3 V20ArrayDistant(Texture2DArray tex,SamplerState s,float2 uv0,uint baseSlice,
                         float3 localToCamera,float2 screenPixel)
{
    float sector=8.*frac(atan2(localToCamera.x,localToCamera.z)/6.283185307);
    float swapView=V20Noise(screenPixel.yx+float2(8.3,20.2));
    uint next=(swapView<smoothstep(.29,.71,frac(sector)))?1u:0u;
    uint layer=baseSlice+((uint(floor(sector))+next)&7u);
    float2 uv=uv0*float2(4.,2.);
    float4 c=tex.SampleGrad(s,float3(uv,layer),ddx(uv),ddy(uv));
    clip(c.a-.414);
    return c.rgb;
}
#endif
