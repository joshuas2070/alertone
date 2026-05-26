import subprocess
import time
from datetime import datetime

# Pad naar je CMD-bestand
CMD_PATH = r"F:\AlertOne -release-prep\test_month.cmd"

def run_cmd():
    print("Starten van CMD bestand...")
    subprocess.Popen(CMD_PATH, shell=True)

print("App draait... wacht op 12:00")

while True:
    now = datetime.now()

    if now.hour == 12 and now.minute == 20:
        run_cmd()
        time.sleep(60)  # voorkomt dat hij meerdere keren start binnen dezelfde minuut

    time.sleep(1)