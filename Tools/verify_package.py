"""Verify the V20 package. Python >=3.11 stdlib, read only. No external dependencies."""
from pathlib import Path
import collections,hashlib,json,struct,sys
V=Path(__file__).resolve().parent.parent
def need(value,tag):
    if not value:raise SystemExit('CHECK_FAILED: '+str(tag))
def sha(file):
    with file.open('rb')as src:return hashlib.file_digest(src,'sha256').hexdigest()
def read(file):return json.loads(file.read_bytes())
def package():
    index=V/'SHA256SUMS.txt'
    seen=set();total=0
    for line in index.read_text('utf-8-sig').splitlines():
        if not line:continue
        key,rel=line.split('  ',1);f=(V/rel).resolve()
        need(f.is_relative_to(V) and f.is_file()and f not in seen,rel)
        need(sha(f)==key,rel);seen.add(f);total+=f.stat().st_size
    need({V/n for n in ['Campus.blend','Vegetation_v20.blend','Game/Planting.bin','Game/Trees.glb','Tools/RootSeats.json','ROLLBACK.sh','VERIFICATION.txt','V20植被验收.html','Reports/实测.md','Game/Site.glb','Game/Engine/Start.cmd','Game/TexturesDX/Bindings.json']}<=seen,'core files')
    print('V20_CHECKSUMS_OK',len(seen),total)
