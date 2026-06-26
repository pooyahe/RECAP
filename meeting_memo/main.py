#!/usr/bin/env python3
"""Command‑line entry point for the meeting memo pipeline.

This script ties together the transcription, diarisation and summarisation
steps.  Given an input file it will produce a structured memo as JSON on
stdout or write it to a file.
"""

import argparse
import json
from pathlib import Path

from .transcriber import transcribe_audio
from .diarizer import diarize_transcript
from .summarizer import generate_meeting_memo


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a meeting memo from an audio or transcript file.")
    parser.add_argument("--input", type=str, required=True, help="Path to the audio or transcript file (for this demo, a text file).")
    parser.add_argument("--output", type=str, default="-", help="Path to write the memo JSON.  Use '-' for stdout (default).")
    args = parser.parse_args()

    # Transcription
    transcription = transcribe_audio(args.input)
    transcript_text = transcription.get("text", "")

    # Diarisation
    diarised = diarize_transcript(transcript_text)

    # Summarisation
    memo = generate_meeting_memo(diarised)

    # Output
    out_json = json.dumps(memo, indent=2)
    if args.output == "-":
        print(out_json)
    else:
        out_path = Path(args.output)
        out_path.write_text(out_json, encoding="utf-8")
        print(f"Memo written to {out_path}")


if __name__ == "__main__":
    main()