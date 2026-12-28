"""Generate sRGB PNG thumbnails from the finished AgX stills using Blender.
blender -b --factory-startup -P Cinematography/web.py -- output renders/web
No Filmic/AgX conversion is applied a second time.
"""
import bpy,sys,os,json
from pathlib import Path

def export(src,dst):
    s=bpy.context.scene
    s.view_settings.view_transform='Standard'
    s.view_settings.look='None'
    s.view_settings.exposure=0
    s.view_settings.gamma=1
    s.render.dither_intensity=0.0
    cfg=s.render.image_settings
    cfg.file_format='PNG';cfg.color_mode='RGB';cfg.color_depth='8';cfg.compression=58
    dst.parent.mkdir(exist_ok=True,parents=True)
    im=bpy.data.images.load(str(src),check_existing=False)
    try:
        assert tuple(im.size)==(3840,2160)
        im.scale(1280,720)
        stage=dst.with_name(dst.stem+'.tmp.png')
        im.save_render(str(stage),scene=s)
        stage.replace(dst)
    finally:
        bpy.data.images.remove(im)
    print("PREVIEW",dst.name,dst.stat().st_size,flush=True)

if __name__=='__main__':
    src,dst=map(lambda p:Path(p).resolve(),sys.argv[sys.argv.index('--')+1:][:2])
    assert src!=dst
    for key in json.loads(Path(__file__).with_name('shots.json').read_text(encoding='utf8')):
        export(src/(key+'.png'),dst/(key+'.png'))
