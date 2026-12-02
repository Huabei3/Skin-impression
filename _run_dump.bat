@echo off
cd /d d:\work\VIVOSkinExpe\deepskin
"D:\Program Files\MATLAB\R2024a\bin\matlab.exe" -nosplash -batch "eval(fileread('_m_peggy_dump.m'))" > _m_peggy_dump.log 2>&1
echo EXITCODE=%ERRORLEVEL% >> _m_peggy_dump.log
