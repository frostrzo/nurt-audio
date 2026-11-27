"""Windows audio capture (WASAPI via `soundcard`).

Two sources:
  * "cable"    – the VB-CABLE virtual device. Windows apps play into "CABLE Input"
                 (renamed to e.g. "HomePod"), we record from "CABLE Output".
  * "loopback" – whatever the current default output device is playing (no driver needed,
                 but the sound also comes out of that device).
"""
from __future__ import annotations

import logging
import sys
import threading
import time

from .engine import CHANNELS, RATE, PcmBuffer

log = logging.getLogger("nurt_audio.capture")

CABLE_TAGS = ("vb-audio", "cable input", "cable output")
BLOCK = 441  # 10 ms


_import_lock = threading.Lock()


def _sc():
    """Import `soundcard` safely.

    On import, soundcard calls CoInitializeEx itself and treats S_FALSE ("COM already
    initialised on this thread") as a fatal error. So the first import must happen on a
    thread where COM is NOT initialised yet; only afterwards do we init COM in other threads.
    """
    mod = sys.modules.get("soundcard")
    if mod is None:
        with _import_lock:
            mod = sys.modules.get("soundcard")
            if mod is None:
                try:
                    import soundcard as mod
                except RuntimeError as e:
                    if "0x100000001" not in str(e) or sys.platform != "win32":
                        raise
                    # this thread already had COM initialised: undo it once and retry
                    import ctypes

                    ctypes.windll.ole32.CoUninitialize()
                    import soundcard as mod
    _com_init()
    return mod


def _is_cable(name: str) -> bool:
    n = (name or "").lower()
    return any(t in n for t in CABLE_TAGS)


def cable_installed() -> bool:
    try:
        return any(_is_cable(s.name) for s in _sc().all_speakers())
    except Exception:  # noqa: BLE001
        log.exception("all_speakers")
        return False


def cable_speaker_name() -> str | None:
    try:
        for s in _sc().all_speakers():
            if _is_cable(s.name):
                return s.name
    except Exception:  # noqa: BLE001
        pass
    return None


def default_output_name() -> str:
    try:
        return _sc().default_speaker().name
    except Exception:  # noqa: BLE001
        return ""


def default_is_cable() -> bool:
    return _is_cable(default_output_name())


def _com_init() -> None:
    if sys.platform == "win32":
        import ctypes

        try:
            ctypes.windll.ole32.CoInitializeEx(None, 0)  # COINIT_MULTITHREADED
        except Exception:  # noqa: BLE001
            pass


class Capture(threading.Thread):
    """Continuously records the chosen source into the PcmBuffer."""

    def __init__(self, buffer: PcmBuffer, get_mode):
        super().__init__(daemon=True, name="capture")
        self.buffer = buffer
        self.get_mode = get_mode     # callable → "cable" | "loopback"
        self.running = True
        self.source_name = ""
        self.error = ""

    def _open_source(self, mode: str):
        sc = _sc()
        if mode == "cable":
            mics = sc.all_microphones(include_loopback=False)
            for m in mics:
                if _is_cable(m.name):
                    return m
            # Recording side missing/disabled/renamed: tap the cable's playback side instead
            speakers = sc.all_speakers()
            for spk in speakers:
                if _is_cable(spk.name):
                    log.info("No 'CABLE Output' – recording via loopback from: %s", spk.name)
                    return sc.get_microphone(id=str(spk.id), include_loopback=True)
            raise RuntimeError("VB-CABLE not found. Outputs: %s | Inputs: %s" % (
                ", ".join(x.name for x in speakers), ", ".join(x.name for x in mics)))
        spk = sc.default_speaker()
        if _is_cable(spk.name):
            # loopback of the cable itself is the same thing as recording its output
            return self._open_source("cable")
        return sc.get_microphone(id=str(spk.id), include_loopback=True)

    def run(self) -> None:
        import numpy as np

        last_err = ""
        while self.running:
            mode = self.get_mode()
            default_name = default_output_name()
            try:
                src = self._open_source(mode)
                self.source_name, self.error = src.name, ""
                log.info("Capturing: %s (%s)", src.name, mode)
                with src.recorder(samplerate=RATE, channels=CHANNELS, blocksize=BLOCK) as rec:
                    checked = time.monotonic()
                    while self.running:
                        data = rec.record(numframes=BLOCK)
                        if data.size:
                            if data.ndim == 1:
                                data = np.repeat(data[:, None], CHANNELS, axis=1)
                            peak = float(np.abs(data).max())
                            # AirPlay wants big-endian 16-bit samples (pyatv byte-swaps its own file sources too)
                            pcm = (np.clip(data, -1.0, 1.0) * 32767.0).astype(">i2").tobytes()
                            self.buffer.push(pcm, peak)
                        else:
                            time.sleep(0.005)
                        # re-open when the mode or (for loopback) the default device changes
                        if time.monotonic() - checked > 1.0:
                            checked = time.monotonic()
                            if self.get_mode() != mode:
                                break
                            if mode == "loopback" and default_output_name() != default_name:
                                break
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                if self.error != last_err:      # don't flood the log with the same error
                    log.warning("Capture: %s", e, exc_info=True)
                    last_err = self.error
                time.sleep(2)

    def stop(self) -> None:
        self.running = False
