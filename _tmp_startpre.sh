cd /root
nohup setsid bash /root/_mofanerf_runpre.sh > /root/_mofanerf_runpre.log 2>&1 < /dev/null &
sleep 20
echo ===PS===
ps aux | grep "[w]ildData_preprocess" | awk '{print $2}' | head -2
echo ===LOG===
tail -c 2000 /root/_mofanerf_runpre.log
