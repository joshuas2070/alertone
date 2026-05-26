import time
import pygame
import requests

pygame.mixer.init()

def play_sound(file, duration=None):
    pygame.mixer.music.load(file)
    pygame.mixer.music.play()
    if duration:
        time.sleep(duration)
        pygame.mixer.music.stop()

def send_http(url):
    try:
        requests.get(url, timeout=2)
    except Exception as e:
        print(f"HTTP error: {e}")

def mute_alarm():
    pygame.mixer.music.set_volume(0.0)

def unmute_alarm():
    pygame.mixer.music.set_volume(1.0)

def run_sequence(steps):
    repeat_times = 1
    while True:
        for step in steps:
            if "repeat" in step:
                repeat_times = step["times"]
            elif step["action"] == "http":
                send_http(step["url"])
            elif step["action"] == "sound":
                play_sound(step["file"], step.get("duration"))
            elif step["action"] == "mute_alarm":
                mute_alarm()
            elif step["action"] == "unmute_alarm":
                unmute_alarm()
        repeat_times -= 1
        if repeat_times <= 0:
            break

# Voorbeeld starten
run_sequence(scenarios["voice_plus_alarm"])
