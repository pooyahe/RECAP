"""Speaker diarisation using local Pyannote models."""

from __future__ import annotations

import io
import os
import re
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

try:
    from pyannote.audio import Pipeline, Model  # type: ignore
    from pyannote.audio.pipelines import SpeakerDiarization  # type: ignore
except ImportError:  # pragma: no cover
    Pipeline = None  # type: ignore
    Model = None  # type: ignore
    SpeakerDiarization = None  # type: ignore

# Local Hugging Face cache paths. RECAP only reads already-present files here;
# it does not contact Hugging Face at runtime.
_HF_CACHE = Path.home() / ".cache" / "huggingface" / "hub"

# Hyperparameters from the official pyannote/speaker-diarization-3.1 config
_PIPELINE_PARAMS = {
    "clustering": {
        "method": "centroid",
        "min_cluster_size": 12,
        "threshold": 0.7045654963945799,
    },
    "segmentation": {
        "min_duration_off": 0.0,
    },
}


def _find_snapshot(model_name: str) -> Optional[str]:
    """Find the latest snapshot directory for a cached HF model."""
    dir_name = f"models--{model_name.replace('/', '--')}"
    model_dir = _HF_CACHE / dir_name / "snapshots"
    if not model_dir.exists():
        return None
    snapshots = sorted(model_dir.iterdir())
    return str(snapshots[0]) if snapshots else None


def _build_local_pipeline() -> object:
    """Build a SpeakerDiarization pipeline from locally cached models.

    This uses only model files that are already present on the machine.
    """
    seg_path = _find_snapshot("pyannote/segmentation-3.0")
    emb_path = _find_snapshot("pyannote/wespeaker-voxceleb-resnet34-LM")

    if not seg_path:
        raise NoDiarizationModel(
            "Segmentation model not found in local cache. "
            "Download pyannote/segmentation-3.0 manually before running RECAP."
        )
    if not emb_path:
        raise NoDiarizationModel(
            "Embedding model not found in local cache. "
            "Download pyannote/wespeaker-voxceleb-resnet34-LM manually before running RECAP."
        )

    seg_model = Model.from_pretrained(seg_path)
    pipeline = SpeakerDiarization(
        segmentation=seg_model,
        embedding=emb_path,
        clustering="AgglomerativeClustering",
        embedding_batch_size=32,
        embedding_exclude_overlap=True,
        segmentation_batch_size=32,
    )
    pipeline.instantiate(_PIPELINE_PARAMS)

    try:
        import torch  # type: ignore
        if torch.cuda.is_available():
            pipeline.to("cuda")
    except Exception:
        pass

    return pipeline


class NoDiarizationModel(RuntimeError):
    """Raised when Pyannote diarisation model is unavailable."""


class Diarizer:
    """Diariser wrapping Pyannote or falling back to heuristics."""

    SPEAKER_REGEX = re.compile(r"^(?:speaker|spk)\s*(\d+)", re.IGNORECASE)

    def __init__(self, model_path: Optional[str] = None) -> None:
        self.model_path = model_path
        self.pipeline = None

        if model_path and Pipeline is not None:
            # Build from local files/cache only. No network or token fallback.
            try:
                self.pipeline = _build_local_pipeline()
                print("[DIARIZER] Loaded pyannote pipeline from local cache", flush=True)
                return
            except Exception as local_err:
                print(f"[DIARIZER] Local cache build failed: {local_err}", flush=True)
            raise NoDiarizationModel(
                "Diarization model is not available locally; using heuristic diarization."
            )

    def diarize_segments(self, segments: List[Dict[str, object]]) -> List[Dict[str, object]]:
        """Fallback diarization when no audio context is provided."""
        return self._heuristic_diarise(segments)

    def diarize_audio_segments(
        self,
        audio_bytes: bytes,
        segments: List[Dict[str, object]],
        audio_format: Optional[str] = None,
    ) -> List[Dict[str, object]]:
        """Align Whisper segments with pyannote speaker turns."""
        if self.pipeline is None:
            return self._heuristic_diarise(segments)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
            # Decode arbitrary upload formats (webm/ogg/mp3/...) into wav for pyannote.
            # Fallback to raw bytes if decoding is unavailable.
            try:
                from pydub import AudioSegment  # type: ignore

                stream = io.BytesIO(audio_bytes)
                if audio_format:
                    decoded = AudioSegment.from_file(stream, format=audio_format)
                else:
                    decoded = AudioSegment.from_file(stream)
                decoded.export(tmp.name, format="wav")
            except Exception:
                tmp.write(audio_bytes)
                tmp.flush()

            raw_output = self.pipeline(tmp.name)

        # pyannote >= 3.3 returns DiarizeOutput; unwrap to Annotation
        if hasattr(raw_output, "speaker_diarization"):
            diarization = raw_output.speaker_diarization
        else:
            diarization = raw_output

        turns: List[Dict[str, object]] = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            turns.append({
                "start": float(turn.start),
                "end": float(turn.end),
                "speaker": str(speaker),
            })

        if not turns:
            return self._heuristic_diarise(segments)

        diarised: List[Dict[str, object]] = []
        last_speaker = "unknown"
        for seg in segments:
            seg_start = float(seg.get("start", 0.0) or 0.0)
            seg_end = float(seg.get("end", seg_start) or seg_start)
            if seg_end < seg_start:
                seg_end = seg_start

            best_speaker = None
            best_overlap = 0.0
            for t in turns:
                ov_start = max(seg_start, float(t["start"]))
                ov_end = min(seg_end, float(t["end"]))
                overlap = max(0.0, ov_end - ov_start)
                if overlap > best_overlap:
                    best_overlap = overlap
                    best_speaker = str(t["speaker"])

            if best_speaker is None:
                seg_center = (seg_start + seg_end) / 2.0
                nearest = min(
                    turns,
                    key=lambda t: abs(seg_center - ((float(t["start"]) + float(t["end"])) / 2.0)),
                )
                best_speaker = str(nearest["speaker"])

            last_speaker = best_speaker or last_speaker
            out = dict(seg)
            out["speaker"] = last_speaker
            diarised.append(out)

        return diarised

    def _heuristic_diarise(self, segments: List[Dict[str, object]]) -> List[Dict[str, object]]:
        diarised: List[Dict[str, object]] = []
        current_speaker = "unknown"
        for seg in segments:
            out = dict(seg)
            text = str(out.get("text", "")).lstrip()
            match = self.SPEAKER_REGEX.match(text)
            if match:
                speaker_id = match.group(1)
                current_speaker = f"speaker_{speaker_id}"
                out["text"] = text[len(match.group(0)) :].lstrip(" :")
            out["speaker"] = current_speaker
            diarised.append(out)
        return diarised
