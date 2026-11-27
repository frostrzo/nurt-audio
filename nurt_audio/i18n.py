"""Tiny translation table. English is the default; Polish is the other option."""
from __future__ import annotations

LANGS = {"en": "English", "pl": "Polski"}
_lang = "en"

STRINGS: dict[str, dict[str, str]] = {
    # --- status line (top of the menu, tooltip)
    "st_pick_speaker": {"en": "Pick a speaker in the “Speaker” menu", "pl": "Wybierz głośnik w menu „Głośnik”"},
    "st_searching": {"en": "Looking for AirPlay speakers on the network…", "pl": "Szukam głośników AirPlay w sieci…"},
    "st_off": {"en": "Turned off", "pl": "Wyłączone"},
    "st_no_cable": {"en": "No virtual output – install VB-CABLE", "pl": "Brak wirtualnego wyjścia – zainstaluj VB-CABLE"},
    "st_waiting": {"en": "Waiting – choose “{label}” as your sound output",
                   "pl": "Czeka – wybierz „{label}” jako wyjście dźwięku"},
    "st_playing": {"en": "▶ Playing on: {name}", "pl": "▶ Gra na: {name}"},
    "st_connecting": {"en": "Connecting to {name}…", "pl": "Łączę z {name}…"},
    "st_hold": {"en": "{name} is busy with another device – will resume on new sound",
                "pl": "{name} zajęty przez inne urządzenie – wznowię przy nowym dźwięku"},
    "st_sleeping": {"en": "Sleeping (silence) – resumes automatically", "pl": "Uśpione (cisza) – wznowi się samo"},
    "st_error": {"en": "Error: {msg}", "pl": "Błąd: {msg}"},
    "st_preparing": {"en": "Preparing {name}…", "pl": "Przygotowuję {name}…"},
    "speaker_generic": {"en": "speaker", "pl": "głośnik"},
    # --- engine messages
    "e_not_found": {"en": "Can't see the selected speaker on the network", "pl": "Nie widzę wybranego głośnika w sieci"},
    "e_connect_failed": {"en": "Can't connect to {name}: {err}", "pl": "Nie można połączyć z {name}: {err}"},
    "e_ended_remote": {"en": "{name} stopped playback (e.g. another device took over the speaker)",
                       "pl": "{name} przerwał odtwarzanie (np. inne urządzenie przejęło głośnik)"},
    "e_dropped": {"en": "Connection to {name} lost: {err}", "pl": "Połączenie z {name} zerwane: {err}"},
    "e_format": {"en": "Speaker wants {rate} Hz/{ch} ch/{bits} bit – not supported",
                 "pl": "Głośnik chce formatu {rate} Hz/{ch} kan./{bits} bit – nieobsługiwane"},
    "meta_title": {"en": "Computer", "pl": "Komputer"},
    # --- notifications
    "n_problem": {"en": "Nurt Audio – problem", "pl": "Nurt Audio – problem"},
    "n_resume_hint": {"en": "I'll resume when something new starts playing on the computer.",
                      "pl": "Wznowię, gdy na komputerze zacznie grać coś nowego."},
    "n_running_title": {"en": "Nurt Audio is running", "pl": "Nurt Audio działa"},
    "n_running": {"en": "The icon is in the system tray next to the clock (sometimes under the ^ arrow).",
                  "pl": "Ikona jest w zasobniku obok zegara (czasem pod strzałką ^)."},
    "already_running": {"en": "Nurt Audio is already running – the icon is in the system tray next to the clock.",
                        "pl": "Nurt Audio już działa – ikona jest w zasobniku obok zegara."},
    # --- tray menu
    "m_speaker": {"en": "Speaker: {name}", "pl": "Głośnik: {name}"},
    "m_searching": {"en": "Searching the network…", "pl": "Szukam w sieci…"},
    "m_rescan": {"en": "Search again", "pl": "Szukaj ponownie"},
    "m_volume": {"en": "Speaker volume: {pct}%", "pl": "Głośność głośnika: {pct}%"},
    "m_sync_volume": {"en": "Control volume from Windows (slider, keys)",
                      "pl": "Steruj głośnością z Windows (suwak, klawisze)"},
    "m_mode": {"en": "Mode", "pl": "Tryb"},
    "m_mode_auto": {"en": "When you pick the “HomePod” output in Windows (recommended)",
                    "pl": "Gdy w Windows wybierzesz wyjście „HomePod” (zalecane)"},
    "m_mode_loop": {"en": "Always send all computer audio (no driver)",
                    "pl": "Zawsze cały dźwięk komputera (bez sterownika)"},
    "m_latency": {"en": "Latency", "pl": "Opóźnienie"},
    "m_lat_normal": {"en": "Standard (~1.5 s, most stable)", "pl": "Standardowe (~1,5 s, najstabilniejsze)"},
    "m_lat_low": {"en": "Low (~0.5 s, better for video)", "pl": "Niskie (~0,5 s, lepsze do filmów)"},
    "m_lat_min": {"en": "Minimal (~0.3 s, needs good Wi‑Fi)", "pl": "Minimalne (~0,3 s, wymaga dobrego Wi‑Fi)"},
    "m_enabled": {"en": "Enabled", "pl": "Włączone"},
    "m_reconnect": {"en": "Connect now", "pl": "Połącz teraz"},
    "m_install_cable": {"en": "Install the virtual output (VB-CABLE)…",
                        "pl": "Zainstaluj wirtualne wyjście (VB-CABLE)…"},
    "m_guide": {"en": "How to set it up…", "pl": "Jak to skonfigurować…"},
    "m_sound_settings": {"en": "Windows sound settings…", "pl": "Ustawienia dźwięku Windows…"},
    "m_autostart": {"en": "Start with Windows", "pl": "Uruchamiaj razem z Windows"},
    "m_log": {"en": "Open log folder", "pl": "Otwórz folder z logiem"},
    "m_language": {"en": "Language / Język", "pl": "Język / Language"},
    "m_quit": {"en": "Quit (Nurt Audio {ver})", "pl": "Zakończ (Nurt Audio {ver})"},
}


