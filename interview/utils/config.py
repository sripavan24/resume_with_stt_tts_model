from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from interview.utils.logger import setup_logger

logger = setup_logger("config")

# ----------------------------------------------------------------------
# Load environment variables from a .env file (if present) before any
# settings below are read. This checks the project root explicitly
# (three levels up from this file: interview/utils/config.py -> project
# root), and falls back to dotenv's default upward search from cwd.
# ----------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_ENV_PATH = _PROJECT_ROOT / ".env"

if _ENV_PATH.exists():
    load_dotenv(dotenv_path=_ENV_PATH)
    logger.info("Loaded environment variables from %s", _ENV_PATH)
else:
    # Fall back to default search behavior (checks cwd and parents)
    load_dotenv()
    logger.warning(
        ".env file not found at %s — falling back to default dotenv search",
        _ENV_PATH,
    )


@dataclass
class AppConfig:
    base_dir: Path = Path(__file__).resolve().parent.parent

    openai_api_key: str = field(
        default_factory=lambda: os.environ.get("OPENAI_API_KEY", "")
    )
    openai_model: str = field(
        default_factory=lambda: os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    )

    whisper_model_size: str = field(
        default_factory=lambda: os.environ.get("WHISPER_MODEL_SIZE", "base")
    )
    whisper_device: str = field(
        default_factory=lambda: os.environ.get("WHISPER_DEVICE", "cpu")
    )
    whisper_compute_type: str = field(
        default_factory=lambda: os.environ.get("WHISPER_COMPUTE_TYPE", "float16")
        if os.environ.get("WHISPER_DEVICE", "cpu") == "cuda"
        else "int8"
    )

    tts_provider: str = field(
        default_factory=lambda: os.environ.get("TTS_PROVIDER", "gpt")
    )
    kokoro_model_path: str = field(
        default_factory=lambda: os.environ.get("KOKORO_MODEL_PATH", "")
    )

    faiss_index_path: Path = field(
        default_factory=lambda: Path(
            os.environ.get(
                "FAISS_INDEX_PATH",
                str(Path(__file__).resolve().parent.parent / "outputs" / "faiss_index.bin"),
            )
        )
    )

    upload_dir: Path = field(
        default_factory=lambda: Path(
            os.environ.get(
                "UPLOAD_DIR",
                str(Path(__file__).resolve().parent.parent / "uploads"),
            )
        )
    )
    output_dir: Path = field(
        default_factory=lambda: Path(
            os.environ.get(
                "OUTPUT_DIR",
                str(Path(__file__).resolve().parent.parent / "outputs"),
            )
        )
    )

    audio_sample_rate: int = 16000
    audio_channels: int = 1
    audio_chunk_duration_ms: int = 100
    vad_threshold: float = 0.3
    silence_timeout_ms: int = 2000

    def __post_init__(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if self.openai_api_key:
            logger.info("OpenAI API key configured")
        else:
            logger.warning("OPENAI_API_KEY not set — LLM features will fail")


settings = AppConfig()