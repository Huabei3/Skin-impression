"""Read only trusted project checkpoints, emit CSV to stdout."""
from pathlib import Path
import hashlib, csv, sys, json, torch
w=csv.writer(sys.stdout)
w.writerow('experiment race center config parameters train_gt eval_gt risk reuse action'.split())
for p in sorted(Path('predict_p/output').glob('ICME_ablation_*/predict_p_*/checkpoints/best_model.pth')):
 d=torch.load(p,map_location='cpu',weights_only=False)
 c=d['config']
 keys=[k for k in d['model_state_dict'] if 'lab' in k.lower() or 'center' in k.lower()]
 flags={k:v for k,v in c.items() if any(t in k for t in ('LAB','CENTER','LOSS','FUSION','MODEL_NAME','GT_'))}
 used=c.get('ABLATION_LAB_CENTER') or c.get('LAB_DELTA_CHANNELS') or keys
 fp=hashlib.sha256(Path(c['GT_EXCEL_PATH']).read_bytes()).hexdigest()
 w.writerow([p.parts[-4],p.parts[-3],bool(used),json.dumps(flags,default=str),str(keys),'historical unknown','current master '+fp,'shared gradient' if used else 'check historical inputs','history only' if used else 'conditional score','new GT retrain and evaluate' if used else 'verify command and split'])
