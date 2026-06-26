"""Transcription utilities.

This module contains a stub implementation of a transcription function.  In
a production system you would replace this with a call to a speech
recognition service (e.g. Whisper, DeepSpeech, Kaldi, etc.).  Because this
environment does not provide access to those services, the function will
instead read a plain text file and return its contents as the "transcript".
"""

from pathlib import Path
from typing import List, Tuple, Dict


def transcribe_audio(audio_path: str) -> Dict[str, str]:
    """Transcribe an audio file into text.

    Parameters
    ----------
    audio_path : str
        Path to the audio recording.  In this demonstration the path should
        point to a plain text file containing the transcript.  The file is
        read and returned verbatim.

    Returns
    -------
    dict
        A dictionary with a single key, ``text``, whose value is the
        contents of the input file.  In a real implementation this would
        contain the actual transcription.
    """
    p = Path(audio_path)
    if not p.exists():
        raise FileNotFoundError(f"Audio/transcript file not found: {audio_path}")

    # For demonstration we assume the file contains plain text
    text = p.read_text(encoding="utf-8")
    return {"text": text}