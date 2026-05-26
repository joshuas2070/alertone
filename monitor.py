from tkinter import filedialog
import tkinter as tk
from tkinter import ttk, messagebox, Toplevel
from tkintermapview import TkinterMapView
import threading
import subprocess
import time
import json
import datetime
import pygame
import math
import os
from PIL import Image, ImageTk

DATA_FILE = "sirenes.json"
PEELO_COORDS = (53.015, 6.559)

try:
    with open(DATA_FILE, 'r') as f:
        sirenes = json.load(f)
except FileNotFoundError:
    sirenes = []

pygame.mixer.init()


def play_sound(file_path):
    try:
        pygame.mixer.music.load(file_path)
        pygame.mixer.music.play()
    except Exception as e:
        messagebox.showerror("Fout bij afspelen geluid", str(e))


def ping(ip):
    if not ip:
        return False
    try:
        subprocess.check_output(
            ["ping", "-n" if os.name == "nt" else "-c", "1", ip],
            stderr=subprocess.DEVNULL
        )
        return True
    except subprocess.CalledProcessError:
        return False


def draw_circle_on_map(map_widget, lat, lon, radius_m, color="red", steps=36):
    R = 6378137
    lat_rad = math.radians(lat)
    d = radius_m / R
    points = []
    for i in range(steps):
        angle = 2 * math.pi * i / steps
        lat_offset = math.asin(math.sin(lat_rad) * math.cos(d) +
                               math.cos(lat_rad) * math.sin(d) * math.cos(angle))
        lon_offset = math.radians(lon) + math.atan2(
            math.sin(angle) * math.sin(d) * math.cos(lat_rad),
            math.cos(d) - math.sin(lat_rad) * math.sin(lat_offset)
        )
        points.append((math.degrees(lat_offset), math.degrees(lon_offset)))
    return map_widget.set_polygon(points, fill_color=color, outline_color=color, border_width=1, fill_opacity=0.15)


class SireneMonitorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Sirene Monitor - Peelo")
        self.root.geometry("1300x700")

        self.columns = ("Type", "Naam", "IP", "Status", "Straal (m)")

        # Kaart
        self.map_widget = TkinterMapView(self.root, width=900, height=700, corner_radius=0)
        self.map_widget.pack(side="left", fill="both", expand=True)
        self.map_widget.set_position(*PEELO_COORDS)
        self.map_widget.set_zoom(15)
        self.map_widget.add_left_click_map_command(self.on_map_click)

        # Init containers
        self.markers = []
        self.circles = []
        self.glows = []
        self.glow_images = {}
        self.rotation_angles = {}
        self.oscillating_dirs = {}
        self.previous_statuses = {}

        # Glow afbeeldingen
        try:
            self.rotational_img = Image.open("img/glow/rotational.png").convert("RGBA")
            self.omni_img = Image.open("img/glow/omni.png").convert("RGBA")
        except Exception as e:
            print("Kon glow PNG’s niet laden:", e)
            self.rotational_img = None
            self.omni_img = None

        self.pending_marker = None
        self.selected_coords_for_input = None
        self.edit_window = None

        # Sidebar
        self.sidebar = ttk.Frame(self.root, padding=10)
        self.sidebar.pack(side="right", fill="y")

        btn_frame = ttk.Frame(self.sidebar)
        btn_frame.pack(fill="x", pady=(0, 5))
        ttk.Button(btn_frame, text="➕ Toevoegen", command=self.add_device_window).pack(side="left", expand=True, fill="x")
        ttk.Button(btn_frame, text="✏️ Aanpassen", command=self.edit_device).pack(side="left", expand=True, fill="x")
        ttk.Button(btn_frame, text="🗑️ Verwijderen", command=self.delete_device).pack(side="left", expand=True, fill="x")
        ttk.Button(btn_frame, text="▶️ Testsignaal", command=self.play_test_signal).pack(side="left", expand=True, fill="x")
        ttk.Button(btn_frame, text="📋 Lijst venster", command=self.open_treeview_window).pack(side="left", expand=True, fill="x")

        ttk.Label(self.sidebar, text="Filter:").pack(anchor="w")
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add('write', self.filter_devices)
        self.filter_entry = ttk.Entry(self.sidebar, textvariable=self.filter_var)
        self.filter_entry.pack(fill="x")

        self.tree = ttk.Treeview(self.sidebar, columns=self.columns, show="headings", height=20)
        for col in self.columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=80 if col != "Naam" else 120)
        self.tree.pack(fill="both", expand=True, pady=(10, 0))
        self.tree.bind("<Double-1>", lambda e: self.edit_device())

        # Start threads
        threading.Thread(target=self.rotate_glows, daemon=True).start()
        threading.Thread(target=self.status_updater, daemon=True).start()

        # Init filter
        self.filtered_devices = sirenes
        self.update_ui()

    # --- Kaart interactie ---
    def on_map_click(self, coords):
        if self.pending_marker:
            self.pending_marker.delete()
        self.pending_marker = self.map_widget.set_marker(coords[0], coords[1], text="Geselecteerd")
        self.selected_coords_for_input = coords

        if self.edit_window:
            try:
                self.edit_window.entry_lat.delete(0, tk.END)
                self.edit_window.entry_lat.insert(0, str(coords[0]))
                self.edit_window.entry_lon.delete(0, tk.END)
                self.edit_window.entry_lon.insert(0, str(coords[1]))
            except Exception as e:
                print("Fout bij automatisch invullen lat/lon:", e)

    # --- Filter ---
    def filter_devices(self, *args):
        filter_text = self.filter_var.get().lower()
        self.filtered_devices = [d for d in sirenes if filter_text in d.get("name", "").lower()] if filter_text else sirenes
        self.update_ui_tree()

    # --- UI Update ---
    def update_ui_tree(self):
        if self.tree:
            self.tree.delete(*self.tree.get_children())
            for idx, d in enumerate(self.filtered_devices):
                status = "Online" if ping(d.get('ip', '')) else "Offline"
                self.tree.insert("", "end", iid=idx, values=(
                    d.get("type", "Onbekend"),
                    d.get("name", "-"),
                    d.get("ip", "-"),
                    status,
                    d.get("radius", "-")
                ))

    def update_ui(self):
        # Markers en cirkels verwijderen
        for m in self.markers:
            m.delete()
        self.markers.clear()
        for c in self.circles:
            self.map_widget.delete_polygon(c)
        self.circles.clear()
        for g in self.glows:
            self.map_widget.delete_polygon(g)
        self.glows.clear()

        if not hasattr(self, 'filtered_devices') or not self.filtered_devices:
            self.filtered_devices = sirenes

        for d in self.filtered_devices:
            try:
                lat = float(d.get('lat'))
                lon = float(d.get('lon'))
            except (TypeError, ValueError):
                continue

            status = ping(d.get('ip', ''))
            name = d.get('name', 'Onbekend')
            ip = d.get('ip', '-')

            if d.get('ip') in self.previous_statuses:
                if self.previous_statuses[d['ip']] and not status:
                    now = datetime.datetime.now().strftime("%H:%M:%S")
                    self.root.after(0, lambda n=name: messagebox.showwarning("Sirene Offline", f"'{n}' is zojuist offline gegaan om {now}."))
            self.previous_statuses[d['ip']] = status

            # Marker
            color = "green" if status else "red"
            marker = self.map_widget.set_marker(lat, lon, text=name, marker_color_circle=color)
            tooltip = f"Naam: {name}\nIP: {ip}\nStatus: {'Online' if status else 'Offline'}"
            marker.set_text(tooltip)
            marker.data = d
            self.markers.append(marker)

            # Straalcirkel
            try:
                radius = float(d.get("radius", 0))
                if radius > 0:
                    circle = draw_circle_on_map(self.map_widget, lat, lon, radius, color=color)
                    self.circles.append(circle)
            except Exception:
                pass

            # Glow PNG bij actief
            if status and self.rotational_img is not None:
                if d.get("mode") in ["directional", "rotational", "oscillating"]:
                    img_to_use = self.rotational_img if d.get("mode") != "oscillating" else self.omni_img
                    glow_marker = self.map_widget.set_marker(lat, lon, text="", icon=ImageTk.PhotoImage(img_to_use))
                    self.glow_images[name] = (img_to_use, glow_marker.icon, glow_marker)
                    self.rotation_angles[name] = self.rotation_angles.get(name, 0)
                    if d.get("mode") == "oscillating" and name not in self.oscillating_dirs:
                        self.oscillating_dirs[name] = 1

        self.update_ui_tree()

    # --- Rotatie animatie ---
    def rotate_glows(self):
        while True:
            time.sleep(0.05)
            for d in self.filtered_devices:
                name = d.get("name")
                mode = d.get("mode", "")
                if mode not in ["directional", "rotational", "oscillating"]:
                    continue
                if name not in self.glow_images:
                    continue

                speed = float(d.get("rotation_speed", 1))
                angle = self.rotation_angles.get(name, 0)

                if mode == "oscillating":
                    dir_ = self.oscillating_dirs.get(name, 1)
                    angle += dir_ * speed
                    if angle >= 360:
                        angle = 360
                        self.oscillating_dirs[name] = -1
                    elif angle <= 0:
                        angle = 0
                        self.oscillating_dirs[name] = 1
                else:
                    direction = d.get("direction", "right")
                    if direction == "left":
                        angle -= speed
                    else:
                        angle += speed
                    angle %= 360

                self.rotation_angles[name] = angle

                # PNG draaien
                orig_img, _, glow_marker = self.glow_images[name]
                rotated_img = orig_img.rotate(angle, expand=True)
                tk_img = ImageTk.PhotoImage(rotated_img)
                glow_marker.set_icon(tk_img)
                self.glow_images[name] = (orig_img, tk_img, glow_marker)

            self.root.after(0, lambda: None)  # force UI refresh

    # --- Periodieke status update ---
    def status_updater(self):
        while True:
            time.sleep(15)
            self.update_ui()
            self.log_statuses()

    # --- Apparatenbeheer ---
    def add_device_window(self):
        self._device_window("Toevoegen")

    def edit_device(self):
        selected = self.tree.focus() if self.tree else ""
        if selected == "":
            messagebox.showinfo("Selectie vereist", "Selecteer eerst een apparaat in de lijst.")
            return
        device = self.filtered_devices[int(selected)]
        self._device_window("Aanpassen", device)

    def delete_device(self):
        selected = self.tree.focus() if self.tree else ""
        if selected == "":
            messagebox.showinfo("Selectie vereist", "Selecteer eerst een apparaat in de lijst.")
            return
        device = self.filtered_devices[int(selected)]
        if messagebox.askyesno("Bevestigen", f"Weet je zeker dat je '{device.get('name', '')}' wilt verwijderen?"):
            sirenes.remove(device)
            self.save_devices()
            self.update_ui()

    def play_test_signal(self):
        selected = self.tree.focus() if self.tree else ""
        if selected == "":
            messagebox.showinfo("Selectie vereist", "Selecteer eerst een apparaat in de lijst.")
            return
        device = self.filtered_devices[int(selected)]
        path = device.get("testsound")
        if not path:
            messagebox.showwarning("Geen bestand", "Er is geen testgeluid opgegeven voor dit apparaat.")
            return
        threading.Thread(target=play_sound, args=(path,), daemon=True).start()

    # --- Aparaat venster ---
    def _device_window(self, titel, device=None):
        win = Toplevel(self.root)
        win.title(titel)

        fields = {
            "Naam": tk.StringVar(value=device.get("name") if device else ""),
            "Type": tk.StringVar(value=device.get("type") if device else ""),
            "IP": tk.StringVar(value=device.get("ip") if device else ""),
            "Latitude": tk.StringVar(value=device.get("lat") if device else ""),
            "Longitude": tk.StringVar(value=device.get("lon") if device else ""),
            "Straal (m)": tk.StringVar(value=device.get("radius") if device else ""),
            "Testsound": tk.StringVar(value=device.get("testsound") if device else ""),
            "Mode": tk.StringVar(value=device.get("mode") if device else ""),
            "Rotatie snelheid": tk.StringVar(value=device.get("rotation_speed") if device else "1"),
            "Richting": tk.StringVar(value=device.get("direction") if device else "right"),
        }

        entries = {}
        for i, (label, var) in enumerate(fields.items()):
            ttk.Label(win, text=label).grid(row=i, column=0, sticky="w", padx=5, pady=3)
            if label == "Testsound":
                entry = ttk.Entry(win, textvariable=var, width=30)
                entry.grid(row=i, column=1, sticky="ew", padx=5, pady=3)
                def browse_file(v=var):
                    file = filedialog.askopenfilename(filetypes=[("Audio bestanden", "*.wav;*.mp3")])
                    if file:
                        v.set(file)
                ttk.Button(win, text="Bladeren", command=browse_file).grid(row=i, column=2, padx=5)
            else:
                entry = ttk.Entry(win, textvariable=var)
                entry.grid(row=i, column=1, sticky="ew", padx=5, pady=3)
            entries[label] = entry

        def save_and_close():
            data = {
                "name": fields["Naam"].get(),
                "type": fields["Type"].get(),
                "ip": fields["IP"].get(),
                "lat": fields["Latitude"].get(),
                "lon": fields["Longitude"].get(),
                "radius": fields["Straal (m)"].get(),
                "testsound": fields["Testsound"].get(),
                "mode": fields["Mode"].get(),
                "rotation_speed": fields["Rotatie snelheid"].get(),
                "direction": fields["Richting"].get(),
            }
            if device:
                device.update(data)
            else:
                sirenes.append(data)
            self.save_devices()
            self.update_ui()
            win.destroy()

        ttk.Button(win, text="Opslaan", command=save_and_close).grid(row=len(fields), column=0, columnspan=3, pady=10)

    # --- Opslaan ---
    def save_devices(self):
        try:
            with open(DATA_FILE, "w") as f:
                json.dump(sirenes, f, indent=4)
        except Exception as e:
            messagebox.showerror("Fout bij opslaan", str(e))

    # --- Treeview venster ---
    def open_treeview_window(self):
        win = Toplevel(self.root)
        win.title("Sirene Lijst")
        win.geometry("600x400")
        tree = ttk.Treeview(win, columns=self.columns, show="headings", selectmode="browse")
        for col in self.columns:
            tree.heading(col, text=col)
            tree.column(col, width=80 if col != "Naam" else 150)
        tree.pack(fill="both", expand=True)
        self.tree = tree
        self.update_ui_tree()

    def log_statuses(self):
        try:
            with open("status_log.txt", "a") as f:
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for d in self.filtered_devices:
                    status = "Online" if ping(d.get('ip', '')) else "Offline"
                    f.write(f"{now} | {d.get('name', '-')}: {status}\n")
        except Exception as e:
            print("Log fout:", e)


if __name__ == "__main__":
    root = tk.Tk()
    app = SireneMonitorApp(root)
    root.mainloop()
