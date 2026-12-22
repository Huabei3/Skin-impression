"""Exercise both streams with real images and the training CLI without training."""
import sys
from pathlib import Path
from unittest.mock import patch
import time
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from predict_p import train
from predict_p.models.network import create_model
from predict_p.data.dataset import FacialPreferenceDataset, get_data_transforms
from predict_p.data.phase1 import Phase1
from predict_p.b1_options import require_match


def cli(*opts):
    args = ['train.py','--model-variant','v3','--multi-head-loss-mask',
            '--race','CA','--exp-name','ICME_B1_pipeline_probe',
            '--rgb-backbone','simple_cnn','--global-backbone','simple_cnn',*opts]
    with patch.object(sys,'argv',args), patch('predict_p.trainer.Trainer') as ctor:
        train.main()
        return ctor.call_args.args[0]


def check(data):
    torch.set_num_threads(2)
    pack = ROOT/'_local/phase1'
    off = cli()
    assert cli('--color-adapter','none') == off
    assert not any(k.startswith('PRIOR_') for k in off)
    seeds = []
    for seed in (666,2024,7777):
        cfg = cli('--seed',str(seed))
        assert cfg['RANDOM_SEED'] == seed
        seeds.append(torch.rand(1).item())
    assert len(set(seeds)) == 3
    print('seeds 666/2024/7777',seeds)
    cat = cli('--color-adapter','cat16','--phase1-dir',str(pack))
    residual = cli('--color-residual','--color-adapter','cat16','--phase1-dir',str(pack))
    assert require_match(cat,{'config':cat})
    for other in [off,residual,dict(cat,PRIOR_COLOR_ADAPTER='lut_only')]:
        try:
            require_match(cat,{'config':other})
        except ValueError:
            continue
        raise AssertionError('Mismatched checkpoint accepted')
    lut = Phase1(pack)
    ds = FacialPreferenceDataset.__new__(FacialPreferenceDataset)
    ds.load_uv = False
    ds.resize_mode = 'pad'
    ds.data_items = []
    for name in ['f01ih3k_01','m08rrs03_22']:
        ds.data_items.append(dict(original_name=name, preference_score=0., preference_center=(0.,0.),
            face_rgb_path=data/'rendered_face'/name[:4]/(name+'_face.jpg'),
            global_rgb_path=data/'rendered_2max'/name[:4]/(name+'.jpg')))
    for split in ('test','val','train'):
        ds.split = split
        ds.transform = get_data_transforms(cat,split)
        ds.phase1 = None
        torch.manual_seed(44)
        baseline = [ds[i] for i in range(2)]
        start = time.perf_counter()
        ds.phase1 = lut
        torch.manual_seed(44)
        actual = [ds[i] for i in range(2)]
        for i in range(2):
            assert actual[i].keys() == baseline[i].keys()
            for field in ('face_rgb','global_rgb'):
                assert actual[i][field].isfinite().all()
                assert not torch.equal(actual[i][field],baseline[i][field])
        print(split, '2 real image pairs',round(time.perf_counter()-start,3),'s',flush=True)
    def model(cfg):
        torch.manual_seed(666)
        m = create_model(cfg,model_variant='v3').eval()
        return m, torch.get_rng_state()
    m0,s0 = model(off)
    m1,s1 = model(residual)
    assert torch.equal(s0,s1)
    for key,tensor in m0.state_dict().items():
        assert torch.equal(m1.state_dict()[key],tensor)
    def forward(m, rows):
        return m(torch.stack([r['face_rgb'] for r in rows]),None,
                 torch.stack([r['global_rgb'] for r in rows]))
    out = forward(m1,actual)
    assert torch.equal(out,forward(m0,actual))
    assert not torch.equal(out,forward(m0,baseline))
    out.square().sum().backward()
    assert m1.color_adapter.adapt.weight.grad.abs().max() > 0
    print('RESULT: PASS')


if __name__=='__main__':
    check(Path(sys.argv[1]))
