"""Basic test for the meeting memo pipeline.

This test loads a sample transcript, runs the full pipeline and prints the
resulting memo.  In a real unit testing scenario you would use a test
framework such as pytest and assert on expected results.  Here we simply
run the functions to demonstrate they work without error.
"""

from pathlib import Path
import json

from meeting_memo.transcriber import transcribe_audio
from meeting_memo.diarizer import diarize_transcript
from meeting_memo.summarizer import generate_meeting_memo


def run_test() -> None:
    sample_path = Path(__file__).parent / "sample_transcript.txt"
    transcription = transcribe_audio(str(sample_path))
    diarised = diarize_transcript(transcription["text"])
    memo = generate_meeting_memo(diarised)
    print(json.dumps(memo, indent=2))


if __name__ == "__main__":
    run_test()