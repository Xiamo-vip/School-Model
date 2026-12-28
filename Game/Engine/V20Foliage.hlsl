#ifndef HANJIANG_FOLIAGE_V20
#define HANJIANG_FOLIAGE_V20
// SRP-agnostic reference for glTF +Y up, metres. w = _WIND, never COLOR_0.
// Wind displacement is in world axes *relative to the instance pivot*.
// Use the same code for the colour, depth, motion-vector and shadow passes.
float3 V20Displacement(float3 worldFromPivot, float3 worldPivot, float4 w,
                       float seconds, float instancePhaseRadians, float strength)
{
    float3 p = worldFromPivot; w = saturate(w);
    // Affine motion on the attachment region. A wraps at 1 -> 0, so do not
    // evaluate sin(A * tau) on the barycentric anchor of a bent spray.
    float lockRoot = smoothstep(.02,.12,p.y)*saturate(9.0*(w.g+w.r));
    float gust = dot(worldPivot.xz, float2(.087,.034));
    float surge = .66+.34*sin(.73*seconds-gust);
    float sway = (.055*w.r+.0035*p.y)*(.55+sin(1.42*seconds-gust+instancePhaseRadians));
    float q = (2.0*w.a-1.0)*saturate(9.0*w.g);
    float p1 = 3.34*seconds+instancePhaseRadians;
    float b = w.g*(.037*sin(p1)+.015*sin(5.95*seconds+instancePhaseRadians))
              +.009*q*cos(p1);
    // The support vertices stay below 0.48. Give only the freely moving tips
    // a spatially varying phase. No stencil lookup or additional GPU attribute.
    float tip = smoothstep(.48,.86,w.b);
    float f = w.b*.016*sin(14.81*seconds+instancePhaseRadians+
                         tip*(6.283185307*w.a+dot(p,float3(2.1,2.7,2.4))));
    return float3(sway+b+f,.35*b-f,.31*sway+.51*b+.65*f)*(lockRoot*surge*strength);
}
// Screen-space tree height. Use camera-space axial depth and vertical FOV (radians).
float V20ScreenHeight(float heightMetres,float forwardDepth,float outputHeight,float fovY)
{
    return heightMetres*outputHeight/(2.0*tan(.5*fovY)*max(.01,forwardDepth));
}
// Returns fine LOD, coarse LOD, fine coverage. Submit the second only if .z is below 1.
// Per-instance, not required per pixel. The equivalent JS code is in Viewer/foliage.js.
float3 V20Levels(float heightPx)
{
    float4 cuts=float4(550.0,230.0,84.0,27.0);
    [unroll] for(int j=0;j<4;j++){
        float t=heightPx/cuts[j];
        if(t>=1.12) return float3(j,j,1.);
        if(t>.88) return float3(j,j+1,smoothstep(.88,1.12,t));
    }
    return float3(4.,4.,1.);
}
// Optional, calibrated adjacent-LOD SSE. Read four fractions per variant from LodErrors.json.
// These are upper envelopes of directional p97 silhouette misses, not worst-point mesh errors.
// Divide by 1.12 so the *start* of each dithered transition respects the screen-space budget.
// Lower thresholds monotonically (never coarsen early) and separate neighbouring transition bands.
float4 V20ErrorCuts(float4 missFraction,float4 pixelBudget)
{
    float4 cuts=min(float4(550.,230.,84.,27.),max(.001,pixelBudget)/(1.12*max(1.e-7,missFraction)));
    cuts.y=min(cuts.y,.77*cuts.x);
    cuts.z=min(cuts.z,.77*cuts.y);
    cuts.w=min(cuts.w,.77*cuts.z);
    return cuts;
}
float3 V20LevelsSSE(float projectedPixels, float4 missFraction, bool permitBillboard)
{
    float4 cuts=V20ErrorCuts(missFraction,float4(7.,4.2,3.6,1.55));
    [unroll] for(int j=0;j<4;j++){
        if(j==3&&!permitBillboard)return float3(3.,3.,1.);
        float t=projectedPixels/cuts[j];
        if(t>=1.12) return float3(j,j,1.);
        if(t>.88) return float3(j,j+1,smoothstep(.88,1.12,t));
    }
    return float3(4.,4.,1.);
}
float V20Noise(float2 pixel)
{
    return frac(52.9829189*frac(dot(floor(pixel),float2(.06711056,.00583715))));
}
// Dither complement is a strict half-open partition. No alpha blend, no double-bright lobes.
void V20LodClip(float2 pixel, float fineCoverage, bool finePass)
{
    bool fine=V20Noise(pixel)<saturate(fineCoverage);
    clip((fine==finePass)?1.:-1.);
}
void V20MaskClip(float2 unwrappedUV,float alpha,float2 dimensions,float cutoff)
{
    float span=max(length(ddx(unwrappedUV)*dimensions),length(ddy(unwrappedUV)*dimensions));
    clip(alpha*(1.+.38*smoothstep(2.,20.,span))-cutoff);
}
// Pass an unrotated tree-local camera vector. 0 = +Z, 2 = +X.
// uv0 comes from the impostor mesh, including its top-left-cell padding.
float4 V20Billboard(Texture2D atlas,SamplerState smp,float2 uv0,float3 toEye,float2 pixel)
{
    float v=8.*frac(atan2(toEye.x,toEye.z)/6.283185307);
    float c=floor(v)+((V20Noise(pixel.yx+float2(8.3,20.2))<smoothstep(.29,.71,frac(v)))?1.:0.);
    c=c-8.*floor(c/8.);
    float2 offset=float2(frac(c/4.),.5*floor(c/4.));
    float2 uv=clamp(uv0,float2(.00075,.0015),float2(.24925,.4985));
    // Different adjacent pixels can sample different tiles. Keep derivatives tile-independent.
    float2 dx=ddx(uv0),dy=ddy(uv0),sz=float2(2048.,1024.);
    float pixels=max(length(dx*sz),length(dy*sz));
    float limit=min(1.,64./max(.01,pixels));
    float4 c4=atlas.SampleGrad(smp,uv+offset,dx*limit,dy*limit);
    clip(c4.a-.414);
    return c4;
}
// Sun input already attenuated by the shadow map. Apply only to leaves.
// Thickness is a linear sample; constant .5 is the no-extra-sampler path.
float3 V20ThinSheet(float3 baseLinear,float3 normalWS,float3 toSun,float3 toView,float3 sunRGB,float thickness)
{
    float back=saturate(-dot(normalWS,toSun));
    float facing=saturate(dot(-toSun,toView));
    float scatter=.108+.13*facing*facing*facing;
    return baseLinear*float3(1.13,1.03,.75)*sunRGB*back*scatter*lerp(1.28,.72,saturate(thickness));
}
#endif
