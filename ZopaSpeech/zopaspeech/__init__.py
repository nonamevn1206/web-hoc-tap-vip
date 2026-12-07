"""ZopaSpeech: Truthful subtitle parsing, chunked ASR pipeline, media sync & pronunciation."""
from .parsers import (
    SubtitleParseResult,
    is_placeholder_transcript,
    parse_json_transcript,
    parse_lrc,
    parse_srt_or_vtt,
    parse_subtitle_payload,
)
from .classifier import (
    build_exercises_from_transcript,
    classify_media_kind,
    estimate_text_cefr,
    segment_by_meaning_and_pause,
)
from .asr import (
    TranscriptExtractionResult,
    extract_youtube_transcript_truthful,
    fetch_youtube_metadata,
)
from .jobs import ZopaSpeechJobStore
from .pronunciation import (
    VOICE_CATALOG,
    evaluate_pronunciation_deterministic,
    resolve_tts_voice,
    text_to_ipa_summary,
)

__all__ = [
    "SubtitleParseResult",
    "TranscriptExtractionResult",
    "VOICE_CATALOG",
    "ZopaSpeechJobStore",
    "build_exercises_from_transcript",
    "classify_media_kind",
    "estimate_text_cefr",
    "evaluate_pronunciation_deterministic",
    "extract_youtube_transcript_truthful",
    "fetch_youtube_metadata",
    "is_placeholder_transcript",
    "parse_json_transcript",
    "parse_lrc",
    "parse_srt_or_vtt",
    "parse_subtitle_payload",
    "resolve_tts_voice",
    "segment_by_meaning_and_pause",
    "text_to_ipa_summary",
]
