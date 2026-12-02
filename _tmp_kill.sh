ps aux | grep "[p]ip install" | awk '{print $2}' | xargs -r kill -9
sleep 2
echo ===REMAIN===
ps aux | grep "[p]ip install" | head -3
echo KILLED
