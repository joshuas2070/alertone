from flask import Flask, request, jsonify
import threading
import pygame
import time
import os

app = Flask(__name__)
pygame.mixer.init(frequency=44100, size=-16, channels=8, buffer=512)
pygame.mixer.set_num_channels(32)

actieve_sirenes = {}

BASE_PATH = "sound"

def speel_sirene(code, toon, duur="3min.wav"):
    pad = os.path.join(BASE_PATH, code, toon)
    activation = os.path.join(pad, "activation.wav")
    main = os.path.join(pad, duur)
    winddown = os.path.join(pad, "winddown.wav")

    def afspelen():
        try:
            if os.path.exists(activation):
                act = pygame.mixer.Sound(activation)
                act.play()
                print(f"[{code}] Activatie...")
                while pygame.mixer.get_busy():
                    time.sleep(0.1)

            if os.path.exists(main):
                alarm = pygame.mixer.Sound(main)
                alarm.play()
                print(f"[{code}] Alarmtoon gestart")
                actieve_sirenes[code] = {"winddown": winddown if os.path.exists(winddown) else None}
        except Exception as e:
            print(f"[{code}] Fout bij afspelen: {e}")

    threading.Thread(target=afspelen, daemon=True).start()

@app.route("/start", methods=["POST"])
def start():
    data = request.json
    code = data.get("code")
    toon = data.get("toon")
    duur = data.get("duur", "3min.wav")

    if not code or not toon:
        return jsonify({"error": "code en toon zijn verplicht"}), 400

    speel_sirene(code, toon, duur)
    return jsonify({"status": "gestart"}), 200

@app.route("/stop", methods=["POST"])
def stop():
    code = request.json.get("code")

    if not code:
        return jsonify({"error": "code is verplicht"}), 400

    pygame.mixer.stop()

    if code in actieve_sirenes:
        wind = actieve_sirenes[code].get("winddown")
        if wind:
            try:
                wind_sound = pygame.mixer.Sound(wind)
                wind_sound.play()
                print(f"[{code}] Winddown afgespeeld")
            except Exception as e:
                print(f"[{code}] Fout bij winddown: {e}")
        actieve_sirenes.pop(code)

    return jsonify({"status": "gestopt"}), 200

@app.route("/")
def index():
    return "Sirene audio server actief"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5005)
