"""Local Whisper transcription with GPU/CPU fallback.

This module wraps the `faster-whisper` library to provide speech‑to‑text
capabilities using local model weights.  If a CUDA‑enabled GPU is
present, the transcriber will automatically use the GPU for faster
inference.  Otherwise it will fall back to CPU execution.

The `WhisperTranscriber` class exposes two main methods:

* :meth:`transcribe_file` – transcribes a file on disk.
* :meth:`transcribe_bytes` – transcribes in‑memory audio bytes (e.g.
  uploaded via WebSocket).

Both methods return a dictionary with the full text and segment
information.

If the model cannot be loaded (e.g. missing files), an exception
`ModelNotAvailableError` is raised.  You can catch this and fall back
to heuristic transcription or other methods.
"""

from __future__ import annotations

import io
import os
from dataclasses import dataclass
from typing import Dict, List, Optional

try:
    # `faster_whisper` depends on CTranslate2 which will use GPU if available.
    from faster_whisper import WhisperModel  # type: ignore
except ImportError as e:  # pragma: no cover
    WhisperModel = None  # type: ignore


class ModelNotAvailableError(RuntimeError):
    """Raised when the Whisper model cannot be loaded."""


@dataclass
class Segment:
    start: float
    end: float
    text: str


class WhisperTranscriber:
    """Speech‑to‑text transcriber using local Whisper models."""

    def __init__(self, model_path: str, device: Optional[str] = None, compute_type: Optional[str] = None) -> None:
        if WhisperModel is None:
            raise ModelNotAvailableError(
                "`faster-whisper` is not installed. Please install it to use Whisper transcription."
            )
        requested_device = device
        # Determine device and compute type if not specified
        if requested_device is None:
            # Use CUDA if available; fallback to CPU
            device = "cuda" if self._cuda_is_available() else "cpu"
        if compute_type is None:
            # float16 for GPU, int8 for CPU to save memory
            compute_type = "float16" if device == "cuda" else "int8"
        self.model_path = model_path
        allow_downloads = os.getenv("RECAP_ALLOW_MODEL_DOWNLOADS", "").strip().lower() in {"1", "true", "yes", "on"}
        if not allow_downloads and not os.path.isfile(model_path) and not os.path.isdir(model_path):
            raise ModelNotAvailableError(
                f"Whisper model file or directory not found at: {model_path}. "
                "RECAP is local-only and will not download models at runtime. "
                "Set RECAP_ALLOW_MODEL_DOWNLOADS=1 only for the demo branch quickstart."
            )
        # Initialise Whisper from local model files only.
        # CUDA can be present but unusable if the host driver/container CUDA stack is
        # mismatched. In that case, keep ASR available by falling back to CPU.
        try:
            self.model = WhisperModel(model_path, device=device, compute_type=compute_type)
        except Exception as e:
            if requested_device is None and device == "cuda":
                print(
                    f"[WHISPER] CUDA load failed ({type(e).__name__}: {e}); falling back to CPU int8.",
                    flush=True,
                )
                try:
                    self.model = WhisperModel(model_path, device="cpu", compute_type="int8")
                    device = "cpu"
                    compute_type = "int8"
                except Exception as cpu_error:
                    raise ModelNotAvailableError(
                        f"Could not load Whisper model '{model_path}' on CUDA ({e}) or CPU ({cpu_error})"
                    )
            else:
                raise ModelNotAvailableError(f"Could not load Whisper model '{model_path}': {e}")
        self.device = device
        self.compute_type = compute_type

    @staticmethod
    def _cuda_is_available() -> bool:
        try:
            import torch  # type: ignore

            return torch.cuda.is_available()
        except Exception:
            return False

    def transcribe_file(self, filepath: str, **kwargs) -> Dict[str, object]:
        """Transcribe an audio file and return the transcript and segments.

        Parameters
        ----------
        filepath : str
            Path to the audio file (e.g. WAV, MP3, FLAC).  The file must
            be readable by `soundfile` or `ffmpeg` via faster‑whisper.

        Returns
        -------
        dict
            A dictionary with keys ``text`` and ``segments``.  ``segments``
            is a list of dictionaries containing ``start``, ``end`` and
            ``text`` for each utterance.
        """
        segments, info = self.model.transcribe(
            filepath,
            vad_filter=kwargs.get("vad_filter", True),
            beam_size=kwargs.get("beam_size", 5),
            language=kwargs.get("language"),
            best_of=kwargs.get("best_of", 5),
        )
        return self._format_segments(segments, info)

    def transcribe_bytes(self, audio_bytes: bytes, **kwargs) -> Dict[str, object]:
        """Transcribe raw audio bytes.

        The audio data must be in a format supported by the underlying
        decoder (e.g. WAV/PCM/MP3).  The bytes will be loaded into a
        temporary in‑memory buffer for transcription.
        """
        # Write bytes to an in‑memory buffer that faster‑whisper can read.
        audio_file = io.BytesIO(audio_bytes)
        # faster‑whisper accepts file‑like objects.
        # Use a relaxed VAD configuration so short live-recording blobs (1–5 s)
        # are not silently filtered out by overly aggressive silence detection.
        vad_params = kwargs.get("vad_parameters", {
            "threshold": 0.3,            # lower = more sensitive (default 0.5)
            "min_speech_duration_ms": 100,  # accept shorter speech bursts (default 250)
            "min_silence_duration_ms": 500, # merge segments with short pauses (default 2000)
            "speech_pad_ms": 200,           # padding around speech (default 400)
        })
        segments, info = self.model.transcribe(
            audio_file,
            vad_filter=kwargs.get("vad_filter", True),
            vad_parameters=vad_params,
            beam_size=kwargs.get("beam_size", 5),
            language=kwargs.get("language"),
            best_of=kwargs.get("best_of", 5),
        )
        return self._format_segments(segments, info)

    @staticmethod
    def _format_segments(segments_iter, info=None) -> Dict[str, object]:
        """Convert the generator of segments to a structured dict."""
        text_parts: List[str] = []
        segments_list: List[Dict[str, object]] = []
        for seg in segments_iter:
            text_parts.append(seg.text)
            segments_list.append({
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip(),
            })
        full_text = " ".join(text_parts).strip()
        result = {"text": full_text, "segments": segments_list}
        # Add detected language info if available
        if info:
            result["language"] = info.language
            result["language_probability"] = info.language_probability
        return result
