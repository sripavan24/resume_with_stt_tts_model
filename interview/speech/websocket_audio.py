from __future__ import annotations

import json
from typing import Any, Callable, Optional

from channels.generic.websocket import AsyncWebsocketConsumer

from interview.speech.audio_processor import AudioProcessor
from interview.utils.logger import setup_logger

logger = setup_logger("websocket_audio")


class AudioStreamHandler:
    def __init__(
        self,
        consumer: AsyncWebsocketConsumer,
        audio_processor: AudioProcessor,
        on_transcript_ready: Callable[[str], Any],
    ) -> None:
        self.consumer = consumer
        self.processor = audio_processor
        self.on_transcript_ready = on_transcript_ready
        self._is_streaming: bool = False

    async def handle_audio_chunk(self, payload: bytes) -> None:
        self._is_streaming = True
        self.processor.add_chunk(payload)

        utterance = self.processor.process_stream_chunk(payload)
        if utterance is not None:
            logger.debug("Utterance complete (%d bytes)", len(utterance))
            await self.on_transcript_ready(utterance)

    async def handle_text_message(self, text_data: str) -> None:
        try:
            data = json.loads(text_data)
            msg_type = data.get("type", "")

            if msg_type == "start_stream":
                self.processor.reset()
                self._is_streaming = True
                await self.consumer.send_json({"type": "stream_started"})

            elif msg_type == "stop_stream":
                self._is_streaming = False
                remaining = self.processor.flush()
                if remaining is not None:
                    await self.on_transcript_ready(remaining)
                await self.consumer.send_json({"type": "stream_stopped"})

            elif msg_type == "skip_question":
                await self.consumer.send_json(
                    {"type": "question_skipped", "data": data}
                )

        except json.JSONDecodeError as exc:
            logger.error("Invalid JSON message: %s", exc)

    @property
    def is_streaming(self) -> bool:
        return self._is_streaming