def set_lang(lang: str | None) -> None:
    global _lang
    _lang = lang if lang in LANGS else "en"


def lang() -> str:
    return _lang


def t(key: str, **kw) -> str:
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(_lang) or entry["en"]
    return text.format(**kw) if kw else text


def ask_language() -> str:
    """First-run picker. English is the default (also if the window is just closed)."""
    choice = {"v": "en"}
    try:
        import tkinter as tk

        bg, fg, accent = "#0d1b24", "#e4f1f5", "#5ff2d6"
        root = tk.Tk()
        root.title("Nurt Audio")
        root.configure(bg=bg)
        root.resizable(False, False)
        root.attributes("-topmost", True)
        tk.Label(root, text="Nurt Audio", bg=bg, fg=fg, font=("Segoe UI", 15, "bold")).pack(padx=40, pady=(22, 2))
        tk.Label(root, text="Choose your language  ·  Wybierz język", bg=bg, fg="#89a3ad",
                 font=("Segoe UI", 10)).pack(padx=40, pady=(0, 16))
        row = tk.Frame(root, bg=bg)
        row.pack(padx=24, pady=(0, 24))

        def pick(code):
            choice["v"] = code
            root.destroy()

        en = tk.Button(row, text="English", width=12, command=lambda: pick("en"), bg=accent, fg="#04121a",
                       activebackground=accent, relief="flat", font=("Segoe UI", 11, "bold"), cursor="hand2")
        pl = tk.Button(row, text="Polski", width=12, command=lambda: pick("pl"), bg="#18303d", fg=fg,
                       activebackground="#22404f", activeforeground=fg, relief="flat", font=("Segoe UI", 11),
                       cursor="hand2")
        en.pack(side="left", padx=6)
        pl.pack(side="left", padx=6)
        root.bind("<Return>", lambda _e: pick("en"))
        root.update_idletasks()
        w, h = root.winfo_width(), root.winfo_height()
        root.geometry(f"+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 3}")
        en.focus_set()
        root.mainloop()
    except Exception:  # noqa: BLE001 – no Tk available: stay with English
        pass
    return choice["v"]
