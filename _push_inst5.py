import paramiko
c=paramiko.SSHClient();c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("connect.westc.seetacloud.com",32567,"root","cIVCU3dIzcLt",timeout=15)

cmds=[
    "cd /root/autodl-tmp/deepskin && git remote -v",
    "cd /root/autodl-tmp/deepskin && git status --short | head -15",
    'cd /root/autodl-tmp/deepskin && git add -A && git commit -m "before A10 λ=0.7" 2>&1',
    "cd /root/autodl-tmp/deepskin && git push origin deepskin 2>&1",
]
for cmd in cmds:
    print(f"\n--- {cmd[:70]}... ---")
    _,o,e=c.exec_command(cmd,timeout=30)
    out=o.read().decode(); err=e.read().decode()
    if out: print(out[:500])
    if err: print("E:", err[:200])
c.close()
