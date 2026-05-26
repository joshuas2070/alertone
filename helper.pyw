import tkinter as tk
from PIL import Image, ImageTk

# === Instellingen ===
splash_afbeelding = "img/splash/splash.png"
breedte, hoogte = 400, 300
splash_duur = 3000  # Totaal in ms

# === Hoofdvenster ===
root = tk.Tk()
root.overrideredirect(True)
root.wm_attributes("-topmost", True)
root.wm_attributes("-alpha", 0.0)  # Begin volledig transparant

# === Laad en schaal afbeelding ===
img = Image.open(splash_afbeelding)
img = img.resize((breedte, hoogte))
photo = ImageTk.PhotoImage(img)

label = tk.Label(root, image=photo)
label.pack()

# === Plaats in het midden van het scherm ===
root.update_idletasks()
x = (root.winfo_screenwidth() - breedte) // 2
y = (root.winfo_screenheight() - hoogte) // 2
root.geometry(f"{breedte}x{hoogte}+{x}+{y}")

# === Fade-in functie ===
def fade_in(opacity=0.0):
    if opacity < 1.0:
        root.wm_attributes("-alpha", opacity)
        root.after(30, fade_in, opacity + 0.05)
    else:
        root.wm_attributes("-alpha", 1.0)
        root.after(splash_duur, fade_out)

# === Fade-out functie ===
def fade_out(opacity=1.0):
    if opacity > 0.0:
        root.wm_attributes("-alpha", opacity)
        root.after(30, fade_out, opacity - 0.05)
    else:
        root.destroy()

# === Start splash ===
fade_in()
root.mainloop()