def keydata():
    G=V/'Game';R=V/'Reports'
    md=read(V/'DIFF_FILE.json');audit=read(R/'Preservation.json')
    need(md['modified_sha256']==sha(V/'Campus.blend')==audit['sha256'],'master')
    need(not any(audit['mismatches'].values()) and not audit['visibility_leaks'],'preserved')
    for name,rec in read(R/'Players.json').items():need(sha(V/name)==rec['sha256'] and rec['source']=='//Campus.blend',name)
    need(sha(V/'V20植被验收.html')==read(R/'Fieldbook.json')['sha256'],'gallery')
    seen={};taxa=collections.defaultdict(set)
    for base in ['Trees','Hills','Understory','LakeEast']:
        model=G/(base+'.glb');report=read((R if base=='LakeEast' else G)/(base+'.json'))
        kh=read(R/(base+'_glb_Khronos.json'))
        need(sha(model)==report['sha256']==kh['sha256'],base)
        need(not(kh['issues']['numErrors'] or kh['issues']['numWarnings']),base)
        with model.open('rb')as f:
            magic,ver,count,js,kind=struct.unpack('<4sIIII',f.read(20))
            need(magic==b'glTF'and ver==2 and count==model.stat().st_size and kind==0x4e4f534a,base)
            doc=json.loads(f.read(js))
        if base=='LakeEast':
            need('EXT_mesh_gpu_instancing' in doc['extensionsUsed'] and report['instances']==7717,base)
            continue
        need(doc['scenes'][0]['name']=='AssetLibrary',base)
        nodes=[doc['nodes'][index]for index in doc['scenes'][0]['nodes']]
        need(len(nodes)==len(doc['meshes'])and len(set(n['mesh']for n in nodes))==len(nodes),base+' nodes')
        need(all(not {'scale','rotation','translation','matrix'}.intersection(n) and n['name']==doc['meshes'][n['mesh']]['name']for n in nodes),base+' pivots')
        for material in doc['materials']:
            mode=material.get('alphaMode','OPAQUE')
            need(mode=='OPAQUE' or (mode=='MASK' and material['doubleSided'] and material['alphaCutoff'] in (.34,.414)),base+' foliage mask')
        table={a['name']:a for a in report['prototypes']}
        need({a['name']for a in doc['meshes']}==set(table),base+' table')
        for m in doc['meshes']:
            key=m['name'];ref=table[key];parts=m['primitives']
            size=lambda i:doc['accessors'][i]['count']
            need(not ref['uv_faults']and not ref['zero_triangles'] and not ref['root_motion'],key)
            need(sum(size(p['indices'])for p in parts)==3*ref['triangles'],key+' triangles')
            need(sum(size(p['attributes']['POSITION'])for p in parts)==ref['render_vertices'],key+' vertices')
            for a in parts:
                if not key.endswith('_Collision'):
                    need({'POSITION','NORMAL','TANGENT','TEXCOORD_0','_WIND'}<=a['attributes'].keys(),key+' attributes')
                    attr=doc['accessors'][a['attributes']['_WIND']]
                    need(attr['type']=='VEC4' and attr['componentType']==5126 and attr['count']==size(a['attributes']['POSITION']),key+' wind stream')
            if base!='Understory':
                tax,lod=key.rsplit('_',1);taxa[tax].add(lod)
            need(key not in seen,key);seen[key]=ref
    need(len(seen)==246 and len(taxa)==29 and all(t==set(('LOD0','LOD1','LOD2','LOD3','Impostor','Collision'))for t in taxa.values()),'tiers')
    raw=read(G/'Planting.json')
    need(sha(G/'Planting.bin')==raw['hash']==md['stream']['hash']==read(R/'RootParity.json')['stream'],'instance hash')
    for v in raw['batches']:
        for k in [*v['meshes'],v.get('collision'),v.get('microLayer')]:
            if k:need(k in seen,k)
    need(raw['total']==287650+raw['kinds']['weave']==sum(q['count']for q in raw['batches']),'planting')
    slope=read(R/'SlopeReadback.json');src=V/'Tools/Weave'
    need(slope['manifest']==sha(src/'layout.json') and slope['points']==sha(src/'plants.npz') and slope['bank_table']==sha(src/'bank.npz'),'slope tables')
    need(slope['near']['samples']==slope['far']['samples'] and slope['bank']['samples']+slope['near']['samples']==raw['kinds']['weave'],'slope instances')
    need(sum(v['removed']for v in slope['archive'])==audit['slope_layout']['hidden_faces'] and len(audit['terrain_material'])==129,'archive faces')
    need(audit['root_seating']['verified']==read(R/'RootParity.json')['verified']==read(R/'MCP.json')['live_anchor_parity']['checked'],'anchors')
    for lib,asset in [('Viewer','Trees'),('Lake','LakeEast')]:
        P=G/lib;manifest=read(P/'QA/Hashes.json')
        need(sha(G/(asset+'.glb'))==manifest['asset_sha256'],lib)
        for key in ('files','evidence','runtime'):
            for path,digest in manifest.get(key,{}).items():
                f=((P if key=='runtime'else P/'QA')/path).resolve()
                need(f.is_relative_to(G) and digest==sha(f),path)
    # Cross-check the run receipts against the inputs instead of trusting
    # the mere presence of a file or a successful Blender exit.
    T=V/'Tools';E=G/'Engine';D=G/'TexturesDX'
    site=read(R/'Site.json');kh=read(R/'Site_glb_Khronos.json')
    need(site['sha256']==kh['sha256']==sha(G/'Site.glb') and site['source']==audit['sha256'],'site')
    need(kh['info']['totalTriangleCount']==site['triangles'] and kh['info']['totalVertexCount']==site['vertices'],'site geometry')
    need(kh['issues']['numErrors']==kh['issues']['numWarnings']==0 and not kh['issues']['truncated'],'site glTF')
    for name,h in site['scripts'].items():need(sha(T/name)==h,name)
    imported=read(R/'Reimport.json')
    need(sum(x['objects']for x in imported.values())==len(seen) and all(not x['failures'] and not x['missing']for x in imported.values()),'re-import')
    perf=read(R/'Performance.json')
    need(len(perf['assets'])==len(seen) and len(perf['atlases'])==53,'mesh and image totals')
    for name,im in perf['atlases'].items():need(sha(V/'Textures'/name)==im['sha256'],name)
    for asset in perf['assets']:
        rec=seen[asset['name']]
        need(all(asset[k]==rec[k] for k in ('triangles','geometry_bytes','slots')) and asset['render_verts']==rec['render_vertices'],asset['name'])
    budgets={'LOD0':(15000,30000,2),'LOD1':(6000,12000,2),'LOD2':(2000,5000,2),'LOD3':(300,1000,2),'Impostor':(2,2,1),'Collision':(28,28,0)}
    for t in taxa:
        for level,(lo,hi,n)in budgets.items():
            rec=seen[t+'_'+level];need(lo<=rec['triangles']<=hi and rec['slots']==n,t+' '+level)
    mapping=read(D/'Bindings.json')
    need(sha(D/'LeafLayer.bin')==mapping['layers']['sha256'] and set(mapping['viewFirst'])==set(taxa),'array layers')
    tex=read(R/'TexturesGPU.json')
    for k,h in tex['sources'].items():need(sha((D if k=='dds.mjs' else T)/k)==h,k)
    need(len(tex['files'])==25 and sum(v['payload'] for v in tex['files'].values())==tex['payload']==181762480,'compressed bytes')
    for k,task in tex['files'].items():
        coverage=read((D/k).with_suffix('.json'))
        need(sha(D/k)==task['sha256']==coverage['sha256'] and coverage['payload']==task['payload'],k)
        need(task['probes']==11*task['layers']*task['mips'],k+' probes')
    need(sum(v['probes']for v in tex['files'].values())==tex['texel_probes']==38720,'texel count')
    hls=read(R/'HLSL.json');cpu=read(R/'WindMotion.json');gpu=read(R/'WindGPU.json');sub=read(R/'Submission.json')
    need(sha(E/'V20Foliage.hlsl')==hls['sha256']==sub['shader']==cpu['shader'],'wind HLSL')
    for n,h in hls['arrays'].items():need(sha((E if n=='ShaderCheck.hlsl'else D)/n)==h,n)
    need(len(hls['tests'])==6 and all(t['compiled_bytes']>0 and not t['log']for t in hls['tests']),'SM5')
    need(sha(T/'WindAnchors.npz')==gpu['pinFile'] and gpu['uniqueAnchors']==cpu['contacts']==36404,'leaf pins')
    need(gpu['glb']==cpu['glb'] and gpu['placements']==sub['stream']==raw['hash'],'wind + placement')
    for k,h in gpu['glb'].items():need(sha(G/(k+'.glb'))==h,k)
    for k,h in gpu['source'].items():need(sha(V/k)==h,k)
    for name in ('static','normal','gust'):
        s=gpu[name]
        need(s['maxRootDisplacementM']==0 and s['worldOverPointFiveMm']==0 and s['maxWorldGapMm']<.5,'wind '+name)
    need(sub['source']==sha(E/'instances.mjs') and sub['calibration']==sha(E/'LodErrors.json') and set(sub['models'])==set(taxa),'SSE')
    import csv
    with (R/'SSE.csv').open('r',encoding='utf-8-sig',newline='')as file:
        all_pairs={(row['name'],int(row['azimuth']),int(row['from_level']),int(row['to_level']))for row in csv.DictReader(file)}
    need(all_pairs=={(n,a,b,b+1)for n in taxa for a in range(0,360,45) for b in range(4)},'SSE 8 views × 4 transitions')
    bench=read(R/'CampusGPU.json')
    for k,h in bench['sources'].items():need(sha(V/k)==h,k)
    need(len(bench['route'])==len(bench['depth'])==len(sub['frames'])==78,'camera count')
    for a,b,c in zip(bench['route'],bench['depth'],sub['frames']):
        need(a['name']==b['camera']==c['camera'] and a['expectedSections']==c['drawCalls'] and a['mainTriangles']==c['triangles'],'draw '+a['name'])
        need(a['plantDraws']==c['drawCalls']-max(0,a['arraySheets']-1) and a['plantRows']==c['visibleRoots'],'queue '+a['name'])
        need(b['changed']==0 and b['peak']==0,'depth '+a['name'])
    for k,v in bench['captures'].items():need(sha(R/('GPU_'+k+'.jpg'))==v['sha256'],k)
    need(bench['wind']['staticMatches'] and bench['wind']['changedBy12']>0 and len(bench['day']['timings'])==64,'runtime')
    tour=read(R/'Tour.json')
    for n,h in tour['sources'].items():need(sha((T if n=='test_tour.py'else E)/n)==h,n)
    need(len(tour['draws'])==14 and len(tour['layout'])==7 and not tour['errors'] and not tour['external_requests'],'tour')
    for n,v in tour['draws'].items():need(sha(R/('Tour_'+n+'.jpg'))==v['digest'],'tour '+n)
    book=read(R/'Fieldbook.json')
    need(len(book['layouts'])==5 and all(v['overflow']==0 and v['herbs']==46 and not v['errors'] and not v['failed_requests'] for v in book['layouts']),'catalog')
    shots=read(R/'FrameChecks.json');pair=read(R/'ContactCameras.json')
    need(shots['helper']==sha(T/'render_campus.py') and shots['source']==audit['sha256']==pair['V20']['source'] and shots['base']==md['base_sha256']==pair['V18_1']['source'],'camera inputs')
    need(len(shots['frames'])==16 and len(shots['screens'])==6 and len(shots['comparisons'])==16,'render count')
    for key in ['frames','comparisons','screens','other']:
        for rel,item in shots[key].items():
            f=V/'Views'/rel
            need(sha(f)==item['sha256'] and f.stat().st_size==item['bytes'],rel)
            with f.open('rb')as fh:
                header=fh.read(24)
                need(header.startswith(b'\x89PNG\r\n\x1a\n') and list(struct.unpack('>II',header[16:24]))==item['dimensions'],rel+' pixels')
    for cam in pair['V20']['cameras']:
        first=pair['V18_1']['cameras'][cam];next_cam=pair['V20']['cameras'][cam]
        need(all(first[k]==next_cam[k]for k in ('matrix','lens','far')),cam)
        for label in pair:need(pair[label]['cameras'][cam]['sha256']==shots['comparisons']['Contact/'+label+'_'+cam+'.png']['sha256'],cam)
    receipt=read(R/'Costs.json')
    for k,h in receipt['sums'].items():need(sha(V/k)==h,k)
    need(len(receipt['frames'])==len(bench['route']),'prototype camera count')
    for cost,run in zip(receipt['frames'],bench['route']):
        groups=cost['groups'].values()
        need(cost['name']==run['name'] and sum(q['triangles']for q in groups)==run['mainTriangles'] and sum(q['calls']for q in groups)==run['plantDraws'],'costs '+run['name'])
    need(sum(q['calls']for q in receipt['all'].values())==sum(q['plantDraws']for q in bench['route']),'calls')
    need(sum(q['triangles']for q in receipt['all'].values())==sum(q['mainTriangles']for q in bench['route']),'triangles')
    anchor=read(R/'MCP.json')['live_anchor_parity']
    need(not anchor['missing'] and anchor['sha256_RootSeats']==sha(T/'RootSeats.json') and anchor['layout_sha256']==slope['manifest'],'MCP anchors')
    need(all(v['matches']for v in anchor['mask_sources'].values()) and anchor['max_error_metres']==0,'MCP ground')
    maps=read(R/'SourceMaps.json')
    sources=[f for a in maps['sources'] for f in a['files']]
    need(len(maps['sources'])==18 and len({s['source_url']for s in sources})==len(sources)==66,'source counts')
    need(all(f['verified'] and f['md5_official']==f['md5_local']for f in sources),'recorded source checks')
    for n,v in read(R/'PinChecks.json')['sha'].items():need(gpu['glb'][n]==v,n+' anchor source')
    need(all(im['normal_error']<1e-5 and im['tangent_dot_error']<1e-5 and im['root_max']==0 for im in perf['assets']),'vertex bases')
    need(all(len(v['warnings'])==0 for v in read(R/'Profiles.json')),'node warnings')
    for tax in taxa:
        b=seen[tax+'_LOD0']['bounds']
        for j in [1,2,3]:
            c=seen[tax+'_LOD'+str(j)]['bounds']
            need(max(abs(c[side][k]-b[side][k])for k in range(3) for side in (0,1))<1e-6,tax+' extents')
        z=seen[tax+'_Impostor']['bounds']
        need(all(abs(b[i][1]-z[i][1])<1e-6 for i in (0,1)),tax+' sprite')
    print('V20_RUNTIME_OK',len(bench['route']),len(tour['draws']),tex['texel_probes'],len(all_pairs))
    print('V20_ASSETS_OK',len(seen),len(taxa),raw['total'])
if __name__=='__main__':
    keydata()
    if '--core' not in sys.argv:package()
