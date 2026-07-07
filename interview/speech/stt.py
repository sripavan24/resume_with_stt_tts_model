from __future__ import annotations

import time
from typing import Optional

import numpy as np
from faster_whisper import WhisperModel

from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("stt")


class SpeechToText:
    _instance: Optional["SpeechToText"] = None

    def __new__(cls) -> "SpeechToText":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self.model_size: str = settings.whisper_model_size
        self.device: str = settings.whisper_device
        self.compute_type: str = settings.whisper_compute_type
        self._model: Optional[WhisperModel] = None
        logger.debug(
            "SpeechToText configured: model_size=%s device=%s compute_type=%s",
            self.model_size,
            self.device,
            self.compute_type,
        )

    @property
    def model(self) -> WhisperModel:
        if self._model is None:
            logger.info(
                "Loading Whisper model '%s' on %s (compute_type=%s)...",
                self.model_size,
                self.device,
                self.compute_type,
            )
            load_start = time.perf_counter()
            try:
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                )
            except Exception:
                logger.exception(
                    "Failed to load Whisper model '%s' on %s (compute_type=%s)",
                    self.model_size,
                    self.device,
                    self.compute_type,
                )
                raise
            load_elapsed = time.perf_counter() - load_start
            logger.info("Whisper model loaded in %.2fs", load_elapsed)
        return self._model

    def transcribe(self, audio_data: bytes) -> str:
        if not audio_data:
            logger.debug("transcribe() called with empty audio_data, skipping")
            return ""

        num_bytes = len(audio_data)
        num_samples = num_bytes // 2  # int16 = 2 bytes per sample
        logger.debug(
            "transcribe() received %d bytes (%d int16 samples, ~%.2fs @16kHz)",
            num_bytes,
            num_samples,
            num_samples / 16000.0,
        )

        try:
            audio_np = (
                np.frombuffer(audio_data, dtype=np.int16).astype(np.float32)
                / 32768.0
            )
        except Exception:
            logger.exception(
                "Failed to convert audio_data to numpy array (%d bytes)", num_bytes
            )
            return ""

        logger.debug(
            "audio_np shape=%s dtype=%s min=%.4f max=%.4f",
            audio_np.shape,
            audio_np.dtype,
            float(audio_np.min()) if audio_np.size else 0.0,
            float(audio_np.max()) if audio_np.size else 0.0,
        )

        transcribe_start = time.perf_counter()
        try:
            segments, info = self.model.transcribe(
                audio_np,
                beam_size=5,
                language="en",
                vad_filter=True,
            )
            segments = list(segments)  # materialize generator for logging/debugging
        except Exception:
            logger.exception(
                "Whisper transcription failed for %d-byte audio chunk", num_bytes
            )
            return ""
        transcribe_elapsed = time.perf_counter() - transcribe_start

        logger.debug(
            "Whisper returned %d segment(s) in %.2fs",
            len(segments),
            transcribe_elapsed,
        )
        for i, seg in enumerate(segments):
            logger.debug(
                "  segment[%d]: [%.2fs -> %.2fs] %r",
                i,
                getattr(seg, "start", -1),
                getattr(seg, "end", -1),
                seg.text,
            )

        text = " ".join(seg.text for seg in segments)

        duration = info.duration if hasattr(info, "duration") else 0
        language = info.language if hasattr(info, "language") else "en"
        language_probability = (
            info.language_probability if hasattr(info, "language_probability") else 0
        )

        logger.info(
            "Transcribed %.2fs audio in %.2fs (lang=%s, prob=%.2f): %r",
            duration,
            transcribe_elapsed,
            language,
            language_probability,
            text.strip()[:120],
        )

        print("\n" + "=" * 70)
        print("🎤 CANDIDATE STT")
        print("=" * 70)
        print(text if text else "[No speech detected]")
        print("=" * 70 + "\n")

        return text

    def transcribe_file(self, audio_path: str) -> str:
        logger.debug("transcribe_file() called with path=%s", audio_path)
        transcribe_start = time.perf_counter()
        try:
            segments, info = self.model.transcribe(
                audio_path,
                beam_size=5,
                language="en",
                vad_filter=True,
            )
            segments = list(segments)
        except Exception:
            logger.exception("Failed to transcribe file %s", audio_path)
            return ""
        transcribe_elapsed = time.perf_counter() - transcribe_start

        text = " ".join(seg.text for seg in segments)
        logger.info(
            "Transcribed file %s in %.2fs (%d segments)",
            audio_path,
            transcribe_elapsed,
            len(segments),
        )
        return text.strip()


stt_service = SpeechToText()