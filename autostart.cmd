@echo off
cd /d "F:\AlertOne -release-prep"
echo Starting AlertOne
#start /wait "" "C:\Program Files\Python313\python.exe" "helper.pyw"
start "" "C:\Program Files\Python313\python.exe" "AlertOne.pyw"
exit