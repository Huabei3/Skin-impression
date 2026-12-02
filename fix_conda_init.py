"""修复 instance2 的 conda init + 验证"""
import paramiko

host = 'connect.westd.seetacloud.com'
port = 36828
user = 'root'
pwd = 'VULYLA/HdU6r'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, port=port, username=user, password=pwd, timeout=10)

cmds = [
    # 初始化 conda
    "/root/miniconda3/bin/conda init bash",
    # 验证
    "source ~/.bashrc && conda activate deepskin && which python && python --version && python -c 'import torch; print(\"torch\", torch.__version__, \"CUDA\", torch.cuda.is_available())'",
]

for cmd in cmds:
    stdin, stdout, stderr = ssh.exec_command(cmd)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    if out:
        print(out)
    if err:
        print("[STDERR]", err)
    print("---")

ssh.close()
print("Done. Now you can use: conda activate deepskin")
