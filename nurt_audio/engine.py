"""Live PCM → AirPlay (RAOP) sender built on pyatv.

pyatv only knows how to stream files/URLs, so we plug a custom AudioSource into its
RAOP stream path. The source pulls PCM from a thread-safe buffer that the capture
thread fills in real time, padding with silence on underrun so the stream never ends.
"""
from __future__ import annotations

import asyncio
import copy
import io
import logging
import threading
import time
from dataclasses import dataclass

import pyatv
import pyatv.protocols.raop as raop_mod
from pyatv.const import Protocol
from pyatv.interface import MediaMetadata
from pyatv.protocols.raop.audio_source import AudioSource

from .i18n import t

log = logging.getLogger("nurt_audio.engine")

RATE, CHANNELS, SAMPLE_BYTES = 44100, 2, 2
FRAME_BYTES = CHANNELS * SAMPLE_BYTES


class PcmBuffer:
    """Ring-ish byte buffer between the capture thread and the network sender."""

    def __init__(self, target_ms: int = 60, max_ms: int = 300):
        self._buf = bytearray()
        self._lock = threading.Lock()
        self.target = int(RATE * target_ms / 1000) * FRAME_BYTES
        self.max = int(RATE * max_ms / 1000) * FRAME_BYTES
        self.primed = False
        self.last_sound = 0.0      # monotonic time of last non-silent block
        self.last_push = 0.0
        self.peak = 0.0
        self.underruns = 0
        self.drops = 0

    def push(self, pcm: bytes, peak: float) -> None:
        now = time.monotonic()
        with self._lock:
            self._buf += pcm
            if len(self._buf) > self.max:            # sender slower than capture clock
                cut = len(self._buf) - self.target
                del self._buf[:cut - cut % FRAME_BYTES]
                self.drops += 1
        self.peak = peak
        self.last_push = now
        if peak > 0.002:
            self.last_sound = now

    def pull(self, nbytes: int) -> bytes:
        with self._lock:
            if not self.primed:
                if len(self._buf) >= self.target:
                    self.primed = True
                else:
                    return bytes(nbytes)
            if len(self._buf) < nbytes:               # capture slower than network: re-prime
                self.primed = False
                self.underruns += 1
                out = bytes(self._buf) + bytes(nbytes - len(self._buf))
                self._buf.clear()
                return out
            out = bytes(self._buf[:nbytes])
            del self._buf[:nbytes]
            return out

    def clear(self) -> None:
        with self._lock:
            self._buf.clear()
            self.primed = False

    def silent_for(self) -> float:
        return time.monotonic() - self.last_sound if self.last_sound else 1e9


class LiveInput(io.BufferedIOBase):
    """Marker object handed to pyatv's stream_file; our patched open_source recognises it."""

    def __init__(self, buffer: PcmBuffer):
        super().__init__()
        self.buffer = buffer


class LiveSource(AudioSource):
    def __init__(self, buffer: PcmBuffer, title: str):
        self.buffer = buffer
        self.title = title

    async def readframes(self, nframes: int) -> bytes:
        return self.buffer.pull(nframes * FRAME_BYTES)

    async def get_metadata(self) -> MediaMetadata:
        return MediaMetadata(title=self.title, artist="Windows")

    @property
    def sample_rate(self) -> int:
        return RATE

    @property
    def channels(self) -> int:
        return CHANNELS

    @property
    def sample_size(self) -> int:
        return SAMPLE_BYTES

    @property
    def duration(self) -> int:
        return 0


_orig_open_source = raop_mod.open_source


async def _patched_open_source(source, sample_rate, channels, sample_size):
    if isinstance(source, LiveInput):
        if (sample_rate, channels, sample_size) != (RATE, CHANNELS, SAMPLE_BYTES):
            raise RuntimeError(t("e_format", rate=sample_rate, ch=channels, bits=sample_size * 8))
        return LiveSource(source.buffer, getattr(source, "title", None) or t("meta_title"))
    return await _orig_open_source(source, sample_rate, channels, sample_size)


raop_mod.open_source = _patched_open_source

# Receiver-side buffer. pyatv default is 1.5 s; "low" asks for 0.5 s (less lag with video,
# but more sensitive to Wi-Fi hiccups).
LATENCY_PRESETS = {"normal": None, "low": 22050, "minimal": 11025}  # 1.5 s / 0.5 s / 0.25 s
_latency_frames: int | None = None


def set_latency(preset: str) -> None:
    global _latency_frames
    _latency_frames = LATENCY_PRESETS.get(preset)


from pyatv.protocols.raop.protocols import StreamContext  # noqa: E402

_orig_reset = StreamContext.reset


def _patched_reset(self):
    _orig_reset(self)
    if _latency_frames:
        self.latency = _latency_frames


StreamContext.reset = _patched_reset


@dataclass
class Speaker:
    id: str
    name: str
    model: str
    address: str
    conf: object


