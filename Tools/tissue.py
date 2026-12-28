"""Sub-centimetre tissue atlas for the optional Blender close rig. No third party pixels.
R: lamina veins / G: radiating petal striae / B: irregular cuticle variation.
Only called once per session; stored inside the .blend. No runtime procedural noise."""
from pathlib import Path
import numpy as np
def data(n=512):
    v,u=np.meshgrid(*([np.linspace(.5/n,1.-.5/n,n,dtype='f')]*2),indexing='ij')
    x=u-.5;y=v
    rng=np.random.default_rng(2081569)
    noise=rng.normal(.0,.022,(n,n))
    x0=x+.005*np.sin(17*y)*np.sin(y*3.14)
    rib=np.exp(-(x0/(.009+.018*(1.-y)))**2)
    vein=np.zeros_like(x);fine=np.zeros_like(x)
    for i in range(9):
        a=.092+i*.095
        t=y-a-np.abs(x0)*(.53-.084*np.sin(i*.733)+.33*y)-.054*x0-.055*x0*x0
        vein=np.maximum(vein,np.exp(-(t/.006)**2))
        fine+=.64*np.exp(-((t-.026)/.0027)**2)+.43*np.exp(-((t-.063)/.0028)**2)
    edge=(np.abs(x0)*1.97)**2.1
    rash=np.sin(184*x + 4.13*np.cos(y*21.126))*.013+noise
    r=.38+.41*rib+.17*vein+.10*fine+.11*y+.081*edge+.036*np.sin(41*y+24*x)+rash
    phi=x/(.5+.59*y)+.012*np.sin(y*37.+x*14.)
    grain=np.sin(86*phi)*.047+np.sin(212*phi+2.347*y)*.059+np.sin(31*phi)*.037
    g=.37+.213*y+grain*.92+noise*1.4+np.cos(y*120.+x*85.)*.013
    cf=.59*r+.31*g+noise*1.46+.08*np.sin(x*20.+np.cos(y*43.))
    return np.stack((r,g,cf,np.ones_like(x)),axis=-1).clip(.001,.999).astype('f')
def duotone():
    import bpy
    d=bpy.data
    key='V20 | Pulse • 叶肉与花脉'
    im=d.images.get(key)
    if not im:
        n=512
        im=d.images.new(key,width=n,height=n,alpha=False,float_buffer=False,is_data=True)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(data(n).ravel());im.update()
        im.file_format='PNG';im.filepath_raw='//Textures/Pulse.png'
        im.pack()
    return im
def feed(nt,src,flower,principled):
    def shader(k,x,y):
        node=nt.nodes.new('ShaderNode'+k);node.location=(x,y);return node
    w=nt.links.new
    tex=shader('TexImage',-891,-401);tex.image=duotone();tex.extension='EXTEND'
    sep=shader('SeparateColor',-581,-413);w(tex.outputs[0],sep.inputs[0])
    grade=shader('Math',-283,-420);grade.operation='MULTIPLY_ADD'
    grade.inputs[1].default_value=.58 if flower else .86;grade.inputs[2].default_value=.80 if flower else .572
    w(sep.outputs[1 if flower else 0],grade.inputs[0])
    tint=shader('MixRGB',-115,440);tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1.
    w(src,tint.inputs[1]);w(grade.outputs[0],tint.inputs[2])
    rough=shader('Math',-300,-710);rough.operation='MULTIPLY_ADD'
    rough.inputs[1].default_value=-.24;rough.inputs[2].default_value=.784 if flower else .737
    w(sep.outputs[2],rough.inputs[0]);w(rough.outputs[0],principled.inputs['Roughness'])
    return tint.outputs[0]
