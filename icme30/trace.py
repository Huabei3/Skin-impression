"""Run from a separate audit directory. No training, no model or checkpoint is created.
python -B trace_train_loading.py collect [--jobs 4]
python -B trace_train_loading.py pack
"""
import os, sys, json, csv, gzip, math, tempfile, hashlib, argparse, subprocess, concurrent.futures
from pathlib import Path
from unittest.mock import patch
BASE=Path(os.environ["TRACE_OUT"]).resolve()
BASE.mkdir(exist_ok=True)
GT=Path(os.environ["TRACE_GT"]).resolve()
DATA=Path(os.getenv("DEEPSKIN_DATA","/root/autodl-tmp")).resolve()
REPO=Path(os.getenv("DEEPSKIN_CODE",str(DATA/"deepskin_module"))).resolve()
RACES=("AS","CA","SA","AF")
PROFILES=("center","inputs")
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,obj):
    tmp=p.with_suffix(".partial")
    with gzip.open(tmp,"wt",encoding="utf-8",compresslevel=3) as f:
        json.dump(obj,f,ensure_ascii=False,default=float)
    tmp.replace(p)
def job(prof,race):
    os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
    sys.path.insert(0,str(REPO))
    os.chdir(REPO)
    from predict_p import train, trainer
    from predict_p.data import dataset
    import numpy as np
    import torch
    torch.set_num_threads(1)
    assert trainer.create_data_loaders is dataset.create_data_loaders
    entry=Path(train.__file__)
    class FinishedBeforeModel(Exception): pass
    def stop(*args,**kwargs):
        raise FinishedBeforeModel()
    def forbidden(*args,**kwargs):
        raise RuntimeError("Training is forbidden in this audit")
    record={}
    def capture(cfg):
        assert Path(cfg["OUTPUT_DIR"]).resolve().is_relative_to(temp)
        if os.getenv("TRACE_LIGHT"):cfg["SPLIT_EXPORT_PATH"]=None
        loaders=dataset.create_data_loaders(cfg)
        record.update(cfg=cfg,loaders=loaders)
        return loaders
    with tempfile.TemporaryDirectory(prefix="isolated_",dir=BASE) as t:
        temp=Path(t)
        os.environ['TMPDIR']=t
        tempfile.tempdir=t
        argv=[str(entry),"--model-variant","v3","--split-mode","legacy","--race",race,
              "--multi-head-loss-mask","--data-root",str(DATA),"--output-root",t,
              "--gt-excel",str(GT/"toMax_gt.xlsx"),"--exp-name","ICME_ablation_lab_center_v3",
              "--num-workers","4","--batch-size","16","--seed","666","--rgb-backbone","simple_cnn",
              "--global-backbone","simple_cnn","--ablation-lab-center","--lab-point-csv",str(Path(os.environ["TRACE_POINTS"]))]
        if prof=="inputs":
            argv+=["--skin-mask-pool","--ablation-lab-vec"]
        # The loader is called with the original config, including the original built-in exports.
        with patch.object(sys,"argv",argv), patch.object(trainer,"create_data_loaders",capture), \
             patch.object(trainer,"create_model",stop),patch.object(trainer.Trainer,"train",forbidden), \
             patch.object(trainer.Trainer,"test",forbidden):
            try: train.main()
            except FinishedBeforeModel: pass
            else: raise RuntimeError("No stop at create_model")
        cfg=record["cfg"]
        attrs=cfg["ATTRIBUTE_HEAD_NAMES"]
        files=[Path(cfg["GT_EXCEL_PATH"]),Path(cfg["LAB_POINT_CSV"])]
        files.extend(Path(cfg["ATTRIBUTE_GT_DIR"])/("toMax_gt_"+a+".xlsx") for a in attrs)
        files.extend(REPO/"predict_p"/x for x in ["train.py","trainer.py","data/dataset.py","config.py","b1_options.py"])
        meta=dict(split_export=cfg['SPLIT_EXPORT_PATH'],argv=argv,attrs=attrs,hashes={str(p):digest(p) for p in files},score_master=str(files[0]),
                  point=str(files[1]),gt_dir=cfg['ATTRIBUTE_GT_DIR'],samples=[],flags={k:cfg.get(k,False) for k in
                  ("PRIOR_SKIN_MASK_POOL","ABLATION_LAB_VEC","ABLATION_LAB_CENTER","MULTI_HEAD","LAB_DELTA_CHANNELS")})
        assert bool(meta["flags"]["PRIOR_SKIN_MASK_POOL"])==(prof=="inputs")
        assert bool(meta["flags"]["ABLATION_LAB_VEC"])==(prof=="inputs")
        assert meta["flags"]["ABLATION_LAB_CENTER"] and meta["flags"]["MULTI_HEAD"]
        data={}
        for sp,dl in zip(("train","val","test"),record["loaders"]):
            ds=dl.dataset
            assert list(ds._attr_names)==attrs
            assert ds._skin_mask_pool==(prof=="inputs")
            meta['mask_root']=str(ds._mask_root)
            # Only one actual __getitem__ probe per split. Do not iterate the training sampler.
            sample=ds[0]
            item=ds.data_items[0]
            for field in ("attribute_scores","attribute_lab","attribute_mask","lab_point"):
                np.testing.assert_allclose(sample[field].numpy(),item[field],atol=1e-5,rtol=0,equal_nan=True)
            assert ("skin_mask" in sample)==ds._skin_mask_pool
            meta["samples"].append([sp,item["original_name"],str(list(sample["face_rgb"].shape)),str(list(sample["global_rgb"].shape)),str(list(sample['skin_mask'].shape)) if 'skin_mask' in sample else 'off'])
            for it in ds.data_items:
                k=it["original_name"]
                if k in data:raise ValueError("duplicate "+k)
                data[k]=[race,sp,it["face_rgb_path"],it["global_rgb_path"],it.get("mask_path",""),
                         it["lab_point"],[it["preference_score"],it["preference_L"],*it["preference_center"]],
                         it["attribute_scores"],it["attribute_mask"],it["attribute_lab"]]
        assert len(data)==(6930 if race in ("AS","CA") else 4620)
        if cfg['SPLIT_EXPORT_PATH']:assert (Path(cfg['RESULT_DIR'])/'data_check.xlsx').is_file() and Path(cfg['SPLIT_EXPORT_PATH']).is_file()
        dump(BASE/(prof+"_"+race+".json.gz"),[meta,data])
        print(prof,race,len(data),"STOPPED BEFORE MODEL",flush=True)
