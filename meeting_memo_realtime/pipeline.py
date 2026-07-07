#!/usr/bin/env python3
"""Command‑line interface for the meeting memo assistant.

This script allows you to process an audio file or transcript on disk
without running the HTTP server.  It loads local models if available
and falls back to heuristics if necessary.

Usage::

    python -m meeting_memo_realtime.pipeline --input audio.wav --output memo.json

If ``--output`` is omitted or set to ``-``, the memo is printed to stdout.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .transcriber_whisper import WhisperTranscriber, ModelNotAvailableError
from .diarizer_pyannote import Diarizer, NoDiarizationModel
from .summarizer_llm import Summarizer, NoSummarizationModel


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a meeting memo from an audio file or transcript.")
    parser.add_argument("--input", type=str, required=True, help="Path to the audio file (WAV/MP3).")
    parser.add_argument("--output", type=str, default="-", help="Path to write the memo JSON; use '-' for stdout.")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    # ASR
    root = Path(__file__).resolve().parent
    whisper_model = root / "models" / "whisper" / "small"
    try:
        transcriber = WhisperTranscriber(str(whisper_model))
    except ModelNotAvailableError:
        transcriber = None

    if transcriber is None:
        raise RuntimeError(
            "ASR model not available. Please download the Whisper model into models/whisper."
        )

    transcription = transcriber.transcribe_file(str(input_path))

    # Diarisation
    diarizer_model = root / "models" / "diarizer" / "model"
    try:
        diarizer = Diarizer(str(diarizer_model))
    except NoDiarizationModel:
        diarizer = Diarizer()
    diarised_segments = diarizer.diarize_segments(transcription["segments"])

    # Summarisation
    # Resolve the model path relative to this package so it works regardless of
    # the current working directory.
    _llm_model = root / "models" / "llm" / "mistral-7b-instruct-q4.gguf"
    try:
        summarizer = Summarizer(str(_llm_model))
    except NoSummarizationModel:
        summarizer = Summarizer()
    memo = summarizer.generate_memo(transcription["text"], diarised_segments)

    out_json = json.dumps(memo, indent=2)
    if args.output == "-":
        print(out_json)
    else:
        out_path = Path(args.output)
        out_path.write_text(out_json, encoding="utf-8")
        print(f"Memo written to {out_path}")


if __name__ == "__main__":
    main()
