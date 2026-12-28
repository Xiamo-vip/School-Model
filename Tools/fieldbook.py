"""数据页的构建器。Python 3.11+，标准库；模板与数据均在 V20 中。"""
from pathlib import Path
import os, json, re, shutil, time
T=Path(__file__).resolve().parent
V=T.parent;R=V/'Reports';G=V/'Game';X=V/'Textures'
def read(p):return json.loads(p.read_bytes())
def source():
    taxa={}
    for line in (R/'植物素材来源.md').read_text('utf8').splitlines():
        if not line.startswith('|') or ' · `' not in line:continue
        parts=line.split('|')
        m=re.match(r'(.+?) · `(\w+)_(A(?:/B)?)`',parts[1])
        n=re.match(r'\[(.*?)\]',parts[2])
        if m and n:taxa[m.group(2)]=[m.group(1),n.group(1)]
    taxa.update(MassonPine=['马尾松','Pinus massoniana'],Schima=['木荷','Schima superba'],Sweetgum=['枫香','Liquidambar formosana'])
    return taxa
def data():
    atlas=read(X/'Impostors.json')|read(X/'Uplands.json')
    perf=read(R/'Performance.json')
    tags=source()
    q={r['name']:r for r in perf['assets']};bank={}
    records=read(G/'Planting.json')
    for key in sorted(atlas):
        _,nick,var=key.split('_')
        label,latin=tags[nick]
        item=atlas[key]
        stem=key+'_LOD0'
        cnt=sum(b['count']for b in records['batches'] if b['meshes'][0]==stem)
        sizes=[]
        for suffix in ('LOD0','LOD1','LOD2','LOD3','Impostor','Collision'):
            a=q[key+'_'+suffix]
            sizes.append([a[s]for s in ['triangles','blender_verts','render_verts','slots']]+[round(a[s]/1048576,4) for s in ['geometry_bytes','rgba8_mips','bc7_mips']])
        bank[key]=dict(cn=label+' '+var,latin=latin,zone=q[stem]['source'],px=item['width']/item['height'],height=round(item['height'],2),
            asset=item['texture'],n=cnt,levels=sizes,maps=q[stem]['textures'].split(';'))
        assert (X/item['texture']).is_file()
    assert len(tags)==27 and len(bank)==29 and sum(row['n'] for row in bank.values())==31991,(len(tags),len(bank))
    return bank
def understory():
    rows={a['name']:a for a in read(G/'Understory.json')['prototypes']};out=[]
    bits=read(G/'Planting.json')['batches']
    names={'Hydrangea':'绣球','Azalea':'春鹃','Loropetalum':'红花檵木','Evergreen':'常绿灌木','Croton':'变叶木','Hedge':'修剪绿篱',
       'Begonia':'四季秋海棠','Coreopsis':'金鸡菊','Iris':'鸢尾','Salvia':'一串红','Bellis':'雏菊','Trifolium':'车轴草','Taraxacum':'蒲公英',
       'Gazania':'勋章菊','Catharanthus':'长春花','Vinca':'蔓长春花','Ophiopogon':'麦冬','Carex':'苔草','Cynodon':'狗牙根草块','Sward':'短草加密层',
       'Acorus':'菖蒲','Miscanthus':'芒草','Nephrolepis':'肾蕨'}
    for k in names:
        group=0 if k in ('Hydrangea','Azalea','Loropetalum','Evergreen','Croton','Hedge') else 1 if k in ('Begonia','Coreopsis','Iris','Salvia','Bellis','Trifolium','Taraxacum','Gazania','Catharanthus','Vinca') else 2 if k in ('Ophiopogon','Carex','Cynodon','Sward') else 3
        for key,a in rows.items():
            if key.endswith('_LOD1') or key.split('_')[1]!=k:continue
            code=key.removesuffix('_LOD0').split('_')
            short=names[k]+(' '+code[2]if len(code)>2 else '')
            b=rows.get(key[:-1]+'1') if key.endswith('_LOD0') else None
            count=sum(z['count'] for z in bits if z['meshes'][0]==key)
            h=a['bounds'][1][1]-a['bounds'][0][1]
            out.append(dict(group=group,name=short,key=key,height=round(h,2),near=a['triangles'],far=b['triangles']if b else 0,slots=a['slots'],qty=count,verts=a['render_vertices']))
    assert len(out)==46 and len([z for z in out if z['far']])==26
    assert sum(z['qty']for z in out)==read(G/'Planting.json')['total']-31991
    return out
if __name__=='__main__':
    bank=data()
    payload=json.dumps(bank,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    out=(T/'fieldbook.template').read_text('utf8').replace('%%SPECIMENS%%',payload)
    out=out.replace('%%HERBS%%',json.dumps(understory(),ensure_ascii=False,separators=(',',':')))
    assert out.count('Tree_MassonPine_B_Views.png')==1 and '%%' not in out
    dest=V/'V20植被验收.html'
    if dest.exists():
        if dest.read_text('utf8')==out:print('Same HTML');quit()
        d=V.parent/'work/v20/bak';d.mkdir(parents=True,exist_ok=True)
        shutil.copy2(dest,d/('book.'+str(time.time_ns())+'.html'))
    tmp=dest.with_suffix('.tmp');tmp.write_text(out,encoding='utf8');os.replace(tmp,dest)
    print(dest,dest.stat().st_size, len(bank), 'variants')
