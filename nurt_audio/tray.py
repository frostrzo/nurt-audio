"""System-tray UI (pystray) for Nurt Audio."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from PIL import Image, ImageDraw

from . import __version__
from .controller import DATA, Controller
from .i18n import LANGS, lang, set_lang, t
from .paths import APP_DIR, FROZEN

log = logging.getLogger("nurt_audio.tray")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "NurtAudio"
GUIDES = {"en": Path(__file__).parent / "guide_en.html", "pl": Path(__file__).parent / "guide_pl.html"}


# ------------------------------------------------------------------ icon
def make_icon(state: str) -> Image.Image:
    S = 64
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if state == "streaming":
        top, bot = (95, 242, 214), (75, 123, 255)
        grad = Image.new("RGBA", (S, S))
        gd = ImageDraw.Draw(grad)
        for y in range(S):
            t = y / (S - 1)
            gd.line([(0, y), (S, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).rounded_rectangle([2, 2, S - 3, S - 3], radius=16, fill=255)
        img.paste(grad, (0, 0), mask)
        fg = (4, 18, 26, 255)
    else:
        bg = {"error": (120, 40, 52, 255), "waiting": (24, 48, 61, 255)}.get(state, (40, 52, 60, 255))
        d.rounded_rectangle([2, 2, S - 3, S - 3], radius=16, fill=bg)
        fg = (230, 241, 245, 255) if state != "off" else (130, 150, 160, 255)
    # HomePod-ish body: a rounded pill with a glowing top
    d.rounded_rectangle([20, 14, 44, 50], radius=11, outline=fg, width=4)
    d.ellipse([27, 18, 37, 24], fill=fg)
    if state == "waiting":
        d.ellipse([46, 44, 58, 56], fill=(95, 242, 214, 255))
    if state == "error":
        d.ellipse([46, 44, 58, 56], fill=(255, 107, 125, 255))
    return img


# ------------------------------------------------------------------ autostart
def autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool) -> None:
    if sys.platform != "win32":
        return
    import winreg

    if FROZEN:
        cmd = f'"{sys.executable}"'
    else:
        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe") if exe.name.lower() == "python.exe" else exe
        cmd = f'"{pyw}" "{APP_DIR / "NurtAudio.pyw"}"'
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except OSError:
                pass


def open_sound_settings() -> None:
    if sys.platform == "win32":
        os.startfile("ms-settings:sound")  # type: ignore[attr-defined]


def open_classic_sound() -> None:
    if sys.platform == "win32":
        subprocess.Popen(["control", "mmsys.cpl,,0"])


# ------------------------------------------------------------------ tray
class Tray:
    def __init__(self):
        import pystray

        self.pystray = pystray
        self.icon = pystray.Icon(APP_NAME, make_icon("off"), "Nurt Audio", menu=pystray.Menu(self._items))
        self.ctl = Controller(notify=self._notify)
        self.ctl.on_change = self.refresh
        self._icon_state = ""

    def _notify(self, title: str, msg: str) -> None:
        try:
            self.icon.notify(msg, title)
        except Exception:  # noqa: BLE001
            pass

    def _state(self) -> str:
        c = self.ctl
        if not c.cfg["enabled"]:
            return "off"
        if c.sender.state == "streaming":
            return "streaming"
        if c.sender.state == "error":
            return "error"
        return "waiting" if c.routed else "off"

    def refresh(self) -> None:
        st = self._state()
        if st != self._icon_state:
            self._icon_state = st
            self.icon.icon = make_icon(st)
        self.icon.title = ("Nurt Audio – " + self.ctl.status_text())[:120]
        try:
            self.icon.update_menu()
        except Exception:  # noqa: BLE001
            pass

    # menu ---------------------------------------------------------------
    def _items(self):
        I, M = self.pystray.MenuItem, self.pystray.Menu
        c = self.ctl
        cfg = c.cfg
        items = [I(c.status_text(), None, enabled=False), M.SEPARATOR]

        speakers = sorted(c.sender.speakers.values(), key=lambda s: s.name.lower())
        sp_items = [I(f"{s.name}   ({s.model})", self._pick_speaker(s.id), checked=self._is_speaker(s.id), radio=True)
                    for s in speakers]
        if not sp_items:
            sp_items = [I(t("m_searching"), None, enabled=False)]
        sp_items += [M.SEPARATOR, I(t("m_rescan"), lambda: c.call(c.rescan))]
        items.append(I(t("m_speaker", name=cfg["speaker_name"] or "—"), M(*sp_items)))

        vols = [I(f"{p}%", self._pick_volume(p), checked=self._is_volume(p), radio=True) for p in range(10, 101, 10)]
        vols += [M.SEPARATOR,
                 I(t("m_sync_volume"), lambda: c.call(c.set_sync_volume, not c.cfg["sync_volume"]),
                   checked=lambda _: c.cfg["sync_volume"])]
        items.append(I(t("m_volume", pct=round(cfg["volume"] * 100)), M(*vols)))

        items.append(I(t("m_mode"), M(
            I(t("m_mode_auto"), lambda: c.call(c.set_mode, "auto"),
              checked=lambda _: c.cfg["mode"] == "auto", radio=True),
            I(t("m_mode_loop"), lambda: c.call(c.set_mode, "loopback"),
              checked=lambda _: c.cfg["mode"] == "loopback", radio=True),
        )))
        items.append(I(t("m_latency"), M(
            I(t("m_lat_normal"), lambda: c.call(c.set_latency, "normal"),
              checked=lambda _: c.cfg["latency"] == "normal", radio=True),
            I(t("m_lat_low"), lambda: c.call(c.set_latency, "low"),
              checked=lambda _: c.cfg["latency"] == "low", radio=True),
            I(t("m_lat_min"), lambda: c.call(c.set_latency, "minimal"),
              checked=lambda _: c.cfg["latency"] == "minimal", radio=True),
        )))
        items.append(I(t("m_enabled"), lambda: c.call(c.set_enabled, not c.cfg["enabled"]),
                       checked=lambda _: c.cfg["enabled"], default=True))
        if c.sender.state in ("error",) or c.hold or c.sleeping:
            items.append(I(t("m_reconnect"), lambda: c.call(c.reconnect)))
        items.append(M.SEPARATOR)
        if cfg["mode"] == "auto" and not c.cable_present:
            items.append(I(t("m_install_cable"), self._install_cable))
        items.append(I(t("m_guide"), self._open_guide))
        items.append(I(t("m_sound_settings"), lambda: open_sound_settings()))
        if sys.platform == "win32":
            items.append(I(t("m_autostart"), self._toggle_autostart, checked=lambda _: autostart_enabled()))
        items.append(I(t("m_language"), M(*[
            I(name, self._pick_lang(code), checked=self._is_lang(code), radio=True) for code, name in LANGS.items()
        ])))
        items.append(I(t("m_log"), lambda: os.startfile(str(DATA)) if sys.platform == "win32" else None))
        items.append(M.SEPARATOR)
        items.append(I(t("m_quit", ver=__version__), self._quit))
        return items

    def _pick_lang(self, code):
        def go():
            self.ctl.cfg.set(language=code)
            set_lang(code)
            self.refresh()
        return go

    def _is_lang(self, code):
        return lambda _: lang() == code

    def _pick_speaker(self, sid):
        return lambda: self.ctl.call(self.ctl.select_speaker, sid)

    def _is_speaker(self, sid):
        return lambda _: self.ctl.cfg["speaker"] == sid

    def _pick_volume(self, p):
        return lambda: self.ctl.call(self.ctl.set_volume, p / 100)

    def _is_volume(self, p):
        return lambda _: abs(self.ctl.cfg["volume"] * 100 - p) < 5

    def _toggle_autostart(self):
        set_autostart(not autostart_enabled())
        self.refresh()

    def _install_cable(self):
        webbrowser.open("https://vb-audio.com/Cable/")
        self._open_guide()

    def _open_guide(self):
        webbrowser.open(GUIDES.get(lang(), GUIDES["en"]).as_uri())

    def _quit(self):
        fut = self.ctl.call(self.ctl.shutdown)
        try:
            fut.result(timeout=5)
        except Exception:  # noqa: BLE001
            pass
        self.icon.stop()

    # run ----------------------------------------------------------------
    def run(self) -> None:
        def setup(icon):
            icon.visible = True
            self.ctl.start()
            if self.ctl.cfg["first_run"]:
                self.ctl.cfg.set(first_run=False)
                if sys.platform == "win32" and not autostart_enabled():
                    set_autostart(True)
                self._open_guide()
                self._notify(t("n_running_title"), t("n_running"))
            self.refresh()

        self.icon.run(setup=setup)