def launch(task):
    prof,race=task
    with (BASE/(prof+"_"+race+".log")).open('w',encoding='utf-8') as f:
        subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"job",prof,race],stdout=f,stderr=subprocess.STDOUT,check=True)
    print("completed",prof,race,flush=True)
def collect(jobs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(launch,[(p,r) for p in PROFILES for r in RACES]))
    # Store one-based sheet/row positions separately from the actual loader records.
    import openpyxl
    raw={}
    for p in sorted((GT).glob('toMax_gt*.xlsx')):
        table={}
        wb=openpyxl.load_workbook(p,read_only=True,data_only=True)
        for ws in wb:
            for row,cells in enumerate(ws.iter_rows(min_row=2,max_col=5,values_only=True),2):
                if cells[0] is None:continue
                k=str(cells[0]).strip()
                if k in table:raise ValueError('Duplicate source key '+k)
                table[k]=[ws.title,row,*cells[1:5]]
        wb.close()
        raw[str(p)]=table
    points={}
    with (Path(os.environ["TRACE_POINTS"])).open(encoding="utf-8-sig",newline="") as f:
        cr=csv.DictReader(f)
        assert cr.fieldnames==['original_name','lab_L','lab_a','lab_b']
        for line in cr:
            k=line["original_name"].strip()
            if k in points:raise ValueError(k)
            points[k]=[cr.line_num,*[float(line[c]) for c in cr.fieldnames[1:]]]
    dump(BASE/'sources.json.gz',[raw,points])

def unpack(p):
    with gzip.open(p,'rt',encoding='utf-8') as f:return json.load(f)
def scalar(x):
    if x is None or x=="":return None
    y=float(x)
    if math.isnan(y):return None
    if not math.isfinite(y):raise ValueError("nonfinite GT")
    return y
