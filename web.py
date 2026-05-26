import streamlit as st
import os
import time
import requests
import pygame
from datetime import datetime

# ========== INIT pygame ==========

if "pygame_init" not in st.session_state:
    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
    pygame.mixer.set_num_channels(32)
    st.session_state.pygame_init = True

# ========== Simulatie Data ==========

geluidsgroepen = [
    "Westminster Chimes", "Test (voice)", "bliksem (voice)", "Warning NL",
    "Technisch testalarm NL", "Steady", "Wail", "fast-wail", "Whoop",
    "Yelp", "Yeow", "Alt-stdy", "Alt-wail", "pls-stdy", "pls-wail",
    "3X-HILO-STDY", "Air-Horn", "Gradual Horn", "Bell", "Wilhelmus", "Happy B-Day",
]

sirenes = {
    "S001": "S001 SiraMod™ 9008-02",
    "S002": "S002 Howlium™ 0809-04d",
    "S003": "S003 Thundashit 2078-T",
    "S004": "S004 Thundashit 2078-B",
}

groepen = {
    "Alle sirenes": ["S001", "S002", "S003", "S004"],
    "Alle electronische": ["S001", "S002", "S005"],
    "Alle mechanische": ["S003", "S004"],
    "Electronisch A": ["S002"],
    "Electronisch D": ["S001", "S005"],
}

# ========== Functie om signal links te laden ==========

def laad_signal_links(code, toon):
    base_path = os.path.abspath("sound")
    toon_folder = toon.replace(":", "_").replace(" ", "-")
    dir_path = os.path.join(base_path, code, toon_folder)
    signal_file = os.path.join(dir_path, f"{code}.signal")

    links = {}
    if os.path.isfile(signal_file):
        with open(signal_file, "r", encoding="utf-8") as f:
            for line in f:
                if '=' in line:
                    k, v = line.strip().split("=", 1)
                    links[k.upper()] = v.strip()
    return links

def speel_geluid_locatie(code, toon, duurkeuze):
    base_path = os.path.abspath("sound")
    toon_folder = toon.replace(":", "_").replace(" ", "-")
    bestand = os.path.join(base_path, code, toon_folder, f"{duurkeuze}.wav")
    if os.path.isfile(bestand):
        try:
            pygame.mixer.Sound(bestand).play()
        except Exception as e:
            st.error(f"Fout bij afspelen {bestand}: {e}")

# ========== Streamlit App ==========

st.set_page_config(page_title="Waarschuwingsstelsel Bedienpost 7.83", layout="centered")

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

# ========== Inloggen ==========

if not st.session_state.logged_in:
    st.title("Inloggen Bedienpost 7.83")

    user = st.text_input("Gebruikersnaam")
    pwd = st.text_input("Wachtwoord", type="password")
    oefen = st.checkbox("Activeer oefentoestel")

    if st.button("Inloggen"):
        if user and pwd:
            st.session_state.logged_in = True
            st.session_state.username = user
            st.success(f"Ingelogd als {user}")
            st.rerun()
        else:
            st.error("Voer gebruikersnaam en wachtwoord in.")

# ========== Hoofdscherm ==========

else:
    st.title("Sirene Activatiepaneel")

    st.subheader("Geluidsgroep")
    geselecteerde_groep = st.selectbox("Kies een geluidsgroep", geluidsgroepen)

    duurkeuze = st.radio("Kies duur", ["1min", "3min"], horizontal=True)

    st.subheader("Selecteer sirenes of groepen")

    col1, col2 = st.columns(2)

    with col1:
        geselecteerde_codes = st.multiselect("Individuele sirenes", list(sirenes.keys()))
    with col2:
        geselecteerde_groepen = st.multiselect("Groepen", list(groepen.keys()))

    for g in geselecteerde_groepen:
        geselecteerde_codes.extend(groepen[g])
    geselecteerde_codes = list(set(geselecteerde_codes))

    geselecteerde_namen = [sirenes[c] for c in geselecteerde_codes if c in sirenes]

    st.markdown("### Geselecteerde sirenes")
    for naam in geselecteerde_namen:
        st.write("•", naam)

    # ========== Start ==========

    def start_sirene_http(code, toon, duur="3min.wav"):
        try:
            r = requests.post("http://192.168.0.80:5005/start", json={
                "code": code,
                "toon": toon,
                "duur": duur
            }, timeout=2)
            return r.status_code == 200
        except Exception as e:
            st.error(f"Kan sirene {code} niet starten: {e}")
            return False


    if st.button("Start"):
        if not geselecteerde_namen:
            st.warning("Geen sirenes geselecteerd.")
        else:
            log_regels = [f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Geluidsgroep: {geselecteerde_groep} ({duurkeuze})"]
            fouten = []

            for code in geselecteerde_codes:
                naam = sirenes.get(code, code)
                links = laad_signal_links(code, geselecteerde_groep)
                start_url = links.get("START")
                if start_url:
                    try:
                        requests.get(start_url, timeout=2)
                        log_regels.append(f" - {naam}: START verzonden")
                    except Exception as e:
                        fouten.append(f" - {naam}: START mislukt → {e}")
                else:
                    fouten.append(f" - {naam}: Geen START-link gevonden")

                # 🎵 Geluid afspelen via pygame
                speel_geluid_locatie(code, geselecteerde_groep, f"{duurkeuze}.wav")

            st.success("Activatie gestart!")
            st.write("**Log:**")
            st.code("\n".join(log_regels + fouten))
            time.sleep(1)
            st.toast("Sirene activatie gestart", icon="🚨")

    # ========== Stop ==========

    if st.button("Stop"):
        log_regels = [f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] STOP-verzoek"]
        fouten = []

        for code in geselecteerde_codes:
            naam = sirenes.get(code, code)
            links = laad_signal_links(code, geselecteerde_groep)
            stop_url = links.get("STOP")
            if stop_url:
                try:
                    requests.get(stop_url, timeout=2)
                    log_regels.append(f" - {naam}: STOP verzonden")
                except Exception as e:
                    fouten.append(f" - {naam}: STOP mislukt → {e}")
            else:
                fouten.append(f" - {naam}: Geen STOP-link gevonden")

        st.warning("STOP-verzoeken verzonden")
        st.write("**Log:**")
        st.code("\n".join(log_regels + fouten))

    st.markdown("---")
    if st.button("Uitloggen"):
        st.session_state.logged_in = False
        st.rerun()
