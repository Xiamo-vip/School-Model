"""Small, memory-bounded support tiles from the validated 10 cm V18.1 terrain.
Read only a slab of the compressed master raster at a time. No Blender needed.
"""
import json, numpy as np, pathlib, zipfile, cv2, os, psutil
A=pathlib.Path(__file__).parent
P=A.parent
K=10;L=640;pad=32
X0=-672;Y0=-272
def tiles():
    cache=A/'cache';cache.mkdir(exist_ok=True)
    with zipfile.ZipFile(P/'mask.npz') as z,z.open('ids.npy')as inp:
        version=np.lib.format.read_magic(inp)
        (h,w),order,dt=np.lib.format.read_array_header_1_0(inp)
        assert (h,w)==(8160,11680) and str(dt)=='int32' and not order
        # One duplicate strip is retained for continuity of the distance transform.
        def read(rows):
            b=inp.read(rows*w*4)
            return np.frombuffer(b,dt).reshape(-1,w)
        strip=np.vstack((np.full((pad,w),-1,dt),read(L+pad)))
        for y in range(0,h,L):
            if y:
                strip=np.vstack((strip[-2*pad:],read(L)))
            spare=L+2*pad-len(strip)
            slab=np.pad(strip,((0,spare),(pad,L+pad)),constant_values=-1)
            for x in range(0,w,L):
                ids=slab[:,x:x+L+2*pad]
                if not (ids>0).any():continue
                margin=cv2.distanceTransform((ids>0).astype('uint8'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
                cm=np.minimum(margin*10,240).astype('uint8')
                np.savez_compressed(cache/('%02d_%02d.npz'%(x//L,y//L)),ids=ids,cm=cm)
            print('Y',y,'rssMB',round(psutil.Process().memory_info().rss/1e6),flush=True)
        assert not inp.read(1)
if __name__=='__main__':
    cv2.setNumThreads(1);tiles()