def same(x,y):
    a,b=scalar(x),scalar(y)
    return a==b if a is None or b is None else abs(a-b)<1e-5
def aligned(x,y):
    return len(x)==len(y) and all(same(a,b) for a,b in zip(x,y))
def pack():
    import openpyxl
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    from collections import Counter,defaultdict
    runs={};info=[]
    for pr in PROFILES:
        runs[pr]={}
        for race in RACES:
            meta,d=unpack(BASE/(pr+"_"+race+".json.gz"))
            if info:assert meta['hashes']==info[0][2]['hashes'] and meta['attrs']==info[0][2]['attrs']
            info.append((pr,race,meta))
            assert not set(runs[pr]).intersection(d)
            old=unpack(Path(os.environ["TRACE_HISTORY"])/(pr+"_"+race+".json.gz"))[1]
            assert old.keys()==d.keys()
            for k,v in d.items():
                assert old[k][:2]==v[:2] and all(aligned(old[k][j],v[j]) for j in (5,7,8)),k
                for j in (2,3,4):
                    assert Path(old[k][j]).name.lower()==Path(v[j]).name.lower(),k
            runs[pr].update(d)
    first,second=runs.values()
    raw,points=unpack(BASE/"sources.json.gz")
    keys=sorted(first)
    assert len(keys)==23100 and set(keys)==set(second)==set(points)
    m=info[0][2];attrs=m['attrs'];master=m['score_master'];csvpath=m['point']
    # All paths in the workbook must retain the original Linux separators on any host.
    paths=[str(Path(m["gt_dir"])/("toMax_gt_"+a+".xlsx")) for a in attrs]
    assert all(set(raw[f])==set(first) for f in paths+[master])
    if DATA.is_dir():
        for path,h in m['hashes'].items():
            if Path(path).is_file(): assert digest(path)==h,path
    fit_file=Path(os.environ.get("TRACE_FIT",str(BASE.parent/"GT_audit_20261229/evidence/fit.json.gz")))
    fit=unpack(fit_file)[1] if fit_file.is_file() else {}
    lookup=defaultdict(list)
    for name,ref in fit.items():
        a,g=name.split("_")
        lookup[a,g[:4]].append((ref[1:3],g,ref[0]))
    refmode='本地按场景名解析的 fitRes 记录' if fit else '未附独立拟合表，只核对加载来源'
    flags=Counter();errors=Counter();counts=Counter();matched={};masks=set()
    for k in keys:
        a,b=first[k],second[k]
        assert a[:4]==b[:4] and all(aligned(a[j],b[j]) for j in range(5,10)),k
        assert not a[4] and aligned(points[k][1:],a[5]) and aligned(raw[master][k][2:],a[6]),k
        assert aligned([a[7][0],*a[9][:3]],a[6]),k
        if b[4]:masks.add(b[4])
        flags['mask']+=bool(b[4]);flags['fallback']+=a[2]==a[3]
        counts[a[0],a[1]]+=1
        for i,att in enumerate(attrs):
            row=raw[paths[i]][k];score=a[7][i];valid=int(a[8][i]);lab=a[9][3*i:3*i+3]
            assert same(row[2],score) and valid==int(scalar(score) is not None),(k,att)
            if valid:assert aligned(row[3:6],lab),(k,att)
            if not valid and any(scalar(u) is not None for u in lab):flags['finite_missing']+=1
            if not valid:continue
            flags[att]+=1
            g,pt=k.rsplit('_',1);key=att+'_'+g
            assert key in fit,key
            if key in fit:
                ref=fit[key]
                assert same(ref[4][int(pt)-1],score) and same(lab[0],ref[3]),key
                if key not in matched:
                    hits=[(n,r) for ab,n,r in lookup[att,k[:4]] if aligned(lab[1:],ab)]
                    if len(hits)!=1:raise ValueError((key,hits))
                    matched[key]=[hits[0][0],hits[0][1],ref[0],ref[1],ref[2]]
                assert aligned(lab[1:],fit[att+'_'+matched[key][0]][1:3])
                assert matched[key][0]==g,key
                if matched[key][0]!=g:errors[att]+=1;errors[att,a[1]]+=1
    wb=openpyxl.Workbook(write_only=True)
    def tab(name,labels,widths,n,freeze='B2'):
        ws=wb.create_sheet(name);ws.freeze_panes=freeze
        ws.sheet_view.showGridLines=True;ws.sheet_view.zoomScale=85
        ws.sheet_properties.pageSetUpPr.fitToPage=True
        ws.sheet_properties.tabColor="116C6A" if name[0].isdigit() else "214760"
        assert len(labels)==len(widths)
        for j,x in enumerate(widths,1):
            col=ws.column_dimensions[get_column_letter(j)]
            col.width=x
        if n:ws.auto_filter.ref='A1:'+get_column_letter(len(labels))+str(n+1)
        ws.row_dimensions[1].height=29
        cells=[]
        for j,s in enumerate(labels):
            h=WriteOnlyCell(ws,value=s);h.font=Font(name='Microsoft YaHei',bold=True,color='FFFFFF')
            h.fill=PatternFill('solid',fgColor='135C60' if j>=4 else '183C55')
            h.alignment=Alignment(vertical='center')
            cells.append(h)
        ws.append(cells)
        return ws
    def num(x):
        y=scalar(x);return None if y is None else round(y,9)
    ws=tab("导读",["核对项目","结果与解释"],[26,127],0)
    def note(title,value):
        r=WriteOnlyCell(ws,value=value)
        r.alignment=Alignment(wrap_text=True,vertical='center')
        ws.row_dimensions[note.n].height=35
        note.n+=1
        ws.append([title,r])
    note.n=2
    note("DeepSkin · 训练前检查","四组 × 两个配置，各有 23,100 个图名。按真实 split 合并，同图的来源只列一次。先查「逐图输入」，再按图名查各属性的 score 和印象中心。")
    note("A · 原实验","ICME_ablation_lab_center_v3。实际读取 face、global、Lab CSV 及 GT。皮肤 mask 关闭，Lab 点随数据集返回，但原训练命令不会把它输入网络。")
    note("B · 输入核查","在 A 上加 --skin-mask-pool --ablation-lab-vec。mask 列来自 B 的真实 data_item。两次划分、图像路径、色点、分数、标签掩码及中心逐图一致。")
    note("真实入口","train.main → Trainer.__init__ → create_data_loaders → train/val/test。隔离输出，原内置检查与划分导出均执行。在 create_model 入口停止，不初始化网络、不训练、不推理。")
    note("校验范围","逐行验证源文件中的键和数值。每个配置、组和划分额外抽一个真实 __getitem__，共 24 次。没有逐张解码所有图片。数值列保留九位小数，验证容差 1e-5。")
    note("皮肤 mask",f"B 中 {flags['mask']} 行有路径，共 {len(masks)} 个场景 mask。路径缺失或解码失败时原加载器使用全 1。global 退回 face 的行数为 {flags['fallback']}。")
    note("original Lab","CSV 的 B:D 分别为 lab_L、lab_a、lab_b，按 original_name 关联。它表示当张渲染刺激色点，并非未渲染原照的平均肤色。上游为 peggy_fit_lab_long.csv。")
    note("score 与中心","十属性多头使用各自 GT Excel。score 是监督标签，B 列。印象中心为 C:E。主表是单头兼容字段。分数 mask 与皮肤图像 mask 无关。")
    note("独立对照",refmode+"。属性页中「错位」表示中心 a*、b* 与具名场景不一致。留空的数值表示缺失。按名参考仅供复核，未回写。")
    note("有效性",f"score 掩码为 0 但仍有有限 Lab 的组合数为 {flags['finite_missing']}。07Fidelity 屏蔽的行仍显示 Excel 原值，便于复查。")
    note("路径","表中均为云端路径。逐图输入页的源行含表头，Excel 地址为 1 起算。实验命令中的临时输出目录已自动清理。")
    note("原表路径",master)
    note("Lab CSV",csvpath)
    if fit: note("拟合依据",str(fit_file.resolve())+"  SHA-256 "+digest(fit_file))
    ws=tab("分组检查",["属性","有效标签","分数屏蔽","a*b* 错位","训练错位","验证错位","测试错位","分数和中心来源"],[23,14,14,14,14,14,14,65],10)
    for i,a in enumerate(attrs):
        ws.append([a,flags[a],len(keys)-flags[a],*([errors[a],*[errors[a,s] for s in ('train','val','test')]] if fit else [None]*4),paths[i]])
    ws=tab("逐图输入",["图名","模特组","划分","B 皮肤 mask 路径","A/B face 路径","A/B global 路径","original L*","original a*","original b*","色点 CSV","CSV 行","主表 score","主表 L*","主表 a*","主表 b*","主表路径","主表位置","A 皮肤 mask","A Lab 入网","B Lab 入网"],[19,12,10,51,68,68,16,16,16,57,12,15,15,15,15,50,22,16,15,15],len(keys),"D2")
    for k in keys:
        d=first[k];r=raw[master][k]
        ws.append([k,*d[:2],second[k][4] or "缺失",*d[2:4],*map(num,d[5]),csvpath,points[k][0],*map(num,d[6]),master,f'{r[0]}!B{r[1]}:E{r[1]}','关闭','否','是'])
    for i,att in enumerate(attrs):
        ws=tab(att,["图名","划分","中心核对","分数 mask","score","中心 L*","中心 a*","中心 b*","分数与中心源文件","score 单元格","中心单元格","原表 score","原表 L*","原表 a*","原表 b*","a*b* 匹配场景","原匹配行","按名行","按名 a*","按名 b*"],[18,10,13,13,15,15,15,15,66,18,23,15,15,15,15,19,13,11,15,15],len(keys),"C2")
        for k in keys:
            d=first[k];s,r,*vals=raw[paths[i]][k]
            g=k.rsplit("_",1)[0];key=att+'_'+g;ref=matched.get(key)
            status='屏蔽' if not d[8][i] else '未附参考' if not ref else '一致' if ref[0]==g else '错位'
            ws.append([k,d[1],status,int(d[8][i]),num(d[7][i]),*map(num,d[9][3*i:3*i+3]),paths[i],f'{s}!B{r}',f'{s}!C{r}:E{r}',*map(num,vals),*(ref if ref else [None]*5)])
        print(att, flags[att],errors[att],flush=True)
    ws=tab("实际取样",["配置","组","划分","该组该划分总数","探针图名","face 张量","global 张量","mask 张量","分数及两类 Lab 复核"],[15,10,12,20,20,24,24,24,26],24)
    for pr,race,x in info:
        for sp,k,face,glob,mask in x["samples"]:
            ws.append([pr,race,sp,counts[race,sp],k,face,glob,mask,'通过'])
    ws=tab("运行参数",["配置","组","mask","Lab 输入","中心监督","train.py 参数，临时路径仅用于隔离"],[15,12,12,14,14,110],8)
    for j,(pr,race,x) in enumerate(info,2):
        c=WriteOnlyCell(ws,value=" ".join(x['argv']));c.alignment=Alignment(wrap_text=True,vertical="center")
        ws.row_dimensions[j].height=100
        ws.append([pr,race,*[x["flags"][a] for a in ("PRIOR_SKIN_MASK_POOL","ABLATION_LAB_VEC","ABLATION_LAB_CENTER")],c])
    ws=tab("来源指纹",["文件","SHA-256"],[89,77],len(m["hashes"]))
    for p,h in m["hashes"].items():ws.append([p,h])
    path=BASE/"train_loading_sources_fixed.xlsx"
    wb.save(str(path.with_suffix(".partial.xlsx")))
    path.with_suffix(".partial.xlsx").replace(path)
    print(path,flags,flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=("job","collect","pack","all"))
    ap.add_argument("profile",nargs="?",choices=PROFILES)
    ap.add_argument("race",nargs="?",choices=RACES)
    ap.add_argument("--jobs",type=int,default=4)
    a=ap.parse_args()
    if a.action=="job":job(a.profile,a.race)
    if a.action in ("collect","all"):collect(a.jobs)
    if a.action in ("pack","all"):pack()
