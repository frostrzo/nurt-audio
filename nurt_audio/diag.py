"""Diagnostics: is the noise coming from Windows capture or from the AirPlay side?

Run via "Sound test.bat". Writes diag/result.txt and diag/captured.wav next to the app.
"""
from __future__ import annotations

import asyncio
import copy
import math
import sys
import threading
import time
import wave
from pathlib import Path

import numpy as np

from . import capture
from .controller import Config, DATA
from .engine import RATE, PcmBuffer, Sender
from .i18n import lang, set_lang


def L(en: str, pl: str) -> str:
    return pl if lang() == "pl" else en

OUT = Path(__file__).resolve().parent.parent / "diag"
OUT.mkdir(exist_ok=True)
REPORT = OUT / "result.txt"
lines: list[str] = []


def say(msg: str = "") -> None:
    print(msg, flush=True)
    lines.append(msg)
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def ask(q: str) -> str:
    a = input(q + " ").strip().lower()
    lines.append(f"{q} -> {a}")
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    return a


def flatness(x: np.ndarray) -> float:
    """~0 for tonal/music, ~1 for white noise."""
    seg = x[: 1 << 15]
    if len(seg) < 4096 or np.abs(seg).max() < 1e-4:
        return float("nan")
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) + 1e-12
    return float(np.exp(np.mean(np.log(spec))) / np.mean(spec))


# ------------------------------------------------------------------ 1. capture
def test_capture(mode: str) -> None:
    say(L("=== 1. Capturing audio from Windows ===", "=== 1. Przechwytywanie dźwięku z Windows ==="))
    sc = capture._sc()
    say(L("Outputs:  ", "Wyjścia:  ") + " | ".join(s.name for s in sc.all_speakers()))
    say(L("Inputs:   ", "Wejścia:  ") + " | ".join(m.name for m in sc.all_microphones(include_loopback=False)))
    say(L("Default output: ", "Domyślne wyjście: ") + capture.default_output_name())
    ask(L("\nNow play some MUSIC on the “HomePod” output (e.g. YouTube), then press Enter…", "\nPuść teraz MUZYKĘ na wyjściu „HomePod” (np. YouTube), potem naciśnij Enter…"))

    buf = PcmBuffer(target_ms=10, max_ms=20000)
    raw: list[np.ndarray] = []
    cap = capture.Capture(buf, lambda: mode)

    # record the float data straight from soundcard, before any conversion
    src = cap._open_source(mode)
    say(L(f"Source: {src.name}  (mode {mode})", f"Źródło: {src.name}  (tryb {mode})"))
    with src.recorder(samplerate=RATE, channels=2, blocksize=441) as rec:
        t0 = time.monotonic()
        while time.monotonic() - t0 < 6:
            d = rec.record(numframes=441)
            if d.size:
                raw.append(d.copy())
    data = np.concatenate(raw) if raw else np.zeros((0, 2), dtype=np.float32)
    say(L(f"Recorded {len(data) / RATE:.2f} s, shape {data.shape}, type {data.dtype}", f"Nagrano {len(data) / RATE:.2f} s, kształt {data.shape}, typ {data.dtype}"))
    if len(data):
        peak = float(np.abs(data).max())
        rms = float(np.sqrt(np.mean(data.astype(np.float64) ** 2)))
        say(L(f"Peak {peak:.3f}, RMS {rms:.4f}, spectral flatness L={flatness(data[:, 0]):.3f} (music ~0.0–0.3, white noise ~0.6–1.0)",
              f"Szczyt {peak:.3f}, RMS {rms:.4f}, płaskość widma L={flatness(data[:, 0]):.3f} (muzyka ~0.0–0.3, biały szum ~0.6–1.0)"))
        pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
        with wave.open(str(OUT / "captured.wav"), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm.tobytes())
        say(L("Saved diag/captured.wav", "Zapisano diag/captured.wav"))


# ------------------------------------------------------------------ 2. airplay tones
def _tone_feeder(buf: PcmBuffer, freq: float, dtype: str, stop: threading.Event) -> None:
    t0, n = time.monotonic(), 0
    while not stop.is_set():
        time.sleep(max(0.0, t0 + (n + 441) / RATE - time.monotonic()))
        x = 0.25 * np.sin(2 * math.pi * freq * np.arange(n, n + 441) / RATE)
        buf.push((np.stack([x, x], 1) * 32767).astype(dtype).tobytes(), 0.25)
        n += 441


