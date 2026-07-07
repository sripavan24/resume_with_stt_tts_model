from __future__ import annotations

import io
import numpy as np
import soundfile as sf
import torch
from typing import Any, Optional

from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("tts")


class TextToSpeech:
    def __init__(self) -> None:
        self._kokoro_model: Optional[Any] = None

    def _load_kokoro(self) -> Any:
        if self._kokoro_model is None:
            from kokoro import KPipeline
            self._kokoro_model = KPipeline(lang_code="a")
            logger.info("Kokoro TTS model loaded successfully")
        return self._kokoro_model

    def synthesize(self, text: str) -> bytes:
        """Only Kokoro - Female Voice"""
        return self._synthesize_kokoro(text)

    def _synthesize_kokoro(self, text: str) -> bytes:
        try:
            # Good natural female voices (you can change if you want)
            voice = "af_heart"        # soft, friendly female
            # Alternatives: "af_bella", "af_jessica", "af_sarah"

            logger.info(f"Generating speech with Kokoro voice: {voice}")

            pipeline = self._load_kokoro()
            generator = pipeline(text, voice=voice, speed=1.0)

            audio_chunks = []
            for i, (gs, ps, audio) in enumerate(generator):
                if isinstance(audio, torch.Tensor):
                    audio = audio.detach().cpu().numpy()
                audio = np.asarray(audio, dtype=np.float32)
                audio_chunks.append(audio)

            if not audio_chunks:
                return self._silence_pcm(len(text))

            full_audio = np.concatenate(audio_chunks)

            # Convert to WAV bytes
            wav_buffer = io.BytesIO()
            sf.write(
                wav_buffer,
                full_audio,
                samplerate=24000,
                format="WAV",
                subtype="PCM_16",
            )
            print(f"Kokoro TTS: {len(text)} chars → {len(wav_buffer.getvalue())} bytes")

            print(30*"-")
            logger.info(f"Kokoro TTS: {len(text)} chars → {len(wav_buffer.getvalue())} bytes")
            return wav_buffer.getvalue()

        except Exception as exc:
            logger.exception("Kokoro TTS failed: %s", exc)
            return self._silence_pcm(len(text))

    def _silence_pcm(self, text_len: int) -> bytes:
        """Fallback silence"""
        duration_samples = max(16000, text_len * 50)
        return np.zeros(duration_samples, dtype=np.int16).tobytes()


# Global service
tts_service = TextToSpeech()