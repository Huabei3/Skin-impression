"""Push code to inst2/3/4 and verify."""
import paramiko, os

instances = [
    ("49348", "connect.westd.seetacloud.com", "0/SjlnZGb4e4", "inst2-A1-MobileNetV3S"),
    ("46743", "connect.weste.seetacloud.com", "tXxunCee0REF", "inst3-A7-CrossAttn"),
    ("50018", "connect.westd.seetacloud.com", "NgybMayVzjPg", "inst4-A8-StatStream"),
]

local_root = r"D:\work\VIVOSkinExpe\deepskin"
remote_base = "/root/autodl-tmp/deepskin"

files_to_push = [
    "predict_p/models/stat_stream.py",
    "predict_p/models/network.py",
    "predict_p/models/backbones.py",
    "predict_p/models/fusion.py",
    "predict_p/models/face_stream.py",
    "predict_p/trainer.py",
    "predict_p/train.py",
    "predict_p/test_only.py",
    "predict_p/config.py",
    "predict_p/data/dataset.py",
]

for port, host, pwd, label in instances:
    try:
        print(f"\n{'='*60}")
        print(f"[{label}] Connecting to {host}:{port} ...")
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, int(port), "root", pwd, timeout=20)

        # Ensure dirs
        ssh.exec_command("mkdir -p " + remote_base + "/predict_p/models")
        ssh.exec_command("mkdir -p " + remote_base + "/predict_p/data")

        # Upload files
        sftp = ssh.open_sftp()
        for f in files_to_push:
            local_path = os.path.join(local_root, f)
            remote_path = os.path.join(remote_base, f).replace("\\", "/")
            sftp.put(local_path, remote_path)
            print(f"  uploaded: {f}")
        sftp.close()

        # Verify: imports + GPU
        cmd = (
            "source /root/miniconda3/etc/profile.d/conda.sh && "
            "conda activate deepskin && "
            "python -c 'from predict_p.models.stat_stream import extract_metadata; print(\"import OK\")' && "
            "nvidia-smi --query-gpu=name,memory.total --format=csv,noheader"
        )
        stdin, stdout, stderr = ssh.exec_command(cmd)
        out = stdout.read().decode().strip()
        err = stderr.read().decode().strip()
        print(f"  GPU: {out}")
        if err:
            print(f"  WARN: {err[:300]}")
        ssh.close()
        print(f"[{label}] DONE")
    except Exception as e:
        print(f"[{label}] FAILED: {e}")

print("\n" + "=" * 60)
print("All done.")