async def _live_tone(sender: Sender, sid: str, freq: float, dtype: str) -> None:
    stop = threading.Event()
    th = threading.Thread(target=_tone_feeder, args=(sender.buffer, freq, dtype, stop), daemon=True)
    th.start()
    await sender.start(sid)
    await asyncio.sleep(4)
    await sender.stop()
    stop.set()
    say(f"   state: {sender.state} {sender.message}")


async def _file_tone(sender: Sender, sid: str, freq: float) -> None:
    import pyatv
    from pyatv.const import Protocol

    path = OUT / f"ton_{int(freq)}.wav"
    x = 0.25 * np.sin(2 * math.pi * freq * np.arange(int(RATE * 3.5)) / RATE)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.stack([x, x], 1) * 32767).astype("<i2").tobytes())
    conf = copy.deepcopy(sender.speakers[sid].conf)
    for svc in conf.services:
        if svc.protocol != Protocol.RAOP:
            svc.enabled = False
    atv = await pyatv.connect(conf, asyncio.get_running_loop(), storage=sender.storage)
    try:
        await atv.audio.set_volume(sender.volume * 100)
        await asyncio.wait_for(atv.stream.stream_file(str(path)), 20)
    finally:
        atv.close()


async def test_airplay(cfg: Config) -> None:
    say(L("\n=== 2. Test tones on the speaker ===", "\n=== 2. Dźwięki testowe na głośniku ==="))
    sender = Sender(PcmBuffer(), str(DATA / "pairings.conf"))
    sender.volume = 0.3
    await sender.init()
    await sender.scan(timeout=5)
    say(L("Speakers: ", "Głośniki: ") + ", ".join(f"{s.name} [{s.model}]" for s in sender.speakers.values()))
    sid = cfg["speaker"] if cfg["speaker"] in sender.speakers else next(iter(sender.speakers), None)
    if not sid:
        say(L("No speaker found – stopping.", "Nie widzę żadnego głośnika – koniec testu."))
        return
    say(L(f"Testing: {sender.speakers[sid].name}  (volume 30%)", f"Testuję: {sender.speakers[sid].name}  (głośność 30%)"))
    tests = [
        ("A", L("LOW beep (440 Hz) – live, big-endian byte order", "NISKI pisk (440 Hz) – na żywo, kolejność bajtów big-endian"), lambda: _live_tone(sender, sid, 440, ">i2")),
        ("B", L("MIDDLE beep (660 Hz) – live, little-endian byte order", "ŚREDNI pisk (660 Hz) – na żywo, kolejność bajtów little-endian"), lambda: _live_tone(sender, sid, 660, "<i2")),
        ("C", L("HIGH beep (880 Hz) – from a WAV file, the library’s own path", "WYSOKI pisk (880 Hz) – z pliku WAV, oryginalna ścieżka biblioteki"), lambda: _file_tone(sender, sid, 880)),
    ]
    for tag, desc, fn in tests:
        ask(L(f"\n[{tag}] Next: {desc}. Press Enter to play…", f"\n[{tag}] Za chwilę: {desc}. Enter, żeby zagrać…"))
        try:
            await fn()
        except Exception as e:  # noqa: BLE001
            say(f"   ERROR: {e!r}")
        ask(L(f"[{tag}] Clean beep (c), noise (n), silence (x)?", f"[{tag}] Czysty pisk (c), szum (s), cisza (x)?"))


def main() -> None:
    cfg = Config()
    set_lang(cfg["language"])
    say(f"Nurt Audio – diagnostics  {time.strftime('%Y-%m-%d %H:%M:%S')}  Python {sys.version.split()[0]}")
    say(L("Quit Nurt Audio in the system tray first (right-click → Quit).", "Zamknij najpierw Nurt Audio z zasobnika (prawy klik → Zakończ)."))
    mode = "cable" if cfg["mode"] == "auto" else "loopback"
    try:
        test_capture(mode)
    except Exception as e:  # noqa: BLE001
        import traceback

        say("CAPTURE ERROR: " + "".join(traceback.format_exception(e)))
    try:
        loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
        with asyncio.Runner(loop_factory=loop_factory) as runner:
            runner.run(test_airplay(cfg))
    except Exception as e:  # noqa: BLE001
        import traceback

        say("AIRPLAY ERROR: " + "".join(traceback.format_exception(e)))
    say(L("\nDone. Results are in the diag folder. You can close this window.", "\nGotowe. Wyniki są w folderze diag. Możesz zamknąć to okno."))


if __name__ == "__main__":
    main()
