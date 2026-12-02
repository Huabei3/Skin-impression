"""Check specific ablation checkpoints on each instance."""
import paramiko

# Ablation dirs to check
ABLATIONS = [
    "ablation_mobilenetv3s_v3",
    "ablation_mobilenetv3l_v3", 
    "ablation_vitb16_v3",
    "ablation_swint_v3",
    "ablation_clip_v3",
    "ablation_se_fusion_v3",
    "ablation_cross_attn_v3",
    "ablation_stat_stream_v3",
]

INSTANCES = [
    ("inst2", "connect.westc.seetacloud.com", 30844, "9uJXpNG3JN04"),
    ("inst3", "connect.westc.seetacloud.com", 22898, "AjKcJqDHzD6d"),
    ("inst4", "connect.westb.seetacloud.com", 16056, "+WHd7g07Kp8X"),
    ("inst5", "connect.westc.seetacloud.com", 25650, "S8s776/Z5JW3"),
    ("inst6", "connect.westc.seetacloud.com", 30374, "cEjcRD5NJw0L"),
]

def run(client, cmd):
    _, stdout, stderr = client.exec_command(cmd, timeout=15)
    return stdout.read().decode(errors='replace').strip()

for name, host, port, pwd in INSTANCES:
    print(f"\n{'='*60}")
    print(f"[{name}]")
    try:
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(host, port, "root", pwd, timeout=15)
        
        base = "/root/autodl-tmp/deepskin/predict_p/output"
        for ab in ABLATIONS:
            dir_path = f"{base}/{ab}"
            # Check if dir exists and has checkpoints
            out = run(c, f"test -d {dir_path} && echo 'EXISTS' || echo 'ABSENT'")
            if "ABSENT" in out:
                continue
            
            # Check for best_model.pth
            pths = run(c, f"find {dir_path} -name 'best_model.pth' -type f 2>/dev/null")
            if pths:
                for p in pths.split('\n'):
                    stat = run(c, f"stat -c '%y %s' '{p}' 2>/dev/null")
                    print(f"  [{ab}] BEST: {stat}")
            else:
                # Check for any pth
                any_pth = run(c, f"find {dir_path} -name '*.pth' -type f 2>/dev/null")
                if any_pth:
                    for p in any_pth.split('\n'):
                        stat = run(c, f"stat -c '%y %s' '{p}' 2>/dev/null")
                        print(f"  [{ab}] PTH:  {stat}")
                else:
                    # Check what files exist
                    subdirs = run(c, f"ls -R {dir_path} 2>/dev/null | head -20")
                    print(f"  [{ab}] EMPTY (no pth)")
                    if subdirs:
                        for line in subdirs.split('\n')[:5]:
                            print(f"         {line}")
        
        c.close()
    except Exception as e:
        print(f"  [FAIL] {e}")

print("\nDone.")
