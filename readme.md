### 🔊 Sound system (via `pygame`)

* Each siren has its own folder structure: `/sound/{siren}/{tone name}/`
* There are three files per signal:

* `1min.wav`
* `3min.wav`
* `activation.wav`
* Activation tones are played **one after the other** (sequentially).
* Alarm tones are played **simultaneously** after the activation tones (parallel).
* There is an option for **winddown.wav**, which plays when stopped (if configured).

### 🔧 Configuration via `.was` files

* `configuration.was` contains:

* `[SIRENS]` → siren codes and names
* `[GROUPS]` → group names with siren lists
* `tones.was` contains a list of available sound groups (such as "Wail", "Steady", etc.).

### 🧠 Selection Management

* Users can select sirens or groups via pop-up windows.
* Selected sirens are displayed in a text box.
* The "Clear" button removes the selection.

### 🔘 Controls

* **Start**: Activates selected sirens according to the selected tone.
* **Stop**:

* Stops all ongoing sounds.
* Plays optional winddown files.
* Sends HTTP `STOP` requests to paired devices. * **Cancel** closes the app.

### 🌐 HTTP Requests (.signal files)

* Each signal (show map) can contain a `.signal` file with:

* `START=...`
* `STOP=...`
* `RESET=...`
* `ROTATE_CW_90=...`, `ROTATE_CCW_180=...`, etc.
* Upon activation, the `START` link is sent (per siren).
* Upon stopping, the `STOP` link is sent.
* Additional functions (such as `RESET` or rotation) can be manually added to buttons (still optional).

### 🪄 Tags and Behavior

* Sirens or signals can end with `-nw` to disable **winddown**.
* Upon starting, an active signal is first properly stopped (including the winddown and STOP request) before the new one begins.

---

## 📁 File and Folder Structure (example)

```
/sound/ 
└── A03/ 
├── Wail/ 
│ ├── 1min.wav 
│ ├── 3min.wav 
│ ├── activation.wav 
│ └── winddown.wav (optional) 
├── Steady/ 
├── Test (voice)/ 
└── Wail.signal
```

`.signal` file for the Wail Tone:

START=http://192.168.1.10/start
STOP=http://192.168.1.10/stop
RESET=http://192.168.1.10/reset
ROTATE_CW_90=http://192.168.1.10/rotate/cw/90
ROTATE_CCW_180=http://192.168.1.10/rotate/ccw/180
```

---