class Sender:
    """Owns discovery and one live AirPlay session. Runs inside an asyncio loop."""

    def __init__(self, buffer: PcmBuffer, storage_path: str, title: str | None = None):
        self.buffer = buffer
        self.storage_path = storage_path
        self.title = title
        self.speakers: dict[str, Speaker] = {}
        self.atv = None
        self.task: asyncio.Task | None = None
        self.target: str | None = None
        self.state = "idle"            # idle | connecting | streaming | error
        self.message = ""
        self.started_at = 0.0
        self.ended_by_remote = False
        self.volume = 0.5
        self._stopping = False
        self.storage = None
        self.on_change = lambda: None

    # ---------------------------------------------------------------- discovery
    async def init(self):
        from pyatv.storage.file_storage import FileStorage

        self.storage = FileStorage(self.storage_path, asyncio.get_running_loop())
        try:
            await self.storage.load()
        except Exception:  # noqa: BLE001
            log.exception("storage")

    async def scan(self, timeout: float = 4) -> None:
        confs = await pyatv.scan(asyncio.get_running_loop(), timeout=timeout, storage=self.storage)
        found = {}
        for c in confs:
            if not c.get_service(Protocol.RAOP):
                continue
            model = str(getattr(c.device_info, "model_str", "") or "AirPlay")
            found[str(c.identifier)] = Speaker(str(c.identifier), c.name, model, str(c.address), c)
        # keep a speaker we're streaming to even if it missed one scan
        for sid, sp in self.speakers.items():
            if sid not in found and sid == self.target and self.state in ("connecting", "streaming"):
                found[sid] = sp
        changed = set(found) != set(self.speakers)
        self.speakers = found
        if changed:
            self.on_change()

    # ---------------------------------------------------------------- streaming
    @property
    def active(self) -> bool:
        return self.task is not None and not self.task.done()

    def _set(self, state: str, message: str = "") -> None:
        self.state, self.message = state, message
        self.on_change()

    async def start(self, speaker_id: str) -> None:
        if self.active and self.target == speaker_id:
            return
        await self.stop()
        sp = self.speakers.get(speaker_id)
        if sp is None:
            await self.scan()
            sp = self.speakers.get(speaker_id)
        if sp is None:
            self._set("error", t("e_not_found"))
            return
        self.target = speaker_id
        self.ended_by_remote = False
        self._set("connecting", t("st_connecting", name=sp.name))
        try:
            # Only the audio-streaming protocol (RAOP) is needed. Skipping the others avoids
            # the AirPlay remote-control tunnel, which HomePods often refuse.
            conf = copy.deepcopy(sp.conf)
            for svc in conf.services:
                if svc.protocol != Protocol.RAOP:
                    svc.enabled = False
            self.atv = await asyncio.wait_for(
                pyatv.connect(conf, asyncio.get_running_loop(), storage=self.storage), 15)
            try:
                await self.atv.audio.set_volume(self.volume * 100)
            except Exception:  # noqa: BLE001
                log.debug("pre-stream volume failed", exc_info=True)
        except Exception as e:  # noqa: BLE001
            log.exception("connect")
            await self._close_atv()
            self._set("error", t("e_connect_failed", name=sp.name, err=e or e.__class__.__name__))
            return

        self.buffer.clear()
        src = LiveInput(self.buffer)
        src.title = self.title  # type: ignore[attr-defined]
        meta = MediaMetadata(title=self.title or t("meta_title"), artist="Windows")
        self.started_at = time.monotonic()
        self.task = asyncio.create_task(self._run(src, meta, sp))

    async def _run(self, src, meta, sp: Speaker) -> None:
        try:
            self._set("streaming", t("st_playing", name=sp.name).lstrip("▶ "))
            await self.atv.stream.stream_file(src, metadata=meta)
            # stream_file returns normally when we stop it, or when the receiver ends the session
            if not self._stopping:
                self.ended_by_remote = True
                self._set("idle", t("e_ended_remote", name=sp.name))
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            if self._stopping:
                return
            log.exception("stream")
            self._set("error", t("e_dropped", name=sp.name, err=e or e.__class__.__name__))
        finally:
            await self._close_atv()

    async def stop(self) -> None:
        self._stopping = True
        try:
            await self._stop()
        finally:
            self._stopping = False

    async def _stop(self) -> None:
        task, self.task = self.task, None
        if task and not task.done():
            try:
                if self.atv:
                    await asyncio.wait_for(self.atv.remote_control.stop(), 3)
            except BaseException:  # noqa: BLE001
                pass
            try:
                await asyncio.wait_for(asyncio.shield(task), 4)
            except BaseException:  # noqa: BLE001
                task.cancel()
        await self._close_atv()
        if self.state in ("streaming", "connecting"):
            self._set("idle", "")

    async def _close_atv(self) -> None:
        if self.atv:
            try:
                self.atv.close()
            except Exception:  # noqa: BLE001
                pass
            self.atv = None

    async def set_volume(self, v: float) -> None:
        self.volume = max(0.0, min(1.0, v))
        if self.atv and self.active:
            try:
                await self.atv.audio.set_volume(self.volume * 100)
            except Exception:  # noqa: BLE001
                log.exception("volume")
