from __future__ import annotations

import io
import struct
import wave
from typing import Optional

import numpy as np

from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("audio_processor")


class AudioProcessor:
    def __init__(self) -> None:
        self.sample_rate: int = settings.audio_sample_rate
        self.channels: int = settings.audio_channels
        self.sample_width: int = 2  # 16-bit PCM
        self.vad_threshold: float = settings.vad_threshold
        self.silence_timeout_ms: int = settings.silence_timeout_ms
        self.chunk_duration_ms: int = settings.audio_chunk_duration_ms

        self._buffer: list[bytes] = []
        self._silence_frames: int = 0
        self._is_speaking: bool = False

    def reset(self) -> None:
        self._buffer.clear()
        self._silence_frames = 0
        self._is_speaking = False

    def add_chunk(self, pcm_bytes: bytes) -> None:
        self._buffer.append(pcm_bytes)

    def pcm_to_wav(self, pcm_data: bytes) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(self.sample_width)
            wf.setframerate(self.sample_rate)
            wf.writeframes(pcm_data)
        return buffer.getvalue()

    def pcm_to_numpy(self, pcm_data: bytes) -> np.ndarray:
        count = len(pcm_data) // 2
        return np.frombuffer(pcm_data, dtype=np.int16).astype(np.float32) / 32768.0

    def numpy_to_pcm(self, audio: np.ndarray) -> bytes:
        return (audio * 32768.0).astype(np.int16).tobytes()

    def detect_voice_activity(self, pcm_data: bytes) -> bool:
        audio = self.pcm_to_numpy(pcm_data)
        rms = float(np.sqrt(np.mean(audio**2)))
        return rms > self.vad_threshold

    def process_stream_chunk(
        self, pcm_bytes: bytes
    ) -> Optional[bytes]:
        self.add_chunk(pcm_bytes)
        is_voice = self.detect_voice_activity(pcm_bytes)

        if is_voice:
            self._is_speaking = True
            self._silence_frames = 0
            return None
        elif self._is_speaking:
            self._silence_frames += 1
            silence_ms = (
                self._silence_frames * self.chunk_duration_ms
            )
            if silence_ms >= self.silence_timeout_ms:
                complete = b"".join(self._buffer)
                self.reset()
                return complete
        return None

    def flush(self) -> Optional[bytes]:
        if not self._buffer:
            return None
        complete = b"".join(self._buffer)
        self.reset()
        return complete

    def resample(
        self, audio: np.ndarray, orig_rate: int
    ) -> np.ndarray:
        if orig_rate == self.sample_rate:
            return audio
        ratio = self.sample_rate / orig_rate
        new_len = int(len(audio) * ratio)
        return np.interp(
            np.linspace(0, len(audio) - 1, new_len),
            np.arange(len(audio)),
            audio,
        ).astype(np.float32)


audio_processor = AudioProcessor()
