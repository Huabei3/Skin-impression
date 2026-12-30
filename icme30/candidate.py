"""Produce a new GT directory from MATLAB named rows. Never edit the old books."""
import csv, json, hashlib, gzip, sys, math, re
from pathlib import Path
from collections import Counter
from scipy.io import loadmat
import openpyxl

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def near(a,b):
    return a is not None and b is not None and abs(a-b)<=1e-5

def named(p):
    fits={}
    for r in csv.DictReader(p.open(encoding='utf-8-sig')):
        f=Path(r['fit'])
        key=f.parts[-3]+'_'+r['scene']
        if key in fits or not r['scene'].startswith(f.parts[-5]):
            raise ValueError(key)
        fits[key]=r
    return fits

def generate(gt,work,history,out):
    fits=named(work/'native.csv')
    splits={}
    for p in history.glob('center_*.json.gz'):
        for k,v in json.load(gzip.open(p))[1].items():
            if k in splits: raise ValueError(k)
            splits[k]=v[:2]
    points={r[0]:list(map(float,r[1:])) for r in list(csv.reader((work/'lab_point_by_name.csv').open(encoding='utf-8-sig')))[1:]}
    assert len(points)==len(splits)==23100
    out.mkdir()
    hashes={}
    refs={}
    def writer(name,header):
        f=(out/(name+'.csv')).open('w',newline='',encoding='utf-8-sig')
        w=csv.writer(f);w.writerow(header.split());return w
    mapping=writer('source_mapping','book sheet row key race split fit par_row labNscore point score L old_a old_b new_a new_b status')
    diff=writer('gt_cell_diff','book sheet cell key old new')
    errors=writer('exceptions','book key reason')
    summary=Counter()
    for p in sorted(gt.glob('toMax_gt*.xlsx')):
        attr=p.stem[9:] or '01Preference'
        hashes[str(p)]=sha(p)
        wb=openpyxl.load_workbook(p)
        seen=set()
        for ws in wb:
            for cells in ws.iter_rows(min_row=2,max_col=5):
                k,s,l,a,b=[c.value for c in cells]
                if not k:continue
                scene,pt=k.rsplit('_',1);i=int(pt)
                assert k not in seen and ws.title==scene[:4] and 1<=i<=33
                seen.add(k)
                race,sp=splits[k]
                key=attr+'_'+scene
                r=fits.get(key,{})
                status='missing_score' if s is None else 'unverified'
                if r:
                    fit=Path(r['fit'])
                    lab=fit.parents[1]/'labNscore'/('labNscore_group'+scene+'.mat')
                    if key not in refs:
                        m=loadmat(lab,simplify_cells=True)
                        row=int(r['row'])
                        if str(fit) not in hashes:hashes[str(fit)]=sha(fit)
                        hashes[str(lab)]=sha(lab)
                        ab=loadmat(fit,variable_names=['par_all'])['par_all'][row-1,3:5]
                        assert all(near(float(r[t]),v) for t,v in zip('ab',ab))
                        refs[key]=[row,*ab,float(m['average_bf'].flat[0]),m['p_group'].flatten().tolist(),m['lab_group'].tolist()]
                    row,x,y,L,S,P=refs[key]
                    if s is not None:
                        if not near(s,S[i-1]) or not near(l,L):status='score_or_L'
                        elif not all(map(math.isfinite,[x,y])):status='nonfinite'
                        else:
                            status='verified'
                            for cell,v in zip(cells[3:],(x,y)):
                                if not near(cell.value,v):
                                    diff.writerow([p.name,ws.title,cell.coordinate,k,cell.value,v])
                                    cell.value=float(v);status='fixed'
                        if not all(near(t,u) for t,u in zip(points[k],P[i-1])):
                            errors.writerow([p.name,k,'original_lab'])
                if status not in ('verified','fixed'):errors.writerow([p.name,k,status])
                summary[p.stem,race,scene[3],sp,status]+=1
                mapping.writerow([p.name,ws.title,cells[0].row,k,race,sp,r.get('fit'),r.get('row'),lab if r else '',i,s,l,a,b,cells[3].value,cells[4].value,status])
        assert seen==splits.keys()
        wb.save(out/p.name)
        hashes[str(out/p.name)]=sha(out/p.name)
        print(p.name,Counter({t:sum(v for j,v in summary.items() if j[0]==p.stem and j[-1]==t) for t in set(j[-1] for j in summary)}),flush=True)
    w=writer('impact','book race mode split status count')
    w.writerows([*j,v] for j,v in summary.items())
    with gzip.open(out/'fit.json.gz','wt') as f:json.dump([{},refs],f)
    for p in [work/'native.csv',work/'lab_point_by_name.csv',*Path(__file__).parent.glob('*.m'),Path(__file__),*history.glob('center_*.json.gz')]:hashes[str(p)]=sha(p)
    (out/'manifest.json').write_text(json.dumps(dict(argv=sys.argv,sha256=hashes),indent=2))

if __name__=='__main__':
    generate(*[Path(x).resolve() for x in sys.argv[1:]])
