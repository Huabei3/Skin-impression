"""Isolated synthetic data fixture. No project training data or metrics are used."""
import sys
import gc
import tempfile
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from check_b1_pipeline import cli
from predict_p.trainer import Trainer
from predict_p.b1_options import require_match


def check():
    torch.set_num_threads(2)
    cfg = cli('--color-adapter','cat16','--phase1-dir',str(ROOT/'_local/phase1'),
              '--color-residual','--num-workers','0','--batch-size','2')
    cfg['DEVICE']='cpu'
    cfg['LOGGING']['tensorboard']=False
    cfg['TRAINING']['mixed_precision']=False
    cfg['DATALOADER']['pin_memory']=False
    rng = np.random.default_rng(17)
    with tempfile.TemporaryDirectory(dir=ROOT/'_local') as tmp:
        base = Path(tmp)
        cfg.update(OUTPUT_DIR=tmp, CHECKPOINT_DIR=str(base/'checkpoints'), LOG_DIR=str(base/'logs'),
                   RESULT_DIR=str(base/'results'), SPLIT_EXPORT_PATH=str(base/'split.xlsx'),
                   ATTRIBUTE_GT_DIR=tmp, GT_EXCEL_PATH=str(base/'gt.xlsx'),
                   FACE_RGB_ROOT=str(base/'face'), GLOBAL_RGB_ROOT=str(base/'global'),
                   FACE_UV_ROOT=str(base/'uv'))
        groups = ['f01ih3k','f02rrs02','m02ihd65']
        for attr in ['gt',*cfg['ATTRIBUTE_HEAD_NAMES']]:
            wb = Workbook()
            wb.remove(wb.active)
            for group in groups:
                sheet = wb.create_sheet(group[:4])
                sheet.append(['original_name','score','L','a','b'])
                for i in (1,2):
                    name=f'{group}_{i:02}'
                    sheet.append([name,float(rng.uniform(.1,.9)),55,9,14])
                    if attr == 'gt':
                        for root, suffix in [('face','_face'),('global','')]:
                            folder=base/root/group[:4]
                            folder.mkdir(parents=True,exist_ok=True)
                            arr=rng.integers(0,256,(32,43,3),dtype=np.uint8)
                            Image.fromarray(arr).save(folder/(name+suffix+'.png'))
            wb.save(base/('gt.xlsx' if attr == 'gt' else f'toMax_gt_{attr}.xlsx'))
        trainer = Trainer(cfg)
        loaders = [trainer.train_loader,trainer.val_loader,trainer.test_loader]
        assert all(len(ld.dataset)==2 and ld.dataset.phase1.mode=='cat16' for ld in loaders)
        before = trainer.model.color_adapter.adapt.weight.detach().clone()
        metrics = trainer.train_epoch(0)
        assert np.isfinite(metrics['loss'])
        assert not torch.equal(before, trainer.model.color_adapter.adapt.weight)
        val = trainer.validate()
        trainer._save_best(0, val)
        ckpt = base/'checkpoints/best_model.pth'
        require_match(cfg, torch.load(ckpt,weights_only=True,map_location='cpu'))
        trainer.test()
        resumed = Trainer(cfg, resume_path=str(ckpt))
        assert resumed.start_epoch == 1
        for k,v in trainer.model.state_dict().items():
            assert torch.equal(v, resumed.model.state_dict()[k])
        del trainer, resumed, loaders
        gc.collect()
    print('RESULT: PASS — synthetic trainer, train/val/test, checkpoint and resume')


if __name__=='__main__':
    check()
