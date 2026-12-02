cd /root
nohup setsid bash /root/_mofanerf_runfit.sh > /root/_mofanerf_runfit.log 2>&1 < /dev/null &
sleep 45
echo ===PS===
ps aux | grep "[r]un_fit" | awk '{print $2}' | head -2
echo ===GPU===
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv
echo ===LOG===
tail -c 1800 /root/_mofanerf_runfit.log
