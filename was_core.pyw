import tkinter as tk
from flask import Flask, request, jsonify
import threading
import time
import socket
import pystray
from PIL import Image, ImageDraw
import os
import sys

# --- CONFIGURATIE ---
app = Flask(__name__)
clients = {}
running = True
DISCOVERY_PORT = 5005
FLASK_PORT = 5000

# --- SPLASH SCREEN CLASS ---
class CoreSplash:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("WAS Core Boot")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#1a1a1a")

        w, h = 400, 250
        x = (self.root.winfo_screenwidth() // 2) - (w // 2)
        y = (self.root.winfo_screenheight() // 2) - (h // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        tk.Label(self.root, text="🚨", font=("Arial", 40), bg="#1a1a1a").pack(pady=(40, 10))
        tk.Label(self.root, text="WAS CORE SERVER", font=("Arial", 18, "bold"), fg="white", bg="#1a1a1a").pack()
        self.status_lbl = tk.Label(self.root, text="Initialiseren...", font=("Arial", 10), fg="#888888", bg="#1a1a1a")
        self.status_lbl.pack(pady=10)
        
        self.progress_canvas = tk.Canvas(self.root, width=300, height=4, bg="#333", highlightthickness=0)
        self.progress_canvas.pack(pady=20)
        self.bar = self.progress_canvas.create_rectangle(0, 0, 0, 4, fill="#A82424", width=0)

    def update_progress(self, val, text=None):
        if text: self.status_lbl.configure(text=text)
        self.progress_canvas.coords(self.bar, 0, 0, val * 3, 4)
        self.root.update()

# --- NETWERK & SERVER LOGICA ---

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    client_ip = request.remote_addr
    clients[client_ip] = {
        "hostname": data.get('hostname', 'Onbekend Station'),
        "last_seen": time.time()
    }
    return jsonify({"status": "success"}), 200

@app.route('/get_clients', methods=['GET'])
def get_clients():
    return jsonify(clients), 200

def broadcast_presence():
    """Slingert elke 5 seconden een UDP pakketje het netwerk op voor Auto-Discovery."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    message = "WAS_CORE_DISCOVERY_v1".encode('utf-8')
    
    while running:
        try:
            sock.sendto(message, ('<broadcast>', DISCOVERY_PORT))
        except:
            pass
        time.sleep(5)

def cleanup_loop():
    """Verwijdert clients die langer dan 60 seconden stil zijn."""
    while running:
        now = time.time()
        to_remove = [ip for ip, info in clients.items() if now - info['last_seen'] > 60]
        for ip in to_remove:
            del clients[ip]
        time.sleep(10)

def run_flask():
    app.run(host='0.0.0.0', port=FLASK_PORT, debug=False, use_reloader=False)

# --- SYSTEM TRAY LOGICA ---

def create_tray_icon():
    image = Image.new('RGB', (64, 64), color=(30, 30, 30))
    d = ImageDraw.Draw(image)
    d.ellipse((10, 10, 54, 54), fill=(168, 36, 36))
    return image

def on_quit(icon, item):
    global running
    running = False
    icon.stop()
    os._exit(0)

def setup_tray():
    icon = pystray.Icon("WAS_Core", create_tray_icon(), "WAS Core Server")
    
    def get_menu(icon):
        return pystray.Menu(
            pystray.MenuItem(f"WAS Core Actief", lambda: None, enabled=False),
            pystray.MenuItem(f"Clients Online: {len(clients)}", lambda: None, enabled=False),
            pystray.MenuItem("Afsluiten", on_quit)
        )

    icon.menu = get_menu(icon)
    
    # Update de teller in het menu elke 5 seconden
    def update_loop(icon):
        while running:
            time.sleep(5)
            icon.menu = get_menu(icon)
            icon.update_menu()

    threading.Thread(target=update_loop, args=(icon,), daemon=True).start()
    icon.run()

# --- MAIN ---

if __name__ == '__main__':
    # 1. Start Splash Screen
    splash = CoreSplash()
    
    # Stap voor stap opstarten met visuele voortgang
    splash.update_progress(20, "API Server voorbereiden...")
    threading.Thread(target=run_flask, daemon=True).start()
    time.sleep(0.5)

    splash.update_progress(50, "Auto-Discovery opstarten...")
    threading.Thread(target=broadcast_presence, daemon=True).start()
    time.sleep(0.5)

    splash.update_progress(80, "Opschoon-service activeren...")
    threading.Thread(target=cleanup_loop, daemon=True).start()
    time.sleep(0.5)

    splash.update_progress(100, "Gereed!")
    time.sleep(0.5)
    
    # 2. Sluit Splash en start Tray
    splash.root.destroy()
    setup_tray()