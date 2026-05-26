@echo on
cd /d "F:\AlertOne -release-prep"
echo Starting AlertOne
#start /wait "" "C:\Program Files\Python313\python.exe" "helper.pyw"
start "" "C:\Program Files\Python313\python.exe" "was_core.py" -windowed
exit