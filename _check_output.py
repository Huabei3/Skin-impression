"""Check predict_p/output ablation results on all instances."""
import paramiko

INSTANCES = [
    ("inst2", "connect.westc.seetacloud.com", 30844, "9uJXpNG3JN04", "A1-MobileNetV3"),
    ("inst3", "connect.westc.seetacloud.com", 22898, "AjKcJqDHzD6d", "A7-CrossAttn"),
    ("inst4", "connect.westb.seetacloud.com", 16056, "+WHd7g07Kp8X", "A8-StatStream"),
    ("inst5", "connect.westc.seetacloud.com", 25650, "S8s776/Z5JW3", "ablation"),
    ("inst6", "connect.westc.seetacloud.com", 30374, "cEjcRD5NJw0L", "pyiqa"),
]

def run(client, cmd):
    _, stdout, stderr = client.exec_command(cmd, timeout=20)
    return stdout.read().decode(errors='replace').strip()

for name, host, port, pwd, task in INSTANCES:
    print(f"\n{'='*60}")
    print(f"[{name}] {task}")
    try:
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(host, port, "root", pwd, timeout=15)
        
        # List all subdirs in predict_p/output
        print("  [predict_p/output subdirs]")
        out = run(c, "ls -la /root/autodl-tmp/deepskin/predict_p/output/ 2>/dev/null | grep '^d'")
        if out:
            for line in out.split('\n'):
                print(f"    {line}")
        else:
            print("    (none)")
        
        # Check each ablation_*/_test_phase0 dir for checkpoints
        print("  [Checkpoints in ablation dirs]")
        for subdir in run(c, "ls -d /root/autodl-tmp/deepskin/predict_p/output/*/ 2>/dev/null").split('\n'):
            if not subdir.strip():
                continue
            subdir = subdir.rstrip('/')
            pth_out = run(c, f"find {subdir} -name '*.pth' -type f 2>/dev/null")
            if pth_out:
                for p in pth_out.split('\n')[:5]:
                    sz = run(c, f"stat -c '%y %s' '{p}' 2>/dev/null")
                    print(f"    {sz}")
                    print(f"      -> {p}")
        
        c.close()
    except Exception as e:
        print(f"  [FAIL] {e}")

print("\n" + "="*60)
print("DONE")
