"""Texture baking, 4 x 2 directions with chroma gutters. Input: bake_impostors.py output."""
from pathlib import Path
from PIL import Image
import numpy as np
from scipy.ndimage import distance_transform_edt
import json,cv2,sys
ridge='ridge' in sys.argv
V=Path(__file__).resolve().parent.parent;P=V.parent/'work/v20'/('bakeRidge' if ridge else 'bakeFinal');T=V/'Textures'
spec=json.loads((P/'camera.json').read_bytes())
for key,o in spec.items():
    buf=np.zeros((1024,2048,4),'uint8');box=[];areas=[]
    for i in range(8):
        a=np.array(Image.open(P/(key+'_'+str(i)+'.png')).convert('RGBA'))
        mask=a[:,:,3]>77;yy,xx=np.nonzero(mask)
        box.append(list(map(int,[xx.min(),yy.min(),xx.max(),yy.max()])))
        assert len(xx)>9000 and min(yy)>1 and max(yy)<510,(key,i,box[-1])
        areas.append(round(float(mask.mean()),5))
        # Carry the closest covered colour through the entire gutter; never premultiply base colour.
        idx=distance_transform_edt(~mask,return_distances=False,return_indices=True)
        rgb=a[idx[0],idx[1],:3].astype('f')*np.array([1.11,1.118,1.045])
        a[:,:,:3]=np.minimum(255,rgb).astype('uint8')
        y=i//4*512;x=i%4*512;buf[y:y+512,x:x+512]=a
    fn=key+'_Views.png'
    if (T/fn).exists():
        import shutil
        if not (P.parent/'bak'/fn).exists():shutil.copy2(T/fn,P.parent/'bak'/fn)
    temp=T/(key+'_baking.png');Image.fromarray(buf).save(temp,compress_level=6);temp.replace(T/fn)
    o['texture']=fn;o['coverage']=areas;o['crop_check']=box
    o['coverage_mips']=[round(float(np.quantile(cv2.resize(buf[:,:,3].astype('f')/255,(w,w//2),interpolation=cv2.INTER_AREA),1-np.mean(areas))),4)for w in (2048,1024,512,256,128,64,32)]
    print(key,round(o['width']/o['height'],2),round(min(areas),3),round(max(areas),3),o['coverage_mips'])
(T/('Uplands.json' if ridge else 'Impostors.json')).write_text(json.dumps(spec,ensure_ascii=False,indent=1),'utf8')
