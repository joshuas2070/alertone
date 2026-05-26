from PIL import Image, ImageTk

# Glow toevoegen
glow_image = Image.open("glow.png")
glow_photo = ImageTk.PhotoImage(glow_image)
marker_glow = self.map_widget.set_marker(lat, lon, image=glow_photo)
marker_glow.glow_photo = glow_photo  # referentie behouden
