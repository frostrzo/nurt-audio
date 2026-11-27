import logging
import sys
from pathlib import Path

from . import __version__
from .controller import DATA

APP_LOG = Path(__file__).resolve().parent.parent / "nurt-audio.log"


def main():
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=[logging.FileHandler(DATA / "nurt-audio.log", encoding="utf-8"),
                  logging.FileHandler(APP_LOG, encoding="utf-8")]
        + ([logging.StreamHandler()] if sys.stdout else []),
    )
    for noisy in ("pyatv", "zeroconf", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    logging.getLogger("nurt_audio").info("=== Start Nurt Audio %s ===", __version__)

    if sys.platform == "win32":  # only one copy at a time
        import ctypes

        ctypes.windll.kernel32.CreateMutexW(None, False, "NurtAudioSingleInstance")
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            from .controller import Config
            from .i18n import set_lang, t

            set_lang(Config()["language"])
            ctypes.windll.user32.MessageBoxW(None, t("already_running"), "Nurt Audio", 0x40)
            return
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass

    from .controller import Config
    from .i18n import ask_language

    cfg = Config()
    if not cfg["language"]:                      # first start: let the user pick (English by default)
        cfg.set(language=ask_language())

    from .tray import Tray

    Tray().run()


main()
