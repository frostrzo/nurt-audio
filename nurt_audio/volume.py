"""Mirror the Windows volume slider of the default output (the "HomePod" cable) to the speaker.

VB-CABLE ignores its own volume slider (audio passes through at full level), so we read the
endpoint volume via the Core Audio IAudioEndpointVolume COM interface and apply it on the
speaker instead. Plain ctypes, no extra dependencies. Runs in its own thread with its own COM
apartment, so it never interferes with `soundcard`.
"""
from __future__ import annotations

import ctypes
import logging
import sys
import threading
import time

log = logging.getLogger("nurt_audio.volume")

if sys.platform == "win32":
    from ctypes import HRESULT, POINTER, WINFUNCTYPE, byref, c_float, c_int, c_ulong, c_void_p
    from ctypes.wintypes import BOOL, DWORD

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort),
                    ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]

    def _guid(s: str) -> GUID:
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p("{" + s + "}"), byref(g))
        return g

    CLSID_MMDeviceEnumerator = _guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
    IID_IMMDeviceEnumerator = _guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
    IID_IAudioEndpointVolume = _guid("5CDF2C82-841E-4546-9722-0CF74078229A")
    CLSCTX_ALL = 23
    eRender, eMultimedia = 0, 1

    def _call(obj: c_void_p, index: int, restype, argtypes, *args):
        vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
        fn = WINFUNCTYPE(restype, c_void_p, *argtypes)(vtbl[index])
        return fn(obj, *args)

    def _release(obj: c_void_p) -> None:
        if obj and obj.value:
            _call(obj, 2, c_ulong, [])

    def _default_endpoint_volume() -> c_void_p:
        enum, dev, vol = c_void_p(), c_void_p(), c_void_p()
        ctypes.oledll.ole32.CoCreateInstance(byref(CLSID_MMDeviceEnumerator), None, CLSCTX_ALL,
                                             byref(IID_IMMDeviceEnumerator), byref(enum))
        try:
            # IMMDeviceEnumerator::GetDefaultAudioEndpoint
            _call(enum, 4, HRESULT, [c_int, c_int, POINTER(c_void_p)], eRender, eMultimedia, byref(dev))
            # IMMDevice::Activate(IID_IAudioEndpointVolume)
            _call(dev, 3, HRESULT, [POINTER(GUID), DWORD, c_void_p, POINTER(c_void_p)],
                  byref(IID_IAudioEndpointVolume), CLSCTX_ALL, None, byref(vol))
        finally:
            _release(dev)
            _release(enum)
        return vol

    def _get(vol: c_void_p) -> tuple[float, bool]:
        level, mute = c_float(), BOOL()
        _call(vol, 9, HRESULT, [POINTER(c_float)], byref(level))   # GetMasterVolumeLevelScalar
        _call(vol, 15, HRESULT, [POINTER(BOOL)], byref(mute))      # GetMute
        return float(level.value), bool(mute.value)

    def _set(vol: c_void_p, level: float) -> None:
        _call(vol, 7, HRESULT, [c_float, c_void_p], c_float(level), None)  # SetMasterVolumeLevelScalar
        _call(vol, 14, HRESULT, [BOOL, c_void_p], BOOL(False), None)      # SetMute(False)


class VolumeWatcher(threading.Thread):
    """Polls the default output's volume; calls on_change(level 0..1) when it changes."""

    def __init__(self, on_change, active):
        super().__init__(daemon=True, name="volume")
        self.on_change = on_change      # called from this thread
        self.active = active            # callable → bool: only watch while routed to the speaker
        self.running = True
        self._want_set: float | None = None
        self.last: float | None = None

    def request(self, level: float) -> None:
        """Move the Windows slider (e.g. from the tray menu)."""
        self._want_set = max(0.0, min(1.0, level))

    def run(self) -> None:
        if sys.platform != "win32":
            return
        ctypes.windll.ole32.CoInitializeEx(None, 0)
        vol, refreshed = None, 0.0
        while self.running:
            try:
                if not self.active():
                    self.last = None
                    time.sleep(0.4)
                    continue
                now = time.monotonic()
                if vol is None or now - refreshed > 3:      # pick up default-device changes
                    if vol is not None:
                        _release(vol)
                    vol, refreshed = _default_endpoint_volume(), now
                if self._want_set is not None:
                    level, self._want_set = self._want_set, None
                    _set(vol, level)
                level, mute = _get(vol)
                eff = 0.0 if mute else level
                if self.last is None or abs(eff - self.last) > 0.004:
                    self.last = eff
                    self.on_change(eff)
            except Exception:  # noqa: BLE001
                log.exception("Reading Windows volume")
                vol = None
                time.sleep(2)
            time.sleep(0.12)
