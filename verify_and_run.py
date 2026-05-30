import paramiko

host = "connect.westc.seetacloud.com"
port = 21689
username = "root"
password = "VULYLA/HdU6r"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, port=port, username=username, password=password, timeout=15)

# 查看修改后的完整配置关键部分
stdin, stdout, stderr = client.exec_command(
    "grep -n 'OUTPUT_ROOT\\|FACE_RGB_ROOT\\|FACE_UV_ROOT\\|GLOBAL_RGB_ROOT\\|GT_EXCEL_PATH\\|MODEL_VARIANT\\|TRAIN_RATIO\\|SPLIT_STRATEGY\\|batch_size\\|num_epochs\\|learning_rate\\|num_workers\\|checkpoint_interval\\|early_stopping' "
    "/root/autodl-tmp/deepskin/predict_p/config.py"
)
print("=== config.py 关键配置 ===")
print(stdout.read().decode())

# 检查磁盘空间
stdin, stdout, stderr = client.exec_command("df -h / /root/autodl-tmp")
print("=== 磁盘空间 ===")
print(stdout.read().decode())

# 先做一个快速测试——加载数据集看是否正常
stdin, stdout, stderr = client.exec_command(
    "cd /root/autodl-tmp/deepskin && "
    "source /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin && "
    "python -c \"\nimport sys\nsys.path.insert(0, '.')\nfrom predict_p.config import Config\nfrom predict_p.data.dataset import FacialPreferenceDataset\nfrom pathlib import Path\n\ncfg = Config.get_config_dict()\nprint('FACE_RGB_ROOT:', cfg['FACE_RGB_ROOT'])\nprint('GT_EXCEL_PATH:', cfg['GT_EXCEL_PATH'])\nprint('GLOBAL_RGB_ROOT:', cfg.get('GLOBAL_RGB_ROOT', 'N/A'))\nprint()\n\n# 测试加载train dataset\ntry:\n    ds = FacialPreferenceDataset(\n        face_rgb_root=Path(cfg['FACE_RGB_ROOT']),\n        face_uv_root=Path(cfg['FACE_UV_ROOT']),\n        gt_excel_path=Path(cfg['GT_EXCEL_PATH']),\n        split='train',\n        seed=cfg['RANDOM_SEED'],\n        train_ratio=cfg['TRAIN_RATIO'],\n        val_ratio=cfg['VAL_RATIO'],\n        test_ratio=cfg['TEST_RATIO'],\n        global_rgb_root=Path(cfg.get('GLOBAL_RGB_ROOT', cfg['FACE_RGB_ROOT'])),\n        load_uv=False,  # v3\n    )\n    print(f'Train dataset: {len(ds)} samples')\n    item = ds[0]\n    print(f'Sample keys: {list(item.keys())}')\n    print(f'face_rgb shape: {item[chr(102)+chr(97)+chr(99)+chr(101)+chr(95)+chr(114)+chr(103)+chr(98)].shape}')\n    print(f'preference_score: {item[chr(112)+chr(114)+chr(101)+chr(102)+chr(101)+chr(114)+chr(101)+chr(110)+chr(99)+chr(101)+chr(95)+chr(115)+chr(99)+chr(111)+chr(114)+chr(101)].item():.4f}')\nexcept Exception as e:\n    print(f'ERROR: {e}')\n    import traceback\n    traceback.print_exc()\n\" 2>&1"
)
print("=== 数据集加载测试 ===")
out = stdout.read().decode()
err = stderr.read().decode()
print(out)
if err:
    print("STDERR:", err)

client.close()
