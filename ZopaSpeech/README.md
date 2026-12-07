# ZopaSpeech 0.2.0

Independent, truthful media transcript, subtitle synchronization, multi-hour chunked processing, and pronunciation evaluation engine for Zopalish.

## Design Guarantees
- **Zero Fake Transcripts**: Never fabricates dialogue from video titles, descriptions, or LLM prompts when captions/audio are unavailable. Unavailable videos report `UNAVAILABLE_PLAY_ONLY` or `BLOCKED` honestly.
- **No Fake Timestamps**: Untimed plain text (`TXT`) is returned as `UNTIMED_TEXT` (`has_timestamps=false`) rather than fabricated spacing.
- **Full Multi-Hour Support**: Parses full-length captions (`SRT`, `VTT`, `LRC`, `JSON`, `json3`) without arbitrary 40-line/180-line truncation, and processes long media in durable checkpointed chunks (`PARTIAL_READY` -> `READY`).
- **Real Media Clock Sync**: Word-level highlight enabled only when valid word timestamps exist (`has_word_timestamps=true`); otherwise sentence-level highlight synced to actual media playback time.
- **Deterministic Pronunciation**: Supports `en-GB` and `en-US` Edge-TTS voices (`voice_source="tts"`) separated cleanly from `human_recording`, deterministic IPA/stress lookup, and reproducible alignment scoring.

```sh
python -m unittest discover -s tests -v
```
