import tkinter as tk
from PIL import Image, ImageTk
import os

class KVMClient(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("KVM Client - Windows 7")
        self.geometry("1280x800")
        self.minsize(800, 600)
        self.configure(bg="black")
        self.resizable(True, True)

        self.resources_path = "resources"
        self.bind("<Configure>", self.on_resize)

        # Canvas maken
        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Afbeeldingen laden
        self.load_images()

        # Elementen tekenen, cursors met tag 'cursor'
        self.real_cursor = self.canvas.create_image(0, 0, anchor="nw", image=self.cursor_img, tags="cursor")
        self.ghost_cursor = self.canvas.create_image(0, 0, anchor="nw", image=self.cursor_img, tags="cursor")

        self.last_mouse_pos = (0, 0)
        self.canvas.bind("<Motion>", self.move_real_cursor)
        self.after(300, self.move_ghost_cursor)

        # Forceren eerste resize zodat images correct geladen worden
        self.after(100, lambda: self.on_resize(tk.Event(width=self.winfo_width(), height=self.winfo_height())))

    def load_images(self):
        def load_img(filename, default_size):
            path = os.path.join(self.resources_path, filename)
            if os.path.exists(path):
                return Image.open(path).convert("RGBA")
            return Image.new("RGBA", default_size, (0, 0, 0, 255))

        self.desktop_img_orig = load_img("win7_desktop.png", (1280, 720))
        self.taskbar_img_orig = load_img("aero_taskbar.png", (1280, 40))
        self.titlebar_img_orig = load_img("aero_titlebar.png", (1280, 40))
        self.cursor_img_orig = load_img("cursor.png", (32, 32))

        # Init met dummy images, worden direct overschreven bij resize
        self.desktop_img = None
        self.taskbar_img = None
        self.titlebar_img = None
        self.cursor_img = None

    def update_scaled_images(self, w, h):
        titlebar_height = 40
        taskbar_height = 40
        content_height = h - titlebar_height - taskbar_height

        # Bescherming tegen nul of negatieve afmetingen
        if w <= 0:
            w = 1
        if content_height <= 0:
            content_height = 1

        self.desktop_img = ImageTk.PhotoImage(self.desktop_img_orig.resize((w, content_height)))
        self.taskbar_img = ImageTk.PhotoImage(self.taskbar_img_orig.resize((w, taskbar_height)))
        self.titlebar_img = ImageTk.PhotoImage(self.titlebar_img_orig.resize((w, titlebar_height)))
        self.cursor_img = ImageTk.PhotoImage(self.cursor_img_orig.resize((24, 24)))

        # Cursor images opnieuw toewijzen aan canvas items als ze al bestaan
        if hasattr(self, 'real_cursor'):
            self.canvas.itemconfig(self.real_cursor, image=self.cursor_img)
        if hasattr(self, 'ghost_cursor'):
            self.canvas.itemconfig(self.ghost_cursor, image=self.cursor_img)

    def redraw_layout(self):
        self.canvas.delete("bg")

        w = self.winfo_width()
        h = self.winfo_height()
        titlebar_h = 40
        taskbar_h = 40
        desktop_h = h - titlebar_h - taskbar_h

        # Teken volgorde: desktop, titelbalk, taakbalk
        self.canvas.create_image(0, titlebar_h, anchor="nw", image=self.desktop_img, tags="bg")
        self.canvas.create_image(0, 0, anchor="nw", image=self.titlebar_img, tags="bg")
        self.canvas.create_image(0, titlebar_h + desktop_h, anchor="nw", image=self.taskbar_img, tags="bg")

        # Cursor(s) altijd bovenaan
        self.canvas.tag_raise("cursor")

    def on_resize(self, event):
        self.update_scaled_images(event.width, event.height)
        self.redraw_layout()

    def move_real_cursor(self, event):
        self.canvas.coords(self.real_cursor, event.x, event.y)
        self.last_mouse_pos = (event.x, event.y)

    def move_ghost_cursor(self):
        lag_x = self.last_mouse_pos[0] - 15
        lag_y = self.last_mouse_pos[1] - 15
        self.canvas.coords(self.ghost_cursor, lag_x, lag_y)
        self.after(300, self.move_ghost_cursor)

if __name__ == "__main__":
    app = KVMClient()
    app.mainloop()
