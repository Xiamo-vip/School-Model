"""Compact lookup table for selecting complete V20 planting islands by label."""
from pathlib import Path
import numpy as np,json,csv
A=Path(__file__).parent
if __name__=='__main__':
    q=dict(np.load(A/'points.npz'))
    g=dict(np.load(A/'groups.npz'))
    sites=json.loads((A/'plan.json').read_bytes())['sites']
    totals=[]
    with (A/'islands.csv').open('w',encoding='utf-8-sig',newline='')as fh:
        w=csv.writer(fh)
        w.writerow(('id','label','shrub','azalea','tussock','flower','fern','center_x','center_y','center_z','min_x','min_y','max_x','max_y'))
        for j,site in enumerate(sites):
            keys=('shrub','azalea','tussock','flower','fern')
            arrays=[q[k][g[k]==j,:3]for k in keys]
            positions=np.vstack(arrays)
            if not len(positions):continue
            counts=[len(p)for p in arrays]
            totals.append(counts)
            cent=positions.astype('d').mean(0);lo=positions.min(0);hi=positions.max(0)
            w.writerow((j,site['label'],*counts,*[round(float(v),3)for v in (*cent,*lo[:2],*hi[:2])]))
    assert np.array_equal(np.sum(totals,axis=0),[949,702,4925,9132,1190])
    print(len(totals),'groups exported')
