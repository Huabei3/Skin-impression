"""Check training status on all instances - logs, best_model.pth, GPU usage."""
import paramiko

INSTANCES = [
    ("inst2", "connect.westc.seetacloud.com", 30844, "9uJXpNG3JN04"),
    ("inst3", "connect.westc.seetacloud.com", 22898, "AjKcJqDHzD6d"),
    ("inst4", "connect.westb.seetacloud.com", 16056, "+WHd7g07Kp8X"),
    ("inst5", "connect.westc.seetacloud.com", 25650, "S8s776/Z5JW3"),
    ("inst6", "connect.westc.seetacloud.com", 30374, "cEjcRD5NJw0L"),
]

def run_remote(client, cmd):
    _, stdout, stderr = client.exec_command(cmd)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

def check_instance(name, host, port, pwd):
    print(f"\n{'='*60}")
    print(f"[{name}] {host}:{port}")
    try:
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(host, port, "root", pwd, timeout=15)
        
        # 1. Find any best_model.pth
        out, _ = run_remote(c, "find /root/autodl-tmp -name 'best_model.pth' -o -name 'best*.pth' -o -name 'checkpoint*.pth' 2>/dev/null | head -20")
        if out:
            print(f"  [CHECKPOINT FOUND]")
            for line in out.split('\n'):
                stat_out, _ = run_remote(c, f"ls -lh '{line}' 2>/dev/null")
                print(f"    {stat_out}")
        else:
            print(f"  [NO .pth FOUND]")
        
        # 2. Find output dirs
        out, _ = run_remote(c, "find /root/autodl-tmp/deepskin/predict_p/output -maxdepth 3 -type d 2>/dev/null | head -20")
        if out:
            print(f"  [OUTPUT DIRS]")
            for line in out.split('\n'):
                print(f"    {line}")
        
        # 3. Find any log files
        out, _ = run_remote(c, "find /root/autodl-tmp/deepskin -name '*.log' -o -name 'nohup.out' -o -name 'slurm-*.out' 2>/dev/null | head -10")
        if out:
            print(f"  [LOG FILES]")
            for line in out.split('\n'):
                stat_out, _ = run_remote(c, f"ls -lh '{line}' 2>/dev/null && tail -5 '{line}' 2>/dev/null")
                print(f"    {stat_out[:500]}")
        
        # 4. Check running processes
        out, _ = run_remote(c, "ps aux | grep -E 'python.*train|python.*test' | grep -v grep")
        if out:
            print(f"  [RUNNING PROCESSES]")
            print(f"    {out[:400]}")
        else:
            print(f"  [NO TRAINING PROCESS RUNNING]")
        
        # 5. Check results dir for any recent activity
        out, _ = run_remote(c, "ls -lt /root/autodl-tmp/deepskin/results/ 2>/dev/null | head -10")
        if out:
            print(f"  [RESULTS DIR]")
            print(f"    {out[:400]}")
        
        # 6. Check bash history for train commands
        out, _ = run_remote(c, "grep -E 'python.*train|python.*test_only' ~/.bash_history 2>/dev/null | tail -5")
        if out:
            print(f"  [LAST COMMANDS]")
            print(f"    {out[:400]}")
        
        c.close()
    except Exception as e:
        print(f"  [CONNECT FAIL] {e}")

for args in INSTANCES:
    check_instance(*args)
