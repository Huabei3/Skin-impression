"""Verify code on inst2/3/4."""
import paramiko

instances = [
    ("49348", "connect.westd.seetacloud.com", "0/SjlnZGb4e4", "inst2"),
    ("46743", "connect.weste.seetacloud.com", "tXxunCee0REF", "inst3"),
    ("50018", "connect.westd.seetacloud.com", "NgybMayVzjPg", "inst4"),
]

check_cmd = (
    "cd /root/autodl-tmp/deepskin && "
    "source /root/miniconda3/etc/profile.d/conda.sh && "
    "conda activate deepskin && "
    "echo '---' && "
    "echo 'stat_stream.py:' $(wc -l < predict_p/models/stat_stream.py) 'lines' && "
    "echo 'backbones:' $(grep -c create_backbone predict_p/models/backbones.py) 'refs' && "
    "echo 'fusion:' $(grep -c SEGatedFusion predict_p/models/fusion.py) 'refs' && "
    "echo 'network:' $(grep -c is_multi_head predict_p/models/network.py) 'refs' && "
    "echo 'train:' $(grep -c ablation_stat_stream predict_p/train.py) 'refs' && "
    "echo 'trainer:' $(grep -c stat_features predict_p/trainer.py) 'refs' && "
    "echo 'dataset:' $(grep -c stat_features predict_p/data/dataset.py) 'refs' && "
    "python -c 'from predict_p.models.stat_stream import extract_metadata; print(\"import OK\")' && "
    "nvidia-smi --query-gpu=name,memory.total --format=csv,noheader"
)

for port, host, pwd, label in instances:
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, int(port), "root", pwd, timeout=15)
        stdin, stdout, stderr = ssh.exec_command(check_cmd)
        out = stdout.read().decode().strip()
        err = stderr.read().decode().strip()
        print(f"[{label}] {host}:{port}")
        print(out)
        if err:
            print(f"  ERR: {err[:200]}")
        ssh.close()
    except Exception as e:
        print(f"[{label}] FAIL: {e}")
