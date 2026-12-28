"""Visual QA of the final spawn buffers, not representative renders."""
from scatter import *
def preview(filename,r,s,show_lawn=False):
    x0,y0,x1,y1=r
    h=round((y1-y0)*s);w=round((x1-x0)*s)
    def pixel(p):
        return np.stack((np.round((p[:,0]-x0)*s),np.round((y1-p[:,1])*s)),axis=1).astype('i')
    q=np.load(P/'points.npz')
    ids=np.load(P/'mask.npz')['ids']; typ=np.load(P/'ground.npz')['typ']
    src=ids[(y0-Y0)*K:(y1-Y0)*K,(x0-X0)*K:(x1-X0)*K]
    if s<K:src=src[::K//s,::K//s]
    img=cv2.resize(map_preview(src,typ),(w,h),interpolation=cv2.INTER_NEAREST)
    tree,existing=load_existing(json.loads((P/'data.json').read_bytes()))
    def dots(pts,size,color):
        near=pts[rect(pts,r)]
        xy=pixel(near)
        for pair in xy:cv2.circle(img,pair,max(1,round(size*s)),color,-1,lineType=cv2.LINE_AA)
    if show_lawn:
        pts=q['lawn'];sub=pts[rect(pts,r)]
        delta=np.array([[-.8,-.8],[.8,-.8],[.8,.8],[-.8,.8]])
        x,y=delta.T; a=sub[:,6:7]
        dx=sub[:,7:8]*(x*np.cos(a)-y*np.sin(a))
        dy=sub[:,7:8]*(x*np.sin(a)+y*np.cos(a))
        poly=np.round(pixel(sub)[:,None,:]+np.stack((dx,-dy),2)*s).astype('i')
        coverage=np.zeros((h,w),'uint8')
        for points in poly:cv2.fillConvexPoly(coverage,points,1)
        img[coverage==1]=[92,159,125]
        dots(pts,.045,(67,117,98))
    if s>3:dots(existing,.31,(111,124,113))
    for k,size,color in [('shrub',.56,(70,92,39)),('azalea',.47,(142,95,220)),('tussock',.175,(57,114,83)),('fern',.215,(91,89,24)),('flower',.106,(140,237,255))]:
        dots(q[k],size,color)
    if s>3:
        sub=tree[rect(tree,r)]
        dots(tree,.27,(31,42,63))
        for pair in pixel(sub):cv2.circle(img,pair,round(1.4*s),(72,102,64),1,lineType=cv2.LINE_AA)
    cv2.imencode('.png',img)[1].tofile(P/filename)
if __name__=='__main__':
    preview('reference.png',(97,66,154,127),20,True)
    preview('site.png',(X0,Y0,X0+W,Y0+H),1,False)
    preview('moxiang.png',(85,-143,174,-47),11,True)
