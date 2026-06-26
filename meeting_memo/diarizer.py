"""Speaker diarisation utilities.

This module provides a simple diarisation function that splits a transcript
into speaker-labelled segments.  Real speaker diarisation systems use
acoustic features and clustering to determine who is speaking when.  Here
we rely on explicit markers in the transcript such as ``SPEAKER 1:`` to
assign dialogue lines to speakers.
"""

import re
from typing import List, Dict


SPEAKER_REGEX = re.compile(r"^(\s*(?:speaker|spk)\s*(\d+))\s*:\s*", re.IGNORECASE)


def diarize_transcript(transcript: str) -> List[Dict[str, str]]:
    """Diarise a transcript into speaker-labelled utterances.

    Parameters
    ----------
    transcript : str
        The transcript text.  Lines starting with ``SPEAKER X:`` or
        ``SPK X:`` (case‑insensitive) will be assigned to speaker X.  Lines
        without a speaker marker will be assigned to speaker ``unknown``.

    Returns
    -------
    list of dict
        A list of dictionaries each with keys ``speaker`` and ``utterance``.
        Each entry corresponds to one line of dialogue.
    """
    lines = transcript.splitlines()
    diarised = []
    current_speaker = "unknown"
    for line in lines:
        line = line.strip()
        if not line:
            continue
        m = SPEAKER_REGEX.match(line)
        if m:
            current_speaker = f"speaker_{m.group(2)}"
            utterance = line[m.end():].strip()
        else:
            # if no explicit marker we keep the last known speaker
            utterance = line
        diarised.append({
            "speaker": current_speaker,
            "utterance": utterance
        })
    return diarised