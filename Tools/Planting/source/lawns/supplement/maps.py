"""Vector symbols plotted from released XY and top-down terrain IDs, not a render."""
from site20 import *
from PIL import Image,ImageDraw,ImageFont
from zipfile import ZipFile
from functools import lru_cache
@lru_cache(None)
def font(s,b=False):
    return ImageFont.truetype('C:/Windows/Fonts/'+('msyhbd.ttc' if b else 'msyh.ttc'),s)
DARK='#193931';GREY='#52665A';PAPER='#F9F9F5';RULE='#D6DED3'
PALETTE=np.array([[232,232,224],[200,204,195],[102,157,178],[237,230,213],[240,239,230],[149,170,145],[186,207,157]],'uint8')
symbols=[
    ('tussock','麦冬与苔草','#819332',.151),
    ('fern','肾蕨','#187C80',.191),
    ('flower','野花','#FFD65E',.106),
    ('shrub','常绿灌木','#185339',.46),
    ('azalea','春鹃','#CE5679',.435)]
def terrain(x0,y0,x1,y1,scale,oriented):
    w=round((x1-x0)*scale);h=round((y1-y0)*scale)
    if oriented:
        uu,vv=np.meshgrid(np.arange(x0+.05,x1,.1),np.arange(y1-.05,y0,-.1))
        p=xy(np.c_[uu.ravel(),vv.ravel()])
        x0,y0,x1,y1=(np.floor(p[:,0].min()).astype(int),np.floor(p[:,1].min()).astype(int),np.ceil(p[:,0].max()).astype(int),np.ceil(p[:,1].max()).astype(int))
        stride=1
    else:stride=max(1,10//int(scale))
    wmin=(x0-X0)*K;wmax=(x1-X0)*K
    hmin=(y0-Y0)*K;hmax=(y1-Y0)*K
    arr=np.empty(((hmax-hmin)//stride,(wmax-wmin)//stride),'uint8')
    with ZipFile(P/'mask.npz')as f,f.open('ids.npy')as z:
        np.lib.format.read_magic(z)
        (H,W),_,dt=np.lib.format.read_array_header_1_0(z)
        for j in range(0,hmax,200):
            row=np.frombuffer(z.read(W*4*min(200,hmax-j)),dt).reshape(-1,W)
            if j+len(row)<=hmin:continue
            start=max(hmin,j);use=row[start-j+stride//2::stride,wmin+stride//2:wmax:stride]
            off=(start-hmin)//stride
            arr[off:off+len(use)]=np.where(use>0,6,-use).astype('uint8')
    if oriented:
        ij=np.floor((p-[x0,y0])*K).astype('i');arr=arr[ij[:,1],ij[:,0]].reshape(uu.shape)
    else:arr=arr[::-1]
    return Image.fromarray(PALETTE[arr]).resize((w,h),Image.Resampling.BILINEAR)
def map_area(output,title,subtitle,region,scale,num,unit,oriented=False):
    x0,y0,x1,y1=region
    plot=terrain(*region,scale,oriented)
    w,h=plot.size
    anchor=(40,139);a,b=anchor
    fg=Image.new('RGB',(w+2*a,h+b+102),PAPER)
    fg.paste(plot,anchor)
    d=ImageDraw.Draw(fg)
    def label(at,text,size=16,ink=DARK,bold=False,anchor='la'):
        d.text(at,text,font=font(size,bold),fill=ink,anchor=anchor)
    def outside(p):return uv(p) if oriented else p[:,:2]
    def screen(p):
        q=outside(p)
        select=(q[:,0]>x0)&(q[:,0]<x1)&(q[:,1]>y0)&(q[:,1]<y1)
        return (q[select]-[x0,y1])*[scale,-scale]+anchor,select
    def circles(p,color,radius,rmin=1.1,k=None):
        xy0,sel=screen(p)
        r=p[sel,7]*radius*scale if k else np.full(len(xy0),radius*scale)
        r=np.maximum(r,rmin)
        for (x,y),s in zip(xy0,r):
            rim='#FEFDE8' if k in ('shrub','azalea')and scale>=10 else None
            d.ellipse((x-s,y-s,x+s,y+s),fill=color,outline=rim,width=1)
        return len(xy0)
    if oriented:
        tree,shrubs,herbs=oldlayers()
        circles(herbs,'#8CAC77',.061)
        circles(shrubs,'#758572',.34)
        circles(tree,'#604837',.23)
    placed=dict(np.load(A/'points.npz'))
    totals={}
    for k,l,c,r in symbols:
        totals[k]=circles(placed[k],c,r,1.8 if k in ('shrub','azalea')else 1.0,k)
    label((a,20),'HANJIANG     /     V20                                  '+num+'    PLANTING PLAN',14,GREY,True)
    label((a,47),title,32,DARK,True)
    label((a,99),subtitle,17,GREY)
    label((w+a,26),'图幅内新增',16,GREY,False,'ra')
    label((w+a,53),'{:,} 株灌木  ·  {:,} 簇草花与蕨类'.format(sum(totals[k]for k in ('shrub','azalea')),sum(totals[k]for k in ('fern','tussock','flower'))),22,DARK,True,'ra')
    label((w+a,99),'上方为湖侧' if oriented else '上方为世界坐标 +Y',16,GREY,False,'ra')
    d.rectangle((a,b,w+a,h+b),outline=RULE,width=1)
    X=a;Y=h+b+32
    for k,l,c,r in symbols[3:]+symbols[:3]:
        d.ellipse((X,Y-7,X+14,Y+7),fill=c)
        label((X+24,Y-1),l,17,DARK,False,'lm')
        X+=150
    if oriented:
        for l,c in [('原灌木','#758572'),('乔木根部','#604837')]:
            d.ellipse((X,Y-6,X+12,Y+6),fill=c)
            label((X+21,Y-1),l,16,GREY,False,'lm');X+=125
    X=w+a-unit*scale;d.line((X,Y,w+a,Y),fill=DARK,width=2)
    for xx in [X,w+a]:d.line((xx,Y-4,xx,Y+4),fill=DARK,width=2)
    label((X-14,Y-1),str(unit)+' m',15,DARK,False,'rm')
    label((a,Y+30),'实测地表布点图，不代表最终冠幅及开花颜色。数量按本图边界统计，未计相机遮挡、距离剔除和原有植被。',16,GREY)
    fg.save(A/output)
    print(output,totals,rss(),flush=True)
if __name__=='__main__':
    map_area('islands.png','林下花境  /  参考图 2','前景观赏草带在主路前收边。榉树下方以春鹃短弧呼应樱花，中央保留连续短草面。',(-28,-2,33,50),24,'01',5,True)
    map_area('lake.png','叠翠湖  /  两岸草坪','湖侧花境依托既有树群，避开驳岸、步道、桥面与读书台。',(-185,-80,185,165),4,'02',25)
    map_area('campus.png','校园  /  补植范围','优先补足湖区与主游线，球场、校前轴线与近景庭院保留开敞。',(-672,-272,496,544),1,'03',100)
