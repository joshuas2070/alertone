import os
import threading
import time
import pygame
import requests

SIGNALEN = [
    "pre-test",
    "2min-timer",
    "Test (voice)",
    "Steady --FadeIn --CutOff --UseWindDown",
    "Wail",
    "fast-wail",
    "Whoop",
    "Alt-stdy --CutOff",
    "Alt-wail --CutOff",
    "pls-stdy --CutOff",
    "pls-wail --CutOff",
    "Air-Horn",
    "Westminster Chimes"
]

EXCEPTIONS = {
    "Alt-wail": "Wail",
    "pls-stdy": "Air-Horn",
    "pls-wail": "Air-Horn"
}

BASE_PATH = "sound"
CONF_FILE = "test_conf.was"

pygame.mixer.init()
pygame.mixer.set_num_channels(32)

# ---------------------- Helper functies ----------------------

def parse_signaal_opties(signaal_str):
    parts = signaal_str.split()
    opties = set()
    naam_parts = []
    for part in parts:
        if part.startswith("--"):
            opties.add(part[2:].lower())
        else:
            naam_parts.append(part)
    naam = " ".join(naam_parts)
    return naam, opties

def get_signal_file(sirene, signaal):
    map_path = os.path.join(BASE_PATH, sirene, signaal)
    if os.path.isdir(map_path):
        for f in os.listdir(map_path):
            if f.lower().endswith(".wav"):
                return os.path.join(map_path, f)
    return ""

def signaal_exists(sirene, signaal):
    return os.path.exists(get_signal_file(sirene, signaal))

def get_signal_urls(sirene, signaal, sectie="start"):
    """
    Leest URL(s) uit .signal-bestand voor een specifieke sectie (start/stop)
    Verwacht indeling:
    [start]
    START=http://192.168.0.10/steady

    [stop]
    STOP=http://192.168.0.10/stop
    """
    urls = []
    signal_file = os.path.join(BASE_PATH, sirene, signaal, f"{signaal}.signal")
    if not os.path.exists(signal_file):
        return urls

    current_section = None
    with open(signal_file, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                current_section = line[1:-1].lower()
            elif current_section == sectie.lower():
                if "=" in line:
                    _, url = line.split("=", 1)
                    urls.append(url.strip())
    return urls

def send_http_request(url):
    try:
        response = requests.get(url, timeout=2)
        print(f"HTTP request naar {url} verzonden, status: {response.status_code}")
    except requests.RequestException as e:
        print(f"Fout bij HTTP request naar {url}: {e}")

def fadein_manual(sound, channel, duration_ms=2000, steps=20):
    step_delay = duration_ms / steps / 1000.0
    channel.set_volume(0.0)
    channel.play(sound)
    for i in range(steps):
        vol = (i + 1) / steps
        channel.set_volume(vol)
        time.sleep(step_delay)

# ---------------------- Signaal afspelen ----------------------

def play_signal(sirene, signaal_str, channel):
    naam, opties = parse_signaal_opties(signaal_str)

    # Gebruik fallback signaal als niet aanwezig
    if not signaal_exists(sirene, naam) and naam in EXCEPTIONS:
        naam = EXCEPTIONS[naam]

    if not signaal_exists(sirene, naam):
        print(f"[{sirene}] Signaal '{naam}' niet gevonden, huidig geluid blijft spelen.")
        return False

    path = get_signal_file(sirene, naam)
    print(f"[{sirene}] Start '{naam}' met opties {opties} -> {path}")

    # HTTP requests versturen (alleen [start])
    urls = get_signal_urls(sirene, naam, sectie="start")
    for url in urls:
        send_http_request(url)

    # Geluid afspelen
    sound = pygame.mixer.Sound(path)
    if "cutoff" in opties:
        if "fadein" in opties:
            fadein_manual(sound, channel, duration_ms=2000)
        else:
            channel.play(sound)
        time.sleep(7)
    else:
        if "fadein" in opties:
            fadein_manual(sound, channel, duration_ms=2000)
        else:
            channel.play(sound)

    if "(voice)" in naam.lower():
        while channel.get_busy():
            time.sleep(0.1)
    else:
        time.sleep(25)

    # Winddown
    if "usewinddown" in opties:
        winddown_path = os.path.join(BASE_PATH, sirene, "winddown", "winddown.wav")
        if os.path.exists(winddown_path):
            winddown_sound = pygame.mixer.Sound(winddown_path)
            channel.play(winddown_sound)
            while channel.get_busy():
                time.sleep(0.1)
        else:
            channel.stop()
    else:
        channel.stop()

    return True

# ---------------------- Thread per sirene ----------------------

def sirene_thread(sirene, delay, channel_id):
    time.sleep(delay)
    channel = pygame.mixer.Channel(channel_id)
    for signaal in SIGNALEN:
        played = play_signal(sirene, signaal, channel)
        if not played:
            time.sleep(0.1)
    print(f"[{sirene}] Alle signalen zijn afgespeeld.")

# ---------------------- Config inladen ----------------------

def load_config():
    config = []
    if not os.path.exists(CONF_FILE):
        print(f"Configbestand '{CONF_FILE}' niet gevonden!")
        return config

    with open(CONF_FILE, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(",")
            if len(parts) >= 2:
                sirene = parts[0].strip()
                try:
                    delay = float(parts[1].strip())
                except ValueError:
                    print(f"Ongeldige delay in regel: {line}")
                    continue
                config.append((sirene, delay))
    return config

# ---------------------- Main ----------------------

def main():
    config = load_config()
    threads = []

    for idx, (sirene, delay) in enumerate(config):
        channel_id = idx % pygame.mixer.get_num_channels()
        t = threading.Thread(target=sirene_thread, args=(sirene, delay, channel_id))
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

if __name__ == "__main__":
    main()
