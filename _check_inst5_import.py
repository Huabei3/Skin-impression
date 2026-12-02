"""远程检查 inst5 的 Python 导入"""
import io, paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('connect.westc.seetacloud.com', port=32567, username='root', password='cIVCU3dIzcLt', timeout=15)

sftp = ssh.open_sftp()
check_script = """\
import sys, os
sys.path.insert(0, '/root/autodl-tmp/deepskin/skin_beauty_prediction/CONTRIQUE')
os.chdir('/root/autodl-tmp/deepskin/skin_beauty_prediction/CONTRIQUE')
print(sys.version)
import torch
print('torch=' + torch.__version__)
import torchvision.models as models
e = models.resnet50(pretrained=False)
print('resnet50 OK')
from modules.CONTRIQUE_model import CONTRIQUE_model
print('CONTRIQUE_model OK')
import train_contrique
print('train_contrique OK')
print('ALL IMPORTS PASSED')
"""
buf = io.BytesIO(check_script.encode())
sftp.putfo(buf, '/tmp/check_import.py')
sftp.close()

stdin, stdout, stderr = ssh.exec_command(
    'source /root/miniconda3/etc/profile.d/conda.sh && '
    'conda activate deepskin && python /tmp/check_import.py'
)
print(stdout.read().decode())
err = stderr.read().decode()
if err:
    print("STDERR:", err)
ssh.close()
