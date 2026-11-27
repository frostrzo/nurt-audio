"""Decides when to stream: watches the Windows output device, silence and the speaker."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

from . import capture
from .engine import PcmBuffer, Sender, set_latency
from .i18n import set_lang, t
from .volume import VolumeWatcher

log = logging.getLogger("nurt_audio")

if sys.platform == "win32":
    DATA = Path(os.environ.get("APPDATA", Path.home())) / "NurtAudio"
else:
    DATA = Path.home() / ".nurt-audio"
DATA.mkdir(parents=True, exist_ok=True)

DEFAULTS = {
    "speaker": None,          # pyatv identifier
    "speaker_name": "",
    "mode": "auto",           # auto: stream when Windows output = VB-CABLE ("HomePod"); loopback: whole PC
    "enabled": True,
    "volume": 0.5,
    "sleep_after_min": 15,    # disconnect after this much silence, reconnect on sound
    "title": None,            # name shown on the speaker / iPhone; None = "Computer"/"Komputer"
    "language": None,         # "en" | "pl"; None = ask on first start
    "latency": "normal",
    "sync_volume": True,      # Windows volume slider/keys control the speaker volume      # normal ≈1.5 s, low ≈0.5 s
    "first_run": True,
}


class Config:
    def __init__(self):
        self.path = DATA / "config.json"
        self.data = dict(DEFAULTS)
        try:
            self.data.update(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def __getitem__(self, k):
        return self.data[k]

    def set(self, **kw):
        self.data.update(kw)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)


class Controller:
    def __init__(self, notify=lambda title, msg: None):
        self.cfg = Config()
        set_lang(self.cfg["language"])
        # small local buffer: ~60 ms normally, trimmed back as soon as it exceeds ~200 ms
        self.buffer = PcmBuffer(target_ms=60, max_ms=200)
        self.sender = Sender(self.buffer, str(DATA / "pairings.conf"), self.cfg["title"])
        self.sender.volume = float(self.cfg["volume"])
        set_latency(self.cfg["latency"])
        self.capture: capture.Capture | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.notify = notify
        self.on_change = lambda: None
        self.sender.on_change = self._changed

        self.routed = False            # should audio go to the speaker right now?
        self.sleeping = False          # disconnected because of long silence
        self.hold = False              # receiver kicked us out; wait for fresh sound
        self.hold_saw_silence = False
        self.fail_count = 0
        self.backoff_until = 0.0
        self.unrouted_since = 0.0
        self.cable = False
        self.cable_present = True
        self.cable_label = "HomePod"
        self._cable_checked = 0.0
        self.output_name = ""
        self._last_state = ""
        self._vol_target: float | None = None
        self._vol_task: asyncio.Task | None = None
        self._vol_dirty_at = 0.0
        self.volume_watcher = VolumeWatcher(self._on_windows_volume, self._sync_active)

    # ------------------------------------------------------------- threads
    def start(self) -> None:
        self.capture = capture.Capture(self.buffer, self.capture_mode)
        self.capture.start()
        self.volume_watcher.start()
        t = threading.Thread(target=self._run_loop, daemon=True, name="asyncio")
        t.start()
        while self.loop is None:
            time.sleep(0.02)

    def _run_loop(self) -> None:
        loop = asyncio.SelectorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self.loop = loop
        loop.run_until_complete(self._main())

    def call(self, coro_fn, *args):
        """Run a coroutine on the controller loop from another thread (tray)."""
        if self.loop:
            return asyncio.run_coroutine_threadsafe(coro_fn(*args), self.loop)

    # ------------------------------------------------------------- volume sync
    def _sync_active(self) -> bool:
        return bool(self.cfg["sync_volume"]) and self.cfg["mode"] == "auto" and self.cable

    def _on_windows_volume(self, level: float) -> None:      # from the watcher thread
        if self.loop:
            self.loop.call_soon_threadsafe(self._apply_volume, level)

    def _apply_volume(self, level: float) -> None:
        self.cfg.data["volume"] = level
        self._vol_dirty_at = time.monotonic()
        self._vol_target = level
        self.sender.volume = level
        if self._vol_task is None or self._vol_task.done():
            self._vol_task = asyncio.create_task(self._push_volume())
        self.on_change()

    async def _push_volume(self) -> None:
        """Send the newest level to the speaker, at most ~7×/s while the slider moves."""
        sent = None
        while self._vol_target is not None and self._vol_target != sent:
            sent = self._vol_target
            if self.sender.active:
                await self.sender.set_volume(sent)
            await asyncio.sleep(0.15)

    def capture_mode(self) -> str:
        return "cable" if self.cfg["mode"] == "auto" else "loopback"

    def _changed(self) -> None:
        st = self.sender.state
        if st != self._last_state:
            if st == "streaming":
                self.fail_count = 0
                self.notify("Nurt Audio", self.sender.message)
            elif st == "error":
                self.notify(t("n_problem"), self.sender.message)
            elif st == "idle" and self.sender.ended_by_remote:
                self.notify("Nurt Audio", self.sender.message + "\n" + t("n_resume_hint"))
            self._last_state = st
        self.on_change()

    # ------------------------------------------------------------- main logic
    async def _main(self) -> None:
        await self.sender.init()
        asyncio.create_task(self._scan_loop())
        while True:
            try:
                await self._tick()
            except Exception:  # noqa: BLE001
                log.exception("tick")
            await asyncio.sleep(0.5)

    async def _scan_loop(self) -> None:
        delay = 2
        while True:
            try:
                await self.sender.scan()
                sid = self.cfg["speaker"]
                if sid and sid in self.sender.speakers:
                    name = self.sender.speakers[sid].name
                    if name != self.cfg["speaker_name"]:
                        self.cfg.set(speaker_name=name)
                elif not sid and len(self.sender.speakers) == 1:
                    only = next(iter(self.sender.speakers.values()))
                    self.cfg.set(speaker=only.id, speaker_name=only.name)
                    self.on_change()
            except Exception:  # noqa: BLE001
                log.exception("scan")
            await asyncio.sleep(delay)
            delay = min(30, delay + 4)

    async def _tick(self) -> None:
        now = time.monotonic()
        if self._vol_dirty_at and now - self._vol_dirty_at > 3:   # persist slider changes lazily
            self._vol_dirty_at = 0.0
            self.cfg.set()
        self.output_name = await asyncio.to_thread(capture.default_output_name)
        self.cable = capture._is_cable(self.output_name)
        if now - self._cable_checked > 5:
            self._cable_checked = now
            name = await asyncio.to_thread(capture.cable_speaker_name)
            present = name is not None
            label = (name or "CABLE Input").split(" (")[0]
            if (present, label) != (self.cable_present, self.cable_label):
                self.cable_present, self.cable_label = present, label
                self.on_change()
        routed = bool(self.cfg["enabled"]) and (self.cable if self.cfg["mode"] == "auto" else True)
        if routed != self.routed:
            self.routed = routed
            self.unrouted_since = now
            self.sleeping = self.hold = False
            self.backoff_until = 0
            self.on_change()
        speaker = self.cfg["speaker"]
        s = self.sender

        if not routed or not speaker:
            if s.active and now - self.unrouted_since > 1.0:
                await s.stop()
            return

        if s.active or s.state == "connecting":
            if s.active and self.buffer.silent_for() > 60 * float(self.cfg["sleep_after_min"]):
                log.info("Long silence – disconnecting")
                self.sleeping = True
                await s.stop()
                self.on_change()
            return

        # not streaming but we should be
        if s.ended_by_remote and not self.hold:
            self.hold, self.hold_saw_silence = True, False
            s.ended_by_remote = False
        if self.hold:
            if self.buffer.silent_for() > 2.5:
                self.hold_saw_silence = True
            if not (self.hold_saw_silence and self.buffer.silent_for() < 0.5):
                return
            self.hold = False
        if self.sleeping:
            if self.buffer.silent_for() > 0.5:
                return
            self.sleeping = False
        if now < self.backoff_until:
            return

        await s.start(speaker)
        if s.state == "error":
            self.fail_count += 1
            self.backoff_until = time.monotonic() + min(60, 2 ** self.fail_count)

    # ------------------------------------------------------------- actions (called from tray)
    async def select_speaker(self, sid: str) -> None:
        sp = self.sender.speakers.get(sid)
        self.cfg.set(speaker=sid, speaker_name=sp.name if sp else "")
        self.hold = self.sleeping = False
        self.backoff_until = 0
        if self.sender.active:
            await self.sender.stop()
        self.on_change()

    async def set_volume(self, v: float) -> None:
        if self._sync_active():
            self.volume_watcher.request(v)   # moves the Windows slider; the watcher feeds it back
            return
        self.cfg.set(volume=v)
        await self.sender.set_volume(v)
        self.on_change()

    async def set_mode(self, mode: str) -> None:
        self.cfg.set(mode=mode)
        if self.sender.active:
            await self.sender.stop()
        self.on_change()

    async def set_sync_volume(self, on: bool) -> None:
        self.cfg.set(sync_volume=on)
        self.volume_watcher.last = None
        self.on_change()

    async def set_latency(self, preset: str) -> None:
        self.cfg.set(latency=preset)
        set_latency(preset)
        if self.sender.active:          # takes effect on the next connection
            await self.sender.stop()
        self.on_change()

    async def set_enabled(self, on: bool) -> None:
        self.cfg.set(enabled=on)
        self.hold = self.sleeping = False
        self.backoff_until = 0
        self.fail_count = 0
        self.on_change()

    async def reconnect(self) -> None:
        self.hold = self.sleeping = False
        self.backoff_until = 0
        await self.sender.stop()

    async def rescan(self) -> None:
        await self.sender.scan(timeout=5)

    async def shutdown(self) -> None:
        await self.sender.stop()

    # ------------------------------------------------------------- status text
    def status_text(self) -> str:
        s = self.sender
        name = self.cfg["speaker_name"] or t("speaker_generic")
        if not self.cfg["speaker"]:
            return t("st_pick_speaker") if s.speakers else t("st_searching")
        if not self.cfg["enabled"]:
            return t("st_off")
        if self.cfg["mode"] == "auto" and not self.routed:
            if not self.cable_present:
                return t("st_no_cable")
            return t("st_waiting", label=self.cable_label)
        if s.state == "streaming":
            return t("st_playing", name=name)
        if s.state == "connecting":
            return t("st_connecting", name=name)
        if self.hold:
            return t("st_hold", name=name)
        if self.sleeping:
            return t("st_sleeping")
        if s.state == "error":
            return t("st_error", msg=s.message)
        return t("st_preparing", name=name)
