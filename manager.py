import customtkinter as ctk
from tkintermapview import TkinterMapView
from flask import Flask, request
import threading
import requests
import os
import glob
import socket
import math

# --- CONFIGURATIE ---
MANAGER_IP = "172.16.1.42"
REGISTRATION_PORT = 5001
CLIENT_PORT = 5000
TEMPLATE_DIR = "templates"

class AlertManager(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("WAS - Command Center Assen")
        self.geometry("1400x900")
        ctk.set_appearance_mode("dark")

        # Data & Discovery
        self.active_clients = {} # {IP: Hostname}
        self.templates = self.load_templates()
        self.current_circle = None

        # Start Discovery Server (Ontvangt hartslagen van clients)
        self.start_registration_server()

        # UI Opbouw
        self.setup_ui()
        
        # Initialiseer de eerste template preview
        self.update_preview()

    def load_templates(self):
        if not os.path.exists(TEMPLATE_DIR): 
            os.makedirs(TEMPLATE_DIR)
            # Maak een standaard template als de map leeg is
            with open(f"{TEMPLATE_DIR}/STANDAARD.txt", "w") as f:
                f.write("MELDING: {type} OP LOCATIE {locatie}. ACTIE: {actie}.")
        
        data = {}
        for f in glob.glob(f"{TEMPLATE_DIR}/*.txt"):
            name = os.path.basename(f).replace(".txt", "")
            with open(f, 'r', encoding='utf-8') as file:
                data[name] = file.read(512)
        return data

    def start_registration_server(self):
        reg_app = Flask(__name__)
        @reg_app.route('/register', methods=['POST'])
        def register():
            client_ip = request.remote_addr
            data = request.json
            hostname = data.get('hostname', 'Onbekend')
            self.active_clients[client_ip] = hostname
            self.update_status_label()
            return {"status": "ok"}, 200
        
        threading.Thread(target=lambda: reg_app.run(host='0.0.0.0', port=REGISTRATION_PORT), daemon=True).start()

    def setup_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- SIDEBAR ---
        self.sidebar = ctk.CTkFrame(self, width=350, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        ctk.CTkLabel(self.sidebar, text="🚨 WAS MANAGER", font=("Arial", 22, "bold")).pack(pady=20)
        
        self.status_lbl = ctk.CTkLabel(self.sidebar, text="Clients online: 0", text_color="#4CAF50")
        self.status_lbl.pack()

        # 1. Incident Config & Variabelen
        ctk.CTkLabel(self.sidebar, text="--- INCIDENT CONFIG ---", font=("Arial", 11, "bold")).pack(pady=(20, 5))
        
        self.temp_menu = ctk.CTkComboBox(self.sidebar, values=list(self.templates.keys()), command=self.update_preview)
        self.temp_menu.pack(pady=5, padx=20, fill="x")

        self.opt_type = ctk.CTkComboBox(self.sidebar, values=["BRAND", "GASLEK", "ONGEVAL", "TEST", "ONTREIGELING"], command=self.update_preview)
        self.opt_type.set("BRAND")
        self.opt_type.pack(pady=2, padx=20, fill="x")

        self.opt_actie = ctk.CTkComboBox(self.sidebar, values=["Blijf binnen", "Evacueer direct", "Ga naar binnen, sluit ramen/deuren en stem af op de rampenzender RTV Drenthe", "Volg instructies"], command=self.update_preview)
        self.opt_actie.set("Evacueer direct")
        self.opt_actie.pack(pady=2, padx=20, fill="x")

        # LOCATIE VELD (Met Live Update)
        ctk.CTkLabel(self.sidebar, text="--- LOCATIE ---", font=("Arial", 11, "bold")).pack(pady=(15, 5))
        self.location_entry = ctk.CTkEntry(self.sidebar, placeholder_text="Bijv. Sector A, Kantine...")
        self.location_entry.pack(pady=5, padx=20, fill="x")
        self.location_entry.bind("<KeyRelease>", self.update_preview)

        # 2. Audio & Signalering
        ctk.CTkLabel(self.sidebar, text="--- AUDIO & SIGNAAL ---", font=("Arial", 11, "bold")).pack(pady=(15, 5))
        
        self.audio_sel = ctk.CTkComboBox(self.sidebar, values=["attention.mp3", "fire_tone.mp3", "gas_alert.mp3", "none"])
        self.audio_sel.set("attention.mp3")
        self.audio_sel.pack(pady=5, padx=20, fill="x")

        self.fsk_var = ctk.BooleanVar(value=True)
        self.fsk_check = ctk.CTkCheckBox(self.sidebar, text="Verzend FSK Signaal", variable=self.fsk_var)
        self.fsk_check.pack(pady=5)

        # 3. Preview & Verzend
        ctk.CTkLabel(self.sidebar, text="--- BERICHT PREVIEW ---", font=("Arial", 11, "bold")).pack(pady=(15, 5))
        self.msg_title = ctk.CTkEntry(self.sidebar, placeholder_text="Titel (bijv. PRIO 1)")
        self.msg_title.insert(0, "MELDING")
        self.msg_title.pack(pady=5, padx=20, fill="x")

        self.msg_body = ctk.CTkTextbox(self.sidebar, height=100)
        self.msg_body.pack(pady=5, padx=20, fill="x")

        self.alert_level = ctk.CTkComboBox(self.sidebar, values=["Level 1: Notificatie", "Level 2: Ticker Balk", "Level 3: Full-screen"])
        self.alert_level.set("Level 2: Ticker Balk")
        self.alert_level.pack(pady=10, padx=20, fill="x")

        # ACTIE KNOPPEN
        self.send_btn = ctk.CTkButton(self.sidebar, text="NU UITZENDEN", fg_color="#A82424", 
                                     font=("Arial", 14, "bold"), command=lambda: self.broadcast(is_clear=False))
        self.send_btn.pack(pady=(20, 5), padx=20, fill="x")

        self.cancel_btn = ctk.CTkButton(self.sidebar, text="STOP MELDING (STIL)", fg_color="#555555", 
                                       command=lambda: self.broadcast(is_clear=True, silent=True))
        self.cancel_btn.pack(pady=5, padx=20, fill="x")

        self.clear_btn = ctk.CTkButton(self.sidebar, text="ALL CLEAR (SIGNAAL)", fg_color="#2E7D32", 
                                      command=lambda: self.broadcast(is_clear=True, silent=False))
        self.clear_btn.pack(pady=5, padx=20, fill="x")

        # --- MAP ---
        self.map_widget = TkinterMapView(self, corner_radius=0)
        self.map_widget.grid(row=0, column=1, sticky="nsew")
        self.map_widget.set_position(52.9927, 6.5642) # Centraal Assen
        self.map_widget.set_zoom(13)
        self.map_widget.add_left_click_map_command(self.map_click)

    def update_status_label(self):
        self.status_lbl.configure(text=f"Clients online: {len(self.active_clients)}")

    def update_preview(self, _=None):
        sel = self.temp_menu.get()
        if sel in self.templates:
            txt = self.templates[sel]
            # Live vervanging van de placeholders
            txt = txt.replace("{type}", self.opt_type.get())
            txt = txt.replace("{actie}", self.opt_actie.get())
            txt = txt.replace("{locatie}", self.location_entry.get().upper())
            
            self.msg_body.delete("0.0", "end")
            self.msg_body.insert("0.0", txt)

    def map_click(self, coords):
        if self.current_circle: self.current_circle.delete()
        radius = 0.01 
        pts = [(coords[0] + radius*math.cos(math.radians(i)), coords[1] + radius*math.sin(math.radians(i))) for i in range(0, 361, 15)]
        self.current_circle = self.map_widget.set_polygon(pts, fill_color="#A82424", outline_color="red", border_width=2)

    def broadcast(self, is_clear=False, silent=False):
        if is_clear:
            payload = {
                "level": 0, 
                "title": "VEILIG / ALL CLEAR", 
                "location": "",
                "message": "De situatie is onder controle. Het gevaar is geweken.",
                "audio": "all_clear.mp3" if not silent else "none",
                "fsk": False
            }
        else:
            level_str = self.alert_level.get()
            level = int(level_str.split(":")[0][-1])
            payload = {
                "level": level,
                "title": self.msg_title.get(),
                "location": self.location_entry.get(),
                "message": self.msg_body.get("0.0", "end-1c"),
                "audio": self.audio_sel.get(),
                "fsk": self.fsk_var.get()
            }

        def run():
            dead_clients = []
            for ip in list(self.active_clients.keys()):
                try:
                    requests.post(f"http://{ip}:{CLIENT_PORT}/alert", json=payload, timeout=2)
                except:
                    dead_clients.append(ip)
            
            for ip in dead_clients:
                if ip in self.active_clients: del self.active_clients[ip]
            self.update_status_label()

        threading.Thread(target=run, daemon=True).start()

if __name__ == "__main__":
    app = AlertManager()
    app.mainloop()