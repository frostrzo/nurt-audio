"""Entry point for `python -m nurt_audio`, NurtAudio.pyw and the packaged NurtAudio.exe.

Extra command-line options:
  --diag      sound test (opens a console window)
  --selftest  import everything the app needs and exit (used by the build pipeline)
"""
import logging
import sys
import traceback

from . import __version__
from .controller import DATA
from .paths import APP_DIR, FROZEN


def _attach_console() -> None:
    """The .exe has no console window; open one for the interactive sound test."""
    if FROZEN and sys.platform == "win32" and sys.stdout is None:
        import ctypes

        ctypes.windll.kernel32.AllocConsole()
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        sys.stdout = sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)
        sys.stdin = open("CONIN$", "r", encoding="utf-8")


def selftest() -> int:
    report = APP_DIR / "selftest.log"
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
        import pyatv  # noqa: F401
        import pystray  # noqa: F401
        import soundcard  # noqa: F401
        import srptools
        import tkinter  # noqa: F401

        from . import diag, engine, tray, volume  # noqa: F401

        assert getattr(srptools, "VERSION", (2,))[0] == 1, "wrong srptools version bundled"
        report.write_text(f"OK Nurt Audio {__version__}\n", encoding="utf-8")
        return 0
    except BaseException:  # noqa: BLE001
        report.write_text(traceback.format_exc(), encoding="utf-8")
        return 1


def _setup_logging() -> None:
    handlers: list[logging.Handler] = [logging.FileHandler(DATA / "nurt-audio.log", encoding="utf-8")]
    try:  # a second copy next to the app, if that folder is writable
        handlers.append(logging.FileHandler(APP_DIR / "nurt-audio.log", encoding="utf-8"))
    except OSError:
        pass
    if sys.stdout:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
                        handlers=handlers)
    for noisy in ("pyatv", "zeroconf", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def main() -> None:
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--diag" in sys.argv:
        _attach_console()
        from .diag import main as diag_main

        diag_main()
        if FROZEN:
            input()
        return

    _setup_logging()
    logging.getLogger("nurt_audio").info("=== Start Nurt Audio %s%s ===", __version__, " (exe)" if FROZEN else "")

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


if __name__ == "__main__":
    main()
