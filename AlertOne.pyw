import tkinter as tk
from tkinter import messagebox, Toplevel, Listbox, Scrollbar, Canvas
from datetime import datetime
from configuratie import ConfiguratieVenster
#from monitor import MonitorVenster

import pygame
import threading
import time
import os
import requests
import socket
import ctypes
import platform
import json

from configuratie import laad_config

with open("tone_names.json", "r") as f:
    DISPLAY_NAMES = json.load(f)

config = laad_config()

def get_os_name():
    os_name = platform.system()
    version = platform.release()

    if os_name == "Windows":
        return f"Windows {version}"
    elif os_name == "Linux":
        distro = platform.linux_distribution()[0] if hasattr(platform, "linux_distribution") else "Linux"
        return f"{distro} {version}"
    elif os_name == "Darwin":
        return f"macOS {version}"
    else:
        return f"{os_name} {version}"

class SireneApp:
    def __init__(self, root):
        self.root = root
        self.root.grab_set()
        self.root.focus_force()
        self.root.title(f"Waarschuwingsstelsel Bedienpost 7.83")
        self.root.geometry("500x700")
        self.root.resizable(False, False)

        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(32)

        self.geluidsgroepen = [
            "Westminster Chimes", "ding","Test (voice)", "pre-test (voice)", "bliksem (voice)", "Warning NL",
            "Technisch testalarm NL", "Steady", "Wail", "fast-wail", "Whoop",
            "Yelp", "Yeow", "Alt-stdy", "Alt-wail", "pls-stdy", "pls-wail",
            "3X-HILO-STDY", "Air-Horn", "Gradual Horn", "Bell", "Wilhelmus", "sirobanner", 
            "Happy B-Day", "thomas_tank", "tm12", "code3", "code4"
        ]

        self.sirenes = {}
        self.groepen = {}
        self.geselecteerd = []
        self.actieve_sirenes = {}

        self.setup_gui()
        self.load_was_file("configuratie.was")

    def setup_gui(self):
        tk.Label(self.root, text="Geluidsgroep:").pack()
        self.groep_var = tk.StringVar(value=self.geluidsgroepen[0])

        keuzemenu = tk.OptionMenu(self.root, self.groep_var, *self.geluidsgroepen)
        menu = keuzemenu["menu"]
        menu.delete(0, "end")
        for g in self.geluidsgroepen:
            display = DISPLAY_NAMES.get(g, g)
            menu.add_command(label=display, command=tk._setit(self.groep_var, g))
        keuzemenu.pack(pady=5)

        hoofd_frame = tk.Frame(self.root)
        hoofd_frame.pack(pady=5)

        selectie_frame = tk.Frame(hoofd_frame)
        selectie_frame.pack(side=tk.LEFT, padx=5, pady=5)

        tk.Label(selectie_frame, text="Geselecteerde sirenes:").pack(anchor="w")

        selectiebox_frame = tk.Frame(selectie_frame)
        selectiebox_frame.pack()
        self.selectiebox = tk.Text(selectiebox_frame, height=28, width=45, state='disabled', wrap="none")
        scrollbar = Scrollbar(selectiebox_frame, command=self.selectiebox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.selectiebox.configure(yscrollcommand=scrollbar.set)
        self.selectiebox.pack(side=tk.LEFT, fill=tk.BOTH)

        knopkolom = tk.Frame(hoofd_frame)
        knopkolom.pack(side=tk.LEFT, padx=10)

        tk.Label(knopkolom, text="Selecteren").pack(pady=(0, 5))
        tk.Button(knopkolom, text="Sirenes", width=15, command=self.open_sirene_selectie).pack(pady=2)
        tk.Button(knopkolom, text="Groepen", width=15, command=self.open_groep_selectie).pack(pady=2)

        onder_frame = tk.Frame(self.root)
        onder_frame.pack(fill=tk.X, padx=20, pady=10)

        def toggle_wijzig():
            self.selectiebox.config(state="normal" if self.selectiebox["state"] == "disabled" else "disabled")

        def save_instellingen():
            try:
                with open("selectie_config.txt", "w", encoding="utf-8") as f:
                    f.write(f"TOON={self.groep_var.get()}\n")
                    for item in self.geselecteerd:
                        f.write(f"SIRENE={item}\n")
                messagebox.showinfo("Opgeslagen", "Instellingen zijn opgeslagen.")
            except Exception as e:
                messagebox.showerror("Fout", f"Opslaan mislukt: {e}")

        tk.Button(onder_frame, text="Wijzigen", command=toggle_wijzig, font=("Helvetica", 10), width=8).pack(side=tk.LEFT, padx=(0, 10))
        tk.Button(onder_frame, text="Wissen", command=self.clear_selectie, font=("Helvetica", 10), width=5).pack(side=tk.LEFT, padx=(0, 10))
        tk.Button(onder_frame, text="OK", command=save_instellingen, font=("Helvetica", 10), width=5).pack(side=tk.LEFT, padx=(0, 10))
        tk.Button(onder_frame, text="Annuleren", command=self.root.quit, font=("Helvetica", 10), width=8).pack(side=tk.LEFT, padx=(0, 10))
        tk.Button(onder_frame, text="Start", command=self.start_confirm, font=("Helvetica", 11, "bold"), width=10, padx=4, pady=4).pack(side=tk.RIGHT)

    def clear_selectie(self):
        self.geselecteerd.clear()
        self.update_selectiebox()

    def stop_audio(self):
        print("Stop audio gestart")
        pygame.mixer.stop()
        pygame.mixer.music.stop()
        for code, data in self.actieve_sirenes.items():
            if data.get("winddown") and data.get("winddown_path"):
                try:
                    sound = pygame.mixer.Sound(data["winddown_path"])
                    sound.set_volume(1.0)
                    sound.play()
                    print(f"[{code}] Winddown gestart")
                except Exception as e:
                    print(f"[{code}] Fout bij winddown: {e}")

            signal_links = data.get("signal_links", {})
            if "STOP" in signal_links:
                threading.Thread(target=self.send_request, args=(signal_links["STOP"], code, "STOP")).start()

    def send_request(self, url, code, typ, retries=2):
        """Verzendt HTTP request met logging en retries."""
        for attempt in range(retries + 1):
            try:
                r = requests.get(url, timeout=5)
                print(f"[{code}] {typ}-request verzonden, status: {r.status_code}")
                return True
            except Exception as e:
                print(f"[{code}] {typ}-request poging {attempt+1} mislukt: {e}")
                time.sleep(0.5)
        print(f"[{code}] {typ}-request definitief mislukt.")
        return False

    def load_was_file(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                mode = None
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if line == "[SIRENES]":
                        mode = "sirenes"
                        continue
                    elif line == "[GROEPEN]":
                        mode = "groepen"
                        continue

                    if mode == "sirenes":
                        code = line.split()[0]
                        self.sirenes[code] = line
                    elif mode == "groepen":
                        if '=' in line:
                            naam, codes = line.split("=", 1)
                            code_list = [c.strip() for c in codes.split(",")]
                            self.groepen[naam.strip()] = code_list
        except FileNotFoundError:
            messagebox.showerror("Fout", f"Bestand '{path}' niet gevonden.")

    def open_sirene_selectie(self):
        self.open_selectievenster(self.sirenes.values(), "Sirenes", is_groep=False)

    def open_groep_selectie(self):
        self.open_selectievenster(self.groepen.keys(), "Groepen", is_groep=True)

    def open_selectievenster(self, lijst, titel, is_groep=False):
        win = Toplevel(self.root)
        win.title(f"Selecteer {titel.lower()}")
        win.attributes('-topmost', True)
        win.grab_set()

        def bevestig_selectie():
            indices = listbox.curselection()
            for i in indices:
                item = listbox.get(i)
                if is_groep:
                    codes = self.groepen[item]
                    for code in codes:
                        naam = self.sirenes.get(code)
                        if naam and naam not in self.geselecteerd:
                            self.geselecteerd.append(naam)
                else:
                    if item not in self.geselecteerd:
                        self.geselecteerd.append(item)
            self.update_selectiebox()
            win.destroy()

        listbox_frame = tk.Frame(win)
        listbox_frame.pack(pady=5)
        scrollbar = Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        listbox = Listbox(listbox_frame, selectmode=tk.MULTIPLE, width=50, yscrollcommand=scrollbar.set)
        for item in lijst:
            listbox.insert(tk.END, item)
        listbox.pack()
        scrollbar.config(command=listbox.yview)

        tk.Button(win, text="Bevestig selectie", command=bevestig_selectie).pack(pady=5)

    def update_selectiebox(self):
        self.selectiebox.config(state='normal')
        self.selectiebox.delete('1.0', tk.END)
        for item in self.geselecteerd:
            self.selectiebox.insert(tk.END, item + "\n")
        self.selectiebox.config(state='disabled')

    def start_confirm(self):
        if not self.geselecteerd:
            messagebox.showwarning("Geen selectie", "Selecteer eerst sirenes.")
            return
        confirm = messagebox.askyesno(" ", "Wilt u dit alarm daadwerkelijk versturen?")
        if confirm:
            self.log_actie()
            self.start_activatieproces()

    def start_activatieproces(self):
        toon = self.groep_var.get()
        print(f"Start activatieproces voor groep: {toon}")

        duur = "1min.wav" if toon.startswith("S0") else "3min.wav"
        base_path = os.path.abspath("sound")
        self.actieve_sirenes = {}

        def speel_sirene(code):
            toon_folder = toon.replace(":", "_")
            dir_path = os.path.join(base_path, code, toon_folder)

            activ_path = os.path.join(dir_path, "activation.wav")
            alarm_path = os.path.join(dir_path, duur)
            winddown_path = os.path.join(dir_path, "winddown.wav")
            signal_file = os.path.join(dir_path, f"{toon}.signal")

            signal_links = {}
            if os.path.isfile(signal_file):
                with open(signal_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if '=' in line:
                            k, v = line.strip().split("=", 1)
                            signal_links[k.upper()] = v.strip()
                if "START" in signal_links:
                    threading.Thread(target=self.send_request, args=(signal_links["START"], code, "START")).start()

            naamregel = next((n for n in self.geselecteerd if n.startswith(code)), "")
            winddown_enabled = " -nw" not in naamregel and " -nw" not in toon

            if not os.path.isfile(activ_path):
                print(f"[{code}] Activatietoon niet gevonden: {activ_path}")
                return

            try:
                activ_sound = pygame.mixer.Sound(activ_path)
                channel = activ_sound.play()
                print(f"[{code}] Activatietoon starten")
                while channel.get_busy():
                    time.sleep(0.1)

                pygame.mixer.stop()
                time.sleep(0.1)

                if os.path.isfile(alarm_path):
                    alarm_sound = pygame.mixer.Sound(alarm_path)
                    alarm_sound.set_volume(1.0)
                    alarm_sound.play()
                    print(f"[{code}] Alarmtoon gestart")

                self.actieve_sirenes[code] = {
                    "winddown": winddown_enabled and os.path.isfile(winddown_path),
                    "winddown_path": winddown_path if os.path.isfile(winddown_path) else None,
                    "signal_links": signal_links
                }

            except Exception as e:
                print(f"[{code}] Fout bij afspelen: {e}")

        for item in self.geselecteerd:
            parts = item.split()
            code = parts[0]
            threading.Thread(target=speel_sirene, args=(code,), daemon=True).start()

    def log_actie(self):
        with open("activatie_log.txt", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now()} - {self.groep_var.get()} gestart voor: {', '.join(self.geselecteerd)}\n")



import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk  # Zorg dat Pillow geïnstalleerd is

from initdb import init_db, check_user_password, get_user_groups, add_user, add_group, assign_user_to_group

def main():
    # Eerst deze functie definieren
    def afsluiten():
        if messagebox.askyesno("Afsluiten", "Weet je zeker dat je de applicatie wilt sluiten?"):
            root.destroy()
    init_db()

    current_user = None
    current_user_groups = []


    # Hoofdvenster
    root = tk.Tk()
    os_title = get_os_name()
    root.title(f"Waarschuwingsstelsel Bedienpost 7.83 ({os_title})")
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    root.geometry(f"{screen_width}x{screen_height}+0+0")
    root.configure(bg="#d3d3d3")

    # Menubalk
    menubar = tk.Menu(root)
    toegang_menu = tk.Menu(menubar, tearoff=0)
    toegang_menu.add_command(label="Uitloggen", command=lambda: restart())
    menubar.add_cascade(label="Toegang", menu=toegang_menu)

    alarmeren_menu = tk.Menu(menubar, tearoff=0)
    alarmeren_menu.add_command(label="Openen", command=lambda: SireneApp(tk.Toplevel(root)))
    menubar.add_cascade(label="Alarmeren", menu=alarmeren_menu)

    configuratie_menu = tk.Menu(menubar, tearoff=0)
    configuratie_menu.add_command(label="Openen", command=lambda: open_configuratie())
    menubar.add_cascade(label="Configuratie", menu=configuratie_menu)

    for menu in ["Evalueren", "Onderhoud", "Memo", "Beheer"]:
        menubar.add_cascade(label=menu, menu=tk.Menu(menubar, tearoff=0))

    venster_menu = tk.Menu(menubar, tearoff=0)
    venster_menu.add_command(label="Sluiten", command=afsluiten)
    menubar.add_cascade(label="Venster", menu=venster_menu)


    root.config(menu=menubar)

    # Deactiveer menu's
    for menu in [toegang_menu, alarmeren_menu, configuratie_menu]:
        for i in range(menu.index("end") + 1):
            menu.entryconfig(i, state="disabled")

    # Statusbalk
    status_balk = tk.Frame(root, bg="white", height=25)
    status_balk.pack(side=tk.BOTTOM, fill=tk.X)

    def get_local_ip():
        try:
            return socket.gethostbyname(socket.gethostname())
        except:
            return "Onbekend"

    lbl_ip = tk.Label(status_balk, text=f"Server-IP: {get_local_ip()}", bg="white", anchor="w")
    lbl_ip.pack(side=tk.LEFT, padx=10)

    indicator_canvas = Canvas(status_balk, bg="white", width=120, height=20, highlightthickness=0)
    indicator_canvas.pack(side=tk.RIGHT, padx=10)

    caps_circle = indicator_canvas.create_oval(0, 2, 16, 18, fill="gray")
    num_circle = indicator_canvas.create_oval(36, 2, 52, 18, fill="gray")
    scroll_circle = indicator_canvas.create_oval(72, 2, 88, 18, fill="gray")

    indicator_canvas.create_text(18, 10, text="Caps", anchor="w", font=("Arial", 8))
    indicator_canvas.create_text(54, 10, text="Num", anchor="w", font=("Arial", 8))
    indicator_canvas.create_text(90, 10, text="Scr", anchor="w", font=("Arial", 8))

    def get_key_states():
        caps = bool(ctypes.WinDLL("User32.dll").GetKeyState(0x14) & 1)
        num = bool(ctypes.WinDLL("User32.dll").GetKeyState(0x90) & 1)
        scroll = bool(ctypes.WinDLL("User32.dll").GetKeyState(0x91) & 1)
        return caps, num, scroll

    def update_key_indicators():
        caps, num, scroll = get_key_states()
        indicator_canvas.itemconfig(caps_circle, fill="green" if caps else "gray")
        indicator_canvas.itemconfig(num_circle, fill="green" if num else "gray")
        indicator_canvas.itemconfig(scroll_circle, fill="green" if scroll else "gray")
        root.after(500, update_key_indicators)

    update_key_indicators()

    # Loginvenster (altijd bovenop)
    login_win = tk.Toplevel(root)
    login_win.title("Waarschuwingsstelsel Bedienpost 7.84 ({os_title})")
    login_win.geometry("400x520")
    login_win.resizable(False, False)
    login_win.attributes("-topmost", True)

    try:
        img = Image.open("img/mod2008a.png")
        img = img.resize((200, 300))
        photo = ImageTk.PhotoImage(img)
        label_img = tk.Label(login_win, image=photo)
        label_img.image = photo
        label_img.pack(pady=10)
    except:
        tk.Label(login_win, text="Foto hier", font=("Helvetica", 14)).pack(pady=10)

    frm_form = tk.Frame(login_win)
    frm_form.pack(pady=20)

    tk.Label(frm_form, text="Gebruikersnaam:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
    entry_user = tk.Entry(frm_form, width=25)
    entry_user.grid(row=0, column=1, padx=5, pady=5)

    tk.Label(frm_form, text="Wachtwoord:").grid(row=1, column=0, sticky="w", padx=5, pady=5)
    entry_pwd = tk.Entry(frm_form, show="*", width=25)
    entry_pwd.grid(row=1, column=1, padx=5, pady=5)

    def login():
        nonlocal current_user, current_user_groups
        user = entry_user.get()
        pwd = entry_pwd.get()
        if check_user_password(user, pwd):
            current_user = user
            current_user_groups = get_user_groups(user)
            #tk.Label(root, text=f"Welkom, {current_user}", bg="#d3d3d3", font=("Helvetica", 16, "bold")).pack(pady=5)
            login_win.destroy()
            oefentoestel_btn.destroy()
            for menu in [toegang_menu, alarmeren_menu, configuratie_menu]:
                for i in range(menu.index("end") + 1):
                    menu.entryconfig(i, state="normal")
        else:
            messagebox.showerror("Inloggen", "Onjuiste gebruikersnaam of wachtwoord.")

    btn_login = tk.Button(frm_form, text="Inloggen", command=login, width=15)
    btn_login.grid(row=1, column=2, padx=10)

    oefentoestel_btn = tk.Button(login_win, text="Activeer oefentoestel", width=25)
    oefentoestel_btn.pack(pady=10)


    def open_configuratie():
        if "admin" in current_user_groups:
            ConfiguratieVenster(root)
        else:
            messagebox.showerror("Toegang geweigerd", "Je hebt geen rechten om configuratie te openen.")

    def restart():
        root.destroy()
        main()

    root.mainloop()



    login_win = tk.Tk()
    os_title = get_os_name()
    root.title(f"Waarschuwingsstelsel Bedienpost 7.83 ({os_title})")
    login_win.geometry("400x520")
    login_win.resizable(False, False)

 # Foto laden en tonen
    try:
        img = Image.open("img/mod2008a.png")  # Pas aan naar je eigen pad
        img = img.resize((200, 300))
        photo = ImageTk.PhotoImage(img)
        label_img = tk.Label(login_win, image=photo)
        label_img.image = photo  # Reference houden
        label_img.pack(pady=10)
    except Exception as e:
        print("Fout bij laden afbeelding:", e)
        label_img = tk.Label(login_win, text="Foto hier", font=("Helvetica", 14))
        label_img.pack(pady=10)

    frm_form = tk.Frame(login_win)
    frm_form.pack(pady=20)

    tk.Label(frm_form, text="Gebruikersnaam:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
    entry_user = tk.Entry(frm_form, width=30)
    entry_user.grid(row=0, column=1, padx=5, pady=5)

    tk.Label(frm_form, text="Wachtwoord:").grid(row=1, column=0, sticky="w", padx=5, pady=5)
    entry_pwd = tk.Entry(frm_form, show="*", width=30)
    entry_pwd.grid(row=1, column=1, padx=5, pady=5)

    def login():
        nonlocal current_user, current_user_groups
        user = entry_user.get()
        pwd = entry_pwd.get()
        if check_user_password(user, pwd):
            current_user = user
            current_user_groups = get_user_groups(user)
            login_win.destroy()
            #start_hoofdvenster()
        else:
            messagebox.showerror("Inloggen", "Onjuiste gebruikersnaam of wachtwoord.")

    btn_login = tk.Button(login_win, text="Inloggen", command=login, width=20)
    btn_login.pack(pady=20)

    login_win.mainloop()

if __name__ == "__main__":
    main()
