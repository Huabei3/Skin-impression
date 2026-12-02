cd /root
nohup setsid bash /root/_mofanerf_runrender.sh > /root/_mofanerf_runrender.log 2>&1 < /dev/null &
sleep 90
echo ===PS===
ps aux | grep "[r]un_fit" | awk '{print $2}' | head -2
echo ===LOG===
tail -c 1500 /root/_mofanerf_runrender.log
