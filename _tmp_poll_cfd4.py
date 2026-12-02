"""检查 12 次 CFD 重跑是否在跑/完成。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
cmd = ("echo procs=$(ps -ef | grep -c '[i]nfer_cfd'); "
       "echo done=$(find /root/autodl-tmp/deepskin/predict_p/output_cfd -name 'test_results.xlsx' 2>/dev/null | wc -l); "
       "tail -3 /root/autodl-tmp/cfd_infer4.log 2>/dev/null")
i, o, e = cli.exec_command(cmd, timeout=120)
print(o.read().decode("utf-8", "replace"))
cli.close()
