@echo off
cd /d "F:\AlertOne -release-prep"
echo Starting Monthly Test
echo ThunderMod is Disabled
start "" "C:\Program Files\Python313\python.exe" "monthly_test.py"
exit