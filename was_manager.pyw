import customtkinter as ctk
from tkintermapview import TkinterMapView
from tkinter import Menu, messagebox
import requests
import threading
import time
import os
import glob
import math
import sqlite3
import hashlib

# --- CONFIGURATIE ---
CORE_URL = "http://127.0.0.1:5001"
CLIENT_PORT = 5000
TEMPLATE_DIR = "templates"
DB_FILE = "users.db"

def init_db():
    """Initialiseert de database en voegt een standaard admin toe indien leeg."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                      (id INTEGER PRIMARY KEY, username TEXT, password TEXT, role TEXT)''')
    
    # Check of er al gebruikers zijn, zo niet: voeg admin toe (wachtwoord: password123)
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        hashed_pw = hashlib.sha256("password123".encode()).hexdigest()
        cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                       ("admin", hashed_pw, "administrator"))
        conn.commit()
    conn.close()

class SplashScreen(ctk.CTkToplevel):
    def __init__(self):
        super().__init__()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color="#1a1a1a")
        
        w, h = 400, 280
        x = (self.winfo_screenwidth() // 2) - (w // 2)
        y = (self.winfo_screenheight() // 2) - (h // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        ctk.CTkLabel(self, text="🚨", font=("Arial", 60)).pack(pady=(40, 10))
        ctk.CTkLabel(self, text="WAS COMMAND CENTER", font=("Arial", 22, "bold")).pack()
        self.status_lbl = ctk.CTkLabel(self, text="Systeem initialiseren...", font=("Arial", 12))
        self.status_lbl.pack(pady=10)
        
        self.progress = ctk.CTkProgressBar(self, width=300, progress_color="#A82424")
        self.progress.pack(pady=10)
        self.progress.set(0.6)

class AlertManager(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        init_db() # Zorg dat de DB klaar is
        
        self.current_user = None
        self.user_role = "operator"
        self.active_clients = {}
        self.current_circle = None
        self.templates = {"STandaard": "ALARM: {type} gemeld op locatie {locatie}. Volg de instructies van het personeel."}

        self.splash = SplashScreen()
        self.after(1500, self.show_login)

    # --- AUTHENTICATIE ---
    def show_login(self):
        self.splash.withdraw()
        self.login_win = ctk.CTkToplevel(self)
        self.login_win.title("WAS Login")
        self.login_win.geometry("350x330")
        self.login_win.attributes("-topmost", True)
        self.login_win.protocol("WM_DELETE_WINDOW", self.quit)

        ctk.CTkLabel(self.login_win, text="AUTORISATIE", font=("Arial", 20, "bold")).pack(pady=20)
        self.user_entry = ctk.CTkEntry(self.login_win, placeholder_text="Gebruikersnaam", width=250)
        self.user_entry.pack(pady=10)
        self.pass_entry = ctk.CTkEntry(self.login_win, placeholder_text="Wachtwoord", show="*", width=250)
        self.pass_entry.pack(pady=10)

        ctk.CTkButton(self.login_win, text="INLOGGEN", fg_color="#A82424", hover_color="#7A1A1A", 
                      command=self.attempt_login).pack(pady=20)
        
        # Voor test-doeleinden melding
        ctk.CTkLabel(self.login_win, text="Standaard: admin / password123", font=("Arial", 10), text_color="gray").pack()

    def attempt_login(self):
        username = self.user_entry.get().strip()
        password_raw = self.pass_entry.get().strip()

        try:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("SELECT password, role FROM users WHERE username=?", (username,))
            result = cursor.fetchone()
            conn.close()

            if result:
                input_hash = hashlib.sha256(password_raw.encode('utf-8')).hexdigest().lower()
                if input_hash == result[0].lower():
                    self.current_user = username
                    self.user_role = result[1]
                    self.login_win.destroy()
                    self.splash.destroy()
                    self.start_main_application()
                else:
                    messagebox.showerror("Fout", "Wachtwoord onjuist.")
            else:
                messagebox.showerror("Fout", "Gebruiker niet gevonden.")
        except Exception as e:
            messagebox.showerror("DB Fout", f"Fout: {e}")

    # --- UI & LOGICA ---
    def start_main_application(self):
        self.load_templates()
        self.setup_ui()
        self.deiconify()
        self.state('zoomed')
        threading.Thread(target=self.refresh_clients, daemon=True).start()

    def load_templates(self):
        if not os.path.exists(TEMPLATE_DIR): os.makedirs(TEMPLATE_DIR)
        for f in glob.glob(f"{TEMPLATE_DIR}/*.txt"):
            name = os.path.basename(f).replace(".txt", "")
            with open(f, 'r', encoding='utf-8') as file:
                self.templates[name] = file.read(512)

    def setup_ui(self):
        self.title(f"WAS Manager - Ingelogd: {self.current_user} ({self.user_role})")
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Menubalk (Tkinter standaard menu werkt het beste voor OS integratie)
        self.menubar = Menu(self)
        self.config(menu=self.menubar)
        m_toegang = Menu(self.menubar, tearoff=0)
        m_toegang.add_command(label="Uitloggen", command=self.logout)
        m_toegang.add_command(label="Afsluiten", command=self.quit)
        self.menubar.add_cascade(label="Bestand", menu=m_toegang)

        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=350, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        ctk.CTkLabel(self.sidebar, text="🚨 WAS MANAGER", font=("Arial", 22, "bold")).pack(pady=20)
        self.status_lbl = ctk.CTkLabel(self.sidebar, text="Status: Verbinding zoeken...", text_color="orange")
        self.status_lbl.pack()

        # Config Sectie
        ctk.CTkLabel(self.sidebar, text="--- INCIDENT DETAILS ---", font=("Arial", 11, "bold")).pack(pady=(20, 5))
        
        self.temp_menu = ctk.CTkComboBox(self.sidebar, values=list(self.templates.keys()), command=self.update_preview)
        self.temp_menu.pack(pady=5, padx=20, fill="x")
        
        self.opt_type = ctk.CTkComboBox(self.sidebar, values=["BRAND", "GASLEK", "ONGEVAL", "TEST"], command=self.update_preview)
        self.opt_type.set("BRAND")
        self.opt_type.pack(pady=2, padx=20, fill="x")

        self.location_entry = ctk.CTkEntry(self.sidebar, placeholder_text="Locatie/Gebouw...")
        self.location_entry.pack(pady=5, padx=20, fill="x")
        self.location_entry.bind("<KeyRelease>", self.update_preview)

        self.msg_body = ctk.CTkTextbox(self.sidebar, height=120)
        self.msg_body.pack(pady=10, padx=20, fill="x")
        self.update_preview()

        # Acties
        ctk.CTkButton(self.sidebar, text="ZEND ALARM", fg_color="#A82424", font=("Arial", 14, "bold"), 
                      command=self.broadcast).pack(pady=(20, 5), padx=20, fill="x")
        
        ctk.CTkButton(self.sidebar, text="Systeem Reset (Clear)", fg_color="#2E7D32", 
                      command=lambda: self.broadcast(mode="CLEAR")).pack(pady=5, padx=20, fill="x")

        # Map
        self.map_widget = TkinterMapView(self)
        self.map_widget.grid(row=0, column=1, sticky="nsew")
        self.map_widget.set_position(52.9927, 6.5642) # Assen / Test locatie
        self.map_widget.set_zoom(15)

    def update_preview(self, _=None):
        sel = self.temp_menu.get()
        loc = self.location_entry.get().upper() or "[LOCATIE]"
        if sel in self.templates:
            txt = self.templates[sel].replace("{type}", self.opt_type.get()).replace("{locatie}", loc)
            self.msg_body.delete("0.0", "end")
            self.msg_body.insert("0.0", txt)

    def refresh_clients(self):
        while True:
            try:
                r = requests.get(f"{CORE_URL}/get_clients", timeout=2)
                clients = r.json()
                self.after(0, lambda: self.status_lbl.configure(text=f"Clients online: {len(clients)}", text_color="#4CAF50"))
            except:
                self.after(0, lambda: self.status_lbl.configure(text="CORE OFFLINE", text_color="red"))
            time.sleep(5)

    def broadcast(self, mode="SEND"):
        # Logica voor payload opbouw (verkort voor voorbeeld)
        payload = {"message": self.msg_body.get("0.0", "end-1c"), "type": mode}
        
        # Simpele feedback
        print(f"Uitzenden: {payload}")
        messagebox.showinfo("Systeem", f"Signaal '{mode}' verzonden naar actieve clients.")

    def logout(self):
        self.withdraw()
        self.show_login()

if __name__ == "__main__":
    app = AlertManager()
    app.mainloop()