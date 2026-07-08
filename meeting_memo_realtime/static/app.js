let mediaRecorder;
let recordedChunks = [];
let recordedBlob;
let meetingId = "";

let activeStreams = [];
let audioContext;
let mixedDestination;

let selectedFile;

let selectedMicDeviceId = "";

let recorderMimeType = "";
const CAPTURE_SYSTEM_PREF_KEY = "meetingmemo.captureSystem";
const TOOL_LANGUAGE_KEY = "meetingmemo.toolLanguage";
const API_KEY_STORAGE_KEY = "meetingmemo.apiKey";

const UI_TEXT = {
  en: {
    htmlLang: "en",
    pageLanguageLabel: "Page language",
    meetingTitle: "Meeting title",
    attendees: "Attendees (optional)",
    transcriptionLanguage: "Transcription language",
    meetingType: "Meeting type",
    microphone: "Microphone / input device",
    recordBothSides: 'For "record both sides", select a virtual mixer output (e.g. Voicemeeter Output).',
    diarization: "Speaker diarization (experimental)",
    timestamps: "Include timestamps",
    captureSystem: "Capture what I hear (tab/system audio)",
    depsHint: "Requires optional deps + an HF token (see README).",
    teamsHint: 'To record both sides reliably in desktop Teams, use a virtual mixer (Voicemeeter/VB-CABLE) and then select that virtual device in the microphone dropdown. If you use Teams in the browser, you can also enable "Capture what I hear" and share the Teams tab with audio.',
    start: "Start Transcribing",
    stop: "Stop Recording",
    consent: "I confirm that all meeting participants have been informed and have consented to recording and transcription.",
    mandatory: "** Mandatory: You must check the consent box before starting transcription.",
    legal: "** Legal notice (Â§ 201 StGB): The user is legally responsible for obtaining participant consent.",
    noTraining: "Audio and text data processed by this app are not used to train AI models.",
    tls: "All data is transmitted using TLS encryption and protected according to current industry standards.",
    micLevel: "Mic level",
    uploadLabel: "Or upload an audio file (fallback)",
    uploadButton: "Transcribe File",
    uploadHint: "Use this if your browser can't access the microphone.",
    transcript: "Transcript",
    transcriptPlaceholder: "Transcript will appear here...",
    memoButton: "Generate Memo",
    advanced: "âš™ Advanced",
    hideAdvanced: "âš™ Hide Advanced",
    detailLevel: "Detail Level",
    customPrompt: "Custom Prompt",
    customPromptPlaceholder: "Enter your custom prompt. Use {transcript} as a placeholder for the meeting transcript.",
    customPromptHint: "Use {transcript} where the transcript should be inserted. The LLM will follow your instructions to generate the memo.",
    memoHeading: "RECAP Memo (Markdown)",
    memoPlaceholder: "Memo will appear here...",
    exportTxt: "Export .txt",
    exportTxtTitle: "Download transcript and memo as a text file",
    screenCaptures: "Screen Captures",
    footerPrivacy: "Local-first portfolio project: audio is processed by the running app server and is not intentionally stored by the application.",
    impressum: "Impressum & Compliance",
    privacy: "DatenschutzerklÃ¤rung",
  },
  de: {
    htmlLang: "de",
    pageLanguageLabel: "Seitensprache",
    meetingTitle: "Meeting-Titel",
    attendees: "Teilnehmende (optional)",
    transcriptionLanguage: "Transkriptionssprache",
    meetingType: "Meeting-Typ",
    microphone: "Mikrofon / EingabegerÃ¤t",
    recordBothSides: 'FÃ¼r "beide Seiten aufnehmen" einen virtuellen Mixer-Ausgang wÃ¤hlen (z. B. Voicemeeter Output).',
    diarization: "Sprechererkennung (experimentell)",
    timestamps: "Zeitstempel einfÃ¼gen",
    captureSystem: "Audio aufnehmen, das ich hÃ¶re (Tab-/Systemaudio)",
    depsHint: "Benutzt optionale AbhÃ¤ngigkeiten + HF-Token (siehe README).",
    teamsHint: "FÃ¼r beide Seiten in Teams Desktop am zuverlÃ¤ssigsten einen virtuellen Mixer (Voicemeeter/VB-CABLE) nutzen und dieses GerÃ¤t im Mikrofon-MenÃ¼ wÃ¤hlen. Bei Teams im Browser kann alternativ Tab-Audio geteilt werden.",
    start: "Transkription starten",
    stop: "Aufnahme stoppen",
    consent: "Ich bestÃ¤tige, dass alle Meeting-Teilnehmenden informiert wurden und der Aufnahme und Transkription zugestimmt haben.",
    mandatory: "** Pflicht: Vor dem Start muss die Zustimmung bestÃ¤tigt werden.",
    legal: "** Rechtlicher Hinweis (Â§ 201 StGB): Die nutzende Person ist fÃ¼r die Zustimmung der Teilnehmenden verantwortlich.",
    noTraining: "Audio- und Textdaten aus dieser App werden nicht zum Training von KI-Modellen verwendet.",
    tls: "Daten werden per TLS verschlÃ¼sselt Ã¼bertragen und nach gÃ¤ngigen Sicherheitsstandards geschÃ¼tzt.",
    micLevel: "Mikrofonpegel",
    uploadLabel: "Oder Audiodatei hochladen (Fallback)",
    uploadButton: "Datei transkribieren",
    uploadHint: "Nutzen, wenn der Browser keinen Mikrofonzugriff hat.",
    transcript: "Transkript",
    transcriptPlaceholder: "Transkript erscheint hier...",
    memoButton: "Memo erstellen",
    advanced: "âš™ Erweitert",
    hideAdvanced: "âš™ Erweitert ausblenden",
    detailLevel: "Detailgrad",
    customPrompt: "Eigener Prompt",
    customPromptPlaceholder: "Eigenen Prompt eingeben. {transcript} als Platzhalter fÃ¼r das Meeting-Transkript verwenden.",
    customPromptHint: "{transcript} dort verwenden, wo das Transkript eingefÃ¼gt werden soll. Das LLM folgt diesen Anweisungen fÃ¼r das Memo.",
    memoHeading: "RECAP Memo (Markdown)",
    memoPlaceholder: "Memo erscheint hier...",
    exportTxt: ".txt exportieren",
    exportTxtTitle: "Transkript und Memo als Textdatei herunterladen",
    screenCaptures: "Bildschirm-SchnappschÃ¼sse",
    footerPrivacy: "Lokales Portfolio-Projekt: Audio wird vom laufenden App-Server verarbeitet und von der Anwendung nicht absichtlich gespeichert.",
    impressum: "Impressum & Compliance",
    privacy: "DatenschutzerklÃ¤rung",
  },
};

// --- Smart Screenshot Capture ---
let screenshotTimer = null;
let screenshotStream = null;
let screenshotVideo = null;
let capturedScreenshots = [];
let lastScreenshotFingerprint = "";
let screenshotStableCount = 0;
const SC_INTERVAL_MS = 3000;
const SC_GRID = 8;
const SC_EDGE_THRESHOLD = 40;
const SC_EDGE_MIN_RATIO = 0.03;
const SC_FACE_SKIN_MAX_RATIO = 0.35;

let liveTranscribeTimer = null;
let liveTranscribeInFlight = false;
let lastTranscribedBlobSize = 0;
let micLevelAnimId = null;
let lastDetectedLanguage = "";

// --- Incremental ("sliding window") transcription state ---
// Instead of re-transcribing the whole growing recording every tick (which is
// O(n^2) and makes long meetings lag badly and take minutes to finish), we keep
// only the *uncommitted* audio tail in memory, transcribe just that small
// window each tick, commit completed segments to the transcript, and drop their
// audio. This keeps per-tick cost roughly constant regardless of meeting length.
let pcmAudioContext;
let pcmSourceNode;
let pcmWorkletNode; // preferred: AudioWorkletNode (off the main thread)
let pcmScriptNode; // fallback: ScriptProcessorNode (older browsers)
let pcmSilenceGain;
let pcmChunks = []; // Float32 mono samples not yet committed to the transcript
let pcmSampleCount = 0; // number of uncommitted samples held in pcmChunks
let pcmSampleRate = 16000;

let committedSegments = []; // finalized segments {start,end,text,speaker?} (absolute time)
let committedSeconds = 0; // absolute time (s) at the start of the uncommitted buffer
let provisionalText = ""; // latest, not-yet-committed text shown live

const LIVE_TICK_MS = 1500; // how often to transcribe the pending window
const LIVE_MIN_WINDOW_S = 1.0; // skip ticks with too little new audio
const LIVE_MAX_WINDOW_S = 24; // force a commit to bound per-tick cost during long monologues
const LIVE_TARGET_SR = 16000; // Whisper operates at 16 kHz; capture there directly
const LIVE_STABLE_TAIL_S = 1.0; // commit a segment once enough newer audio follows it

const els = {
  startBtn: document.getElementById("startBtn"),
  stopBtn: document.getElementById("stopBtn"),
  uploadBtn: document.getElementById("uploadBtn"),
  memoBtn: document.getElementById("memoBtn"),
  title: document.getElementById("title"),
  attendees: document.getElementById("attendees"),
  player: document.getElementById("player"),
  status: document.getElementById("status"),
  transcript: document.getElementById("transcript"),
  memo: document.getElementById("memo"),
  diarize: document.getElementById("diarize"),
  timestamps: document.getElementById("timestamps"),
  captureSystem: document.getElementById("captureSystem"),
  fileInput: document.getElementById("fileInput"),
  micSelect: document.getElementById("micSelect"),
  languageSelect: document.getElementById("languageSelect"),
  meetingTypeSelect: document.getElementById("meetingTypeSelect"),
  liveBadge: document.getElementById("liveBadge"),
  micMeter: document.getElementById("micMeter"),
  consentConfirmed: document.getElementById("consentConfirmed"),
  advancedToggle: document.getElementById("advancedToggle"),
  advancedOptions: document.getElementById("advancedOptions"),
  detailLevel: document.getElementById("detailLevel"),
  customPrompt: document.getElementById("customPrompt"),
  customPromptRow: document.getElementById("customPromptRow"),
  toolLanguageEn: document.getElementById("toolLanguageEn"),
  toolLanguageDe: document.getElementById("toolLanguageDe"),
};

function currentToolLanguage() {
  const value = localStorage.getItem(TOOL_LANGUAGE_KEY) || "en";
  return UI_TEXT[value] ? value : "en";
}

function setElementText(selector, text) {
  const el = document.querySelector(selector);
  if (el) el.textContent = text;
}

function setLabelTextForControl(controlId, text) {
  const control = document.getElementById(controlId);
  const label = control ? control.closest("label") : null;
  if (!label) return;
  for (const node of label.childNodes) {
    if (node.nodeType === Node.TEXT_NODE && node.textContent.trim()) {
      node.textContent = `\n            ${text}\n            `;
      return;
    }
  }
}

function applyToolLanguage(lang) {
  const t = UI_TEXT[lang] || UI_TEXT.en;
  document.documentElement.lang = t.htmlLang;
  const languageButtons = document.querySelectorAll("[data-tool-language]");
  languageButtons.forEach((button) => {
    const active = button.dataset.toolLanguage === lang;
    button.setAttribute("aria-pressed", active ? "true" : "false");
    button.title = t.pageLanguageLabel;
  });

  setLabelTextForControl("title", t.meetingTitle);
  setLabelTextForControl("attendees", t.attendees);
  setLabelTextForControl("languageSelect", t.transcriptionLanguage);
  setLabelTextForControl("meetingTypeSelect", t.meetingType);
  setLabelTextForControl("micSelect", t.microphone);
  setLabelTextForControl("fileInput", t.uploadLabel);
  setLabelTextForControl("detailLevel", t.detailLevel);
  setLabelTextForControl("customPrompt", t.customPrompt);

  const hints = document.querySelectorAll(".hint");
  if (hints[0]) hints[0].textContent = t.recordBothSides;
  if (hints[1]) hints[1].textContent = t.depsHint;
  if (hints[2]) hints[2].textContent = t.teamsHint;
  if (hints[3]) hints[3].textContent = t.uploadHint;
  if (hints[4]) hints[4].textContent = t.customPromptHint;

  const checkboxLabels = document.querySelectorAll("label.checkbox");
  if (checkboxLabels[0]) checkboxLabels[0].lastChild.textContent = ` ${t.diarization}`;
  if (checkboxLabels[1]) checkboxLabels[1].lastChild.textContent = ` ${t.timestamps}`;
  if (checkboxLabels[2]) checkboxLabels[2].lastChild.textContent = ` ${t.captureSystem}`;
  const consentSpan = document.querySelector("#consentConfirmed + span");
  if (consentSpan) consentSpan.textContent = t.consent;

  if (els.startBtn) els.startBtn.textContent = t.start;
  if (els.stopBtn) els.stopBtn.textContent = t.stop;
  if (els.uploadBtn) els.uploadBtn.textContent = t.uploadButton;
  if (els.memoBtn) els.memoBtn.textContent = t.memoButton;
  if (els.advancedToggle) els.advancedToggle.textContent = t.advanced;

  const notices = document.querySelectorAll(".notice-box p");
  if (notices[0]) notices[0].textContent = t.mandatory;
  if (notices[1]) notices[1].textContent = t.legal;
  if (notices[2]) notices[2].textContent = t.noTraining;
  if (notices[3]) notices[3].textContent = t.tls;

  const micLabel = document.querySelector("#micLevelRow label");
  if (micLabel) micLabel.textContent = t.micLevel;
  const transcriptHeading = document.querySelector(".grid .card:nth-child(1) h2");
  if (transcriptHeading) transcriptHeading.firstChild.textContent = `${t.transcript} `;
  if (els.transcript) els.transcript.placeholder = t.transcriptPlaceholder;
  if (els.customPrompt) els.customPrompt.placeholder = t.customPromptPlaceholder;
  setElementText(".grid .card:nth-child(2) h2", t.memoHeading);
  if (els.memo) els.memo.placeholder = t.memoPlaceholder;
  const exportTxtBtn = document.getElementById("exportTxtBtn");
  if (exportTxtBtn) {
    exportTxtBtn.textContent = t.exportTxt;
    exportTxtBtn.title = t.exportTxtTitle;
  }
  const screenHeading = document.querySelector("#screenshotSection h2");
  const count = document.getElementById("screenshotCount");
  if (screenHeading && count) {
    screenHeading.firstChild.textContent = `${t.screenCaptures} `;
  }
  const footerParagraphs = document.querySelectorAll("footer.footer p");
  if (footerParagraphs[0]) footerParagraphs[0].textContent = t.footerPrivacy;
  const footerLinks = document.querySelectorAll("footer.footer a");
  if (footerLinks[0]) {
    footerLinks[0].textContent = t.impressum;
    footerLinks[0].href = `/impressum?lang=${lang}`;
  }
  if (footerLinks[1]) {
    footerLinks[1].textContent = t.privacy;
    footerLinks[1].href = `/datenschutz?lang=${lang}`;
  }
}

function stopActiveStreams() {
  for (const s of activeStreams) {
    try {
      s.getTracks().forEach((t) => t.stop());
    } catch {
      // ignore
    }
  }
  activeStreams = [];

  try {
    if (audioContext) audioContext.close();
  } catch {
    // ignore
  }
  try {
    stopPcmCapture();
  } catch {
    // ignore
  }
  audioContext = undefined;
  mixedDestination = undefined;
}

function setStatus(msg) {
  els.status.textContent = msg;
}

function getStoredApiKey() {
  return localStorage.getItem(API_KEY_STORAGE_KEY) || "";
}

function setStoredApiKey(value) {
  const trimmed = (value || "").trim();
  if (trimmed) {
    localStorage.setItem(API_KEY_STORAGE_KEY, trimmed);
  } else {
    localStorage.removeItem(API_KEY_STORAGE_KEY);
  }
}

async function authenticatedFetch(url, options = {}, retry = true) {
  const headers = new Headers(options.headers || {});
  const apiKey = getStoredApiKey();
  if (apiKey) headers.set("X-RECAP-API-Key", apiKey);
  const response = await fetch(url, { ...options, headers });
  if (response.status === 401 && retry) {
    const entered = prompt("Enter the RECAP access key for this server:");
    if (entered === null) return response;
    setStoredApiKey(entered);
    return authenticatedFetch(url, options, false);
  }
  return response;
}

function syncStartButtonState() {
  const recordingActive = !!(mediaRecorder && mediaRecorder.state !== "inactive");
  const consentGiven = !!(els.consentConfirmed && els.consentConfirmed.checked);
  if (els.startBtn) {
    els.startBtn.disabled = recordingActive || !consentGiven;
  }
  const mandatoryBox = document.getElementById("mandatoryNotice");
  if (mandatoryBox) {
    mandatoryBox.classList.toggle("consent-ok", consentGiven);
  }
}

function startMicMeter(stream) {
  // Show mic level meter using AnalyserNode so user can confirm mic is working.
  const meterRow = document.getElementById("micLevelRow");
  if (!els.micMeter || !stream) return;
  if (meterRow) meterRow.style.display = "";

  const actx = new (window.AudioContext || window.webkitAudioContext)();
  const src = actx.createMediaStreamSource(stream);
  const analyser = actx.createAnalyser();
  analyser.fftSize = 256;
  src.connect(analyser);
  const buf = new Uint8Array(analyser.frequencyBinCount);
  const canvas = els.micMeter;
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;

  function draw() {
    micLevelAnimId = requestAnimationFrame(draw);
    analyser.getByteFrequencyData(buf);
    let sum = 0;
    for (let i = 0; i < buf.length; i++) sum += buf[i];
    const avg = sum / buf.length;
    const frac = Math.min(avg / 90, 1); // 0..1
    ctx.clearRect(0, 0, W, H);
    // Background track
    ctx.fillStyle = "rgba(255,255,255,0.06)";
    ctx.fillRect(0, 0, W, H);
    // Level bar
    const grad = ctx.createLinearGradient(0, 0, W, 0);
    grad.addColorStop(0, "#4caf50");
    grad.addColorStop(0.6, "#8bc34a");
    grad.addColorStop(0.85, "#ffc107");
    grad.addColorStop(1, "#f44336");
    ctx.fillStyle = grad;
    ctx.fillRect(2, 2, Math.max(0, frac * (W - 4)), H - 4);
  }
  draw();

  // Store cleanup fn on the canvas so stopMicMeter can close the AudioContext
  canvas._meterActx = actx;
}

function stopMicMeter() {
  if (micLevelAnimId) { cancelAnimationFrame(micLevelAnimId); micLevelAnimId = null; }
  const meterRow = document.getElementById("micLevelRow");
  if (meterRow) meterRow.style.display = "none";
  if (els.micMeter) {
    const ctx = els.micMeter.getContext("2d");
    ctx.clearRect(0, 0, els.micMeter.width, els.micMeter.height);
    if (els.micMeter._meterActx) {
      try { els.micMeter._meterActx.close(); } catch {}
      els.micMeter._meterActx = null;
    }
  }
}

function purgeCapturedAudioData() {
  recordedBlob = undefined;
  recordedChunks = [];
  resetStreamingState();
  clearCapturedScreenshots();

  if (els.player) {
    try {
      const currentSrc = els.player.getAttribute("src") || "";
      if (currentSrc.startsWith("blob:")) {
        URL.revokeObjectURL(currentSrc);
      }
    } catch {
      // ignore
    }
    els.player.removeAttribute("src");
    try { els.player.load(); } catch {}
  }
}

function resetStreamingState() {
  pcmChunks = [];
  pcmSampleCount = 0;
  committedSegments = [];
  committedSeconds = 0;
  provisionalText = "";
  lastTranscribedBlobSize = 0;
}

function mergeFloat32Chunks(chunks, totalLength) {
  const merged = new Float32Array(totalLength);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.length;
  }
  return merged;
}

function encodeMonoWav(floatSamples, sampleRate) {
  const bytesPerSample = 2;
  const blockAlign = bytesPerSample;
  const buffer = new ArrayBuffer(44 + floatSamples.length * bytesPerSample);
  const view = new DataView(buffer);

  function writeString(offset, value) {
    for (let index = 0; index < value.length; index += 1) {
      view.setUint8(offset + index, value.charCodeAt(index));
    }
  }

  writeString(0, "RIFF");
  view.setUint32(4, 36 + floatSamples.length * bytesPerSample, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * blockAlign, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, floatSamples.length * bytesPerSample, true);

  let offset = 44;
  for (let index = 0; index < floatSamples.length; index += 1) {
    const sample = Math.max(-1, Math.min(1, floatSamples[index]));
    view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
    offset += 2;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

function buildUncommittedWavBlob() {
  if (pcmSampleCount <= 0 || pcmChunks.length === 0) return null;
  const merged = mergeFloat32Chunks(pcmChunks, pcmSampleCount);
  return encodeMonoWav(merged, pcmSampleRate || LIVE_TARGET_SR);
}

// Drop `cutSeconds` of audio from the front of the uncommitted buffer once the
// corresponding text has been committed. This is what keeps memory and per-tick
// transcription cost bounded for arbitrarily long meetings.
function trimUncommittedBuffer(cutSeconds) {
  const sr = pcmSampleRate || LIVE_TARGET_SR;
  const cutSamples = Math.max(0, Math.min(pcmSampleCount, Math.round(cutSeconds * sr)));
  if (cutSamples <= 0) return;
  if (cutSamples >= pcmSampleCount) {
    pcmChunks = [];
    pcmSampleCount = 0;
    return;
  }
  const merged = mergeFloat32Chunks(pcmChunks, pcmSampleCount);
  const remaining = merged.slice(cutSamples);
  pcmChunks = [remaining];
  pcmSampleCount = remaining.length;
}

async function startPcmCapture(stream) {
  resetStreamingState();

  // Prefer a 16 kHz context so the data is already at Whisper's rate: no
  // resampling and ~3x smaller uploads than the previous 48 kHz path. If the
  // browser ignores the hint, pcmSampleRate reflects the actual rate and the
  // WAV header stays correct (Whisper resamples server-side anyway).
  try {
    pcmAudioContext = new (window.AudioContext || window.webkitAudioContext)({
      sampleRate: LIVE_TARGET_SR,
    });
  } catch {
    pcmAudioContext = new (window.AudioContext || window.webkitAudioContext)();
  }
  pcmSampleRate = pcmAudioContext.sampleRate || LIVE_TARGET_SR;
  pcmSourceNode = pcmAudioContext.createMediaStreamSource(stream);
  pcmSilenceGain = pcmAudioContext.createGain();
  pcmSilenceGain.gain.value = 0;

  const onSamples = (mono) => {
    if (!mono || mono.length === 0) return;
    pcmChunks.push(mono);
    pcmSampleCount += mono.length;
  };

  let usedWorklet = false;
  if (pcmAudioContext.audioWorklet) {
    try {
      await pcmAudioContext.audioWorklet.addModule("/static/pcm-worklet.js?v=1");
      pcmWorkletNode = new AudioWorkletNode(pcmAudioContext, "pcm-recorder", {
        numberOfInputs: 1,
        numberOfOutputs: 1,
        outputChannelCount: [1],
      });
      pcmWorkletNode.port.onmessage = (e) => onSamples(e.data);
      pcmSourceNode.connect(pcmWorkletNode);
      pcmWorkletNode.connect(pcmSilenceGain);
      usedWorklet = true;
    } catch (err) {
      console.warn("AudioWorklet unavailable; falling back to ScriptProcessor.", err);
    }
  }

  if (!usedWorklet) {
    // Deprecated, runs on the main thread, but kept as a fallback for browsers
    // without AudioWorklet support.
    pcmScriptNode = pcmAudioContext.createScriptProcessor(4096, 1, 1);
    pcmScriptNode.onaudioprocess = (event) => {
      const input = event.inputBuffer;
      const channelCount = input.numberOfChannels || 1;
      const frameCount = input.length;
      const mono = new Float32Array(frameCount);
      for (let channel = 0; channel < channelCount; channel += 1) {
        const data = input.getChannelData(channel);
        for (let frame = 0; frame < frameCount; frame += 1) {
          mono[frame] += data[frame] || 0;
        }
      }
      if (channelCount > 1) {
        for (let frame = 0; frame < frameCount; frame += 1) mono[frame] /= channelCount;
      }
      onSamples(mono);
    };
    pcmSourceNode.connect(pcmScriptNode);
    pcmScriptNode.connect(pcmSilenceGain);
  }

  pcmSilenceGain.connect(pcmAudioContext.destination);
}

function stopPcmCapture() {
  if (pcmWorkletNode) {
    try { pcmWorkletNode.port.onmessage = null; } catch {}
    try { pcmWorkletNode.disconnect(); } catch {}
  }
  if (pcmScriptNode) {
    try { pcmScriptNode.disconnect(); } catch {}
    pcmScriptNode.onaudioprocess = null;
  }
  if (pcmSourceNode) {
    try { pcmSourceNode.disconnect(); } catch {}
  }
  if (pcmSilenceGain) {
    try { pcmSilenceGain.disconnect(); } catch {}
  }
  if (pcmAudioContext) {
    try { pcmAudioContext.close(); } catch {}
  }
  pcmWorkletNode = undefined;
  pcmScriptNode = undefined;
  pcmSourceNode = undefined;
  pcmSilenceGain = undefined;
  pcmAudioContext = undefined;
}

async function sendTranscribeRequest(source, { incremental = false } = {}) {
  const fd = new FormData();
  if (source instanceof File) {
    fd.append("audio", source, source.name || "audio");
  } else {
    const mt = (source && source.type) || recorderMimeType || "audio/webm";
    const ext = /ogg/i.test(mt) ? "ogg" : /wav/i.test(mt) ? "wav" : "webm";
    fd.append("audio", source, `meeting.${ext}`);
  }

  fd.append("title", els.title.value || "Team Meeting");

  if (els.languageSelect && els.languageSelect.value) {
    fd.append("language", els.languageSelect.value);
  }
  if (els.meetingTypeSelect && els.meetingTypeSelect.value) {
    fd.append("meetingType", els.meetingTypeSelect.value);
  }

  // Send diarize on every call â€” pipeline is pre-loaded and GPU-accelerated
  if (els.diarize && els.diarize.checked) fd.append("diarize", "1");
  if (els.timestamps && els.timestamps.checked) fd.append("includeTimestamps", "1");
  fd.append("mergeTurns", "1");
  fd.append("turnGapSeconds", "1.0");

  const resp = await authenticatedFetch("/api/transcribe", { method: "POST", body: fd });
  const data = await safeReadJson(resp);
  if (!resp.ok) {
    const message =
      (data && (data.message || data.detail)) ||
      resp.statusText ||
      "Request failed";
    throw new Error(message);
  }
  if (!data) {
    throw new Error("Empty or invalid JSON from /api/transcribe");
  }

  meetingId = data.meetingId || meetingId;
  const includeTimestamps = !!(els.timestamps && els.timestamps.checked);
  const includeSpeakers = !!(els.diarize && els.diarize.checked);
  const renderedFromSegments = buildTranscriptFromSegments(
    data.segments,
    includeTimestamps,
    includeSpeakers
  );
  const newText = renderedFromSegments || data.transcript || data.raw_transcript || "";

  if (incremental) {
    // For live ticks: only update if we got more text than what's already shown.
    // The full accumulated blob is re-transcribed each time, so the new text
    // should always grow. Never replace a longer existing transcript with an
    // empty/shorter result (e.g. from a transient VAD miss).
    if (newText.length > (els.transcript.value || "").length) {
      els.transcript.value = newText;
      els.transcript.scrollTop = els.transcript.scrollHeight;
    }
  } else {
    els.transcript.value = newText;
    // Auto-scroll to the bottom so new text is always visible.
    els.transcript.scrollTop = els.transcript.scrollHeight;
  }
  els.memoBtn.disabled = !newText.trim();
  enableExportButton();

  if (!incremental) {
    if (!newText.trim()) {
      setStatus(
        "No speech detected. Check that your microphone is working and not muted, then try again."
      );
    } else if (data.diarization && data.diarization.requested && !data.diarization.used) {
      setStatus(
        `Transcribed, but diarization was not available: ${data.diarization.error || "unknown error"}`
      );
    } else {
      const tsEnabled = includeTimestamps ? "timestamps on" : "timestamps off";
      const spkEnabled = includeSpeakers ? "speaker labels on" : "speaker labels off";
      const segCount = Array.isArray(data.segments) ? data.segments.length : 0;
      setStatus(`Done. Language: ${data.language || "?"} Â· ${segCount} segment${segCount !== 1 ? "s" : ""} (${tsEnabled}, ${spkEnabled}).`);
    }
  } else if (newText.trim()) {
    const segCount = Array.isArray(data.segments) ? data.segments.length : 0;
    setStatus(`â— Live Â· ${segCount} segment${segCount !== 1 ? "s" : ""} transcribed so far...`);
  } else {
    const kb = Math.round(source instanceof Blob ? source.size / 1024 : 0);
    setStatus(`â— Live Â· ${kb} KB recorded â€” listening for speech...`);
  }

  return data;
}

async function transcribeWindowBlob(blob) {
  // Transcribe ONLY the pending audio window. No diarization here â€” speaker
  // labels are added once at the end via /api/diarize, which avoids running the
  // expensive pyannote pipeline over the whole growing buffer on every tick.
  const fd = new FormData();
  fd.append("audio", blob, "window.wav");
  if (els.languageSelect && els.languageSelect.value) {
    fd.append("language", els.languageSelect.value);
  }
  const resp = await authenticatedFetch("/api/transcribe", { method: "POST", body: fd });
  const data = await safeReadJson(resp);
  if (!resp.ok) {
    throw new Error((data && (data.detail || data.message)) || resp.statusText || "Transcription failed");
  }
  return data || {};
}

function renderStreamingTranscript() {
  const includeTimestamps = !!(els.timestamps && els.timestamps.checked);
  const includeSpeakers =
    !!(els.diarize && els.diarize.checked) && committedSegments.some((s) => s.speaker);
  const committedText = buildTranscriptFromSegments(
    committedSegments,
    includeTimestamps,
    includeSpeakers
  );
  const parts = [];
  if (committedText) parts.push(committedText);
  if (provisionalText) parts.push(provisionalText);
  const text = parts.join("\n");
  els.transcript.value = text;
  els.transcript.scrollTop = els.transcript.scrollHeight;
  els.memoBtn.disabled = !text.trim();
  return text;
}

async function liveTranscribeTick(opts = {}) {
  const { finalFlush = false } = opts;
  if (liveTranscribeInFlight && !finalFlush) return;
  if (pcmSampleCount <= 0) return;

  const sr = pcmSampleRate || LIVE_TARGET_SR;
  const windowSeconds = pcmSampleCount / sr;
  if (!finalFlush && windowSeconds < LIVE_MIN_WINDOW_S) return;

  const blob = buildUncommittedWavBlob();
  if (!blob || blob.size === 0) return;

  liveTranscribeInFlight = true;
  try {
    const data = await transcribeWindowBlob(blob);
    if (data.language) lastDetectedLanguage = data.language;
    const segs = Array.isArray(data.segments) ? data.segments : [];
    const forceCommitAll = finalFlush || windowSeconds >= LIVE_MAX_WINDOW_S;

    if (segs.length === 0) {
      // No speech recognised yet. If we're flushing or the window is already
      // large (a long silence), drop it so cost/memory stay bounded.
      if (forceCommitAll) {
        trimUncommittedBuffer(windowSeconds);
        committedSeconds += windowSeconds;
        provisionalText = "";
      }
      renderStreamingTranscript();
      return;
    }

    // Commit completed segments; keep the last one provisional unless we're
    // force-committing, since it may still be mid-utterance.
    let commitCount;
    let cutSeconds;
    if (forceCommitAll) {
      commitCount = segs.length;
      cutSeconds = windowSeconds;
    } else if (segs.length >= 2) {
      commitCount = segs.length - 1;
      cutSeconds = Number(segs[commitCount - 1].end) || 0;
    } else if (segs.length === 1) {
      const onlyEnd = Number(segs[0].end) || 0;
      if (onlyEnd > 0 && windowSeconds - onlyEnd >= LIVE_STABLE_TAIL_S) {
        commitCount = 1;
        cutSeconds = onlyEnd;
      } else {
        commitCount = 0;
        cutSeconds = 0;
      }
    } else {
      commitCount = 0;
      cutSeconds = 0;
    }

    for (let i = 0; i < commitCount; i += 1) {
      const s = segs[i];
      const text = s && typeof s.text === "string" ? s.text.trim() : "";
      if (!text) continue;
      committedSegments.push({
        start: (Number(s.start) || 0) + committedSeconds,
        end: (Number(s.end) || 0) + committedSeconds,
        text,
      });
    }

    provisionalText = segs
      .slice(commitCount)
      .map((s) => (s && typeof s.text === "string" ? s.text.trim() : ""))
      .filter(Boolean)
      .join(" ");

    if (cutSeconds > 0) {
      trimUncommittedBuffer(cutSeconds);
      committedSeconds += cutSeconds;
    }
    if (forceCommitAll) provisionalText = "";

    renderStreamingTranscript();

    const liveCount = committedSegments.length + (provisionalText ? 1 : 0);
    if (!finalFlush) {
      setStatus(`â— Live Â· ${liveCount} segment${liveCount !== 1 ? "s" : ""} transcribed...`);
    }
  } catch (err) {
    // Transient failure â€” keep recording; the final flush will retry the tail.
    if (finalFlush) throw err;
  } finally {
    liveTranscribeInFlight = false;
  }
}

async function diarizeFinalSegments(fullBlob) {
  // One-shot speaker diarization over the full recording, aligned to the
  // already-streamed segments (no re-transcription needed).
  const mt = (fullBlob && fullBlob.type) || recorderMimeType || "audio/webm";
  const ext = /ogg/i.test(mt) ? "ogg" : /wav/i.test(mt) ? "wav" : "webm";
  const fd = new FormData();
  fd.append("audio", fullBlob, `meeting.${ext}`);
  fd.append(
    "segments",
    JSON.stringify(committedSegments.map((s) => ({ start: s.start, end: s.end, text: s.text })))
  );
  const resp = await authenticatedFetch("/api/diarize", { method: "POST", body: fd });
  const data = await safeReadJson(resp);
  if (!resp.ok) {
    throw new Error((data && (data.detail || data.message)) || "Diarization failed");
  }
  if (data && Array.isArray(data.segments)) {
    committedSegments = data.segments.map((s) => ({
      start: Number(s.start) || 0,
      end: Number(s.end) || 0,
      text: (s.text || "").trim(),
      speaker: s.speaker || undefined,
    }));
  }
}

function formatSecondsForUi(seconds) {
  const s = Number.isFinite(Number(seconds)) ? Math.max(0, Math.round(Number(seconds))) : 0;
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function buildTranscriptFromSegments(segments, includeTimestamps, includeSpeakers) {
  if (!Array.isArray(segments) || segments.length === 0) return "";
  return segments
    .map((seg) => {
      const parts = [];
      if (includeTimestamps) {
        parts.push(`[${formatSecondsForUi(seg.start)} - ${formatSecondsForUi(seg.end)}]`);
      }
      if (includeSpeakers && seg.speaker) {
        parts.push(`${seg.speaker}:`);
      }
      const text = seg && typeof seg.text === "string" ? seg.text.trim() : "";
      if (text) parts.push(text);
      return parts.join(" ").trim();
    })
    .filter(Boolean)
    .join("\n");
}

function isFileOrigin() {
  return window.location && window.location.protocol === "file:";
}

function buildAbsoluteUrl(path) {
  try {
    return new URL(path, window.location.href).toString();
  } catch {
    return String(path);
  }
}

async function safeReadJson(resp) {
  try {
    return await resp.json();
  } catch {
    return null;
  }
}

function formatFetchFailureMessage(err, url) {
  const msg = err && err.message ? err.message : String(err);
  if (isFileOrigin()) {
    return (
      "Could not reach the backend because this page is opened via file://. " +
      "Start the server and open http://127.0.0.1:8000/ (or http://localhost:8000/) instead. " +
      `(${msg})`
    );
  }
  return (
    `Could not reach the backend at ${url}. ` +
    "Is the FastAPI server running (uvicorn) and is this page opened from that same server? " +
    `(${msg})`
  );
}

async function checkBackendReachable() {
  if (isFileOrigin()) return false;
  try {
    const resp = await fetch("/api/health", { cache: "no-store" });
    return resp.ok;
  } catch {
    return false;
  }
}

function isProbablyVsCodeSimpleBrowser() {
  const ua = navigator.userAgent || "";
  return /VSCode|Code\/|Electron/i.test(ua);
}

function pickMediaRecorderOptions() {
  // Prefer webm/opus, but fall back if not supported.
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/ogg",
  ];
  if (typeof MediaRecorder === "undefined") return undefined;
  for (const mt of candidates) {
    try {
      if (MediaRecorder.isTypeSupported(mt)) return { mimeType: mt };
    } catch {
      // ignore
    }
  }
  return {};
}

async function refreshAudioInputs() {
  if (!els.micSelect) return;

  if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
    els.micSelect.innerHTML = "";
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = "(device selection not supported)";
    els.micSelect.appendChild(opt);
    return;
  }

  const devices = await navigator.mediaDevices.enumerateDevices();
  const inputs = devices.filter((d) => d.kind === "audioinput");

  const prev = els.micSelect.value;
  els.micSelect.innerHTML = "";

  const anyOpt = document.createElement("option");
  anyOpt.value = "";
  anyOpt.textContent = "Default microphone";
  els.micSelect.appendChild(anyOpt);

  for (const d of inputs) {
    const opt = document.createElement("option");
    opt.value = d.deviceId;
    opt.textContent = d.label || `Microphone (${d.deviceId.slice(0, 6)}â€¦)`;
    els.micSelect.appendChild(opt);
  }

  // Keep selection if still present.
  const stillThere = Array.from(els.micSelect.options).some((o) => o.value === prev);
  els.micSelect.value = stillThere ? prev : "";
  selectedMicDeviceId = els.micSelect.value;
}

async function loadMeetingTypes() {
  if (!els.meetingTypeSelect) return;
  
  try {
    const resp = await fetch("/api/meeting-types", { cache: "no-store" });
    if (!resp.ok) {
      els.meetingTypeSelect.innerHTML = '<option value="">General Meeting</option>';
      return;
    }
    
    const data = await resp.json();
    const types = data.meeting_types || [];
    
    // Get current UI language selection to show appropriate names
    const currentLang = currentToolLanguage();
    const isGerman = currentLang === "de";
    
    els.meetingTypeSelect.innerHTML = "";
    
    for (const type of types) {
      const opt = document.createElement("option");
      opt.value = type.id || type.value || "";
      opt.textContent = (isGerman ? type.name_de : type.name_en) || type.label || type.name || opt.value;
      els.meetingTypeSelect.appendChild(opt);
    }
    
    // Set default to general
    els.meetingTypeSelect.value = "general";
  } catch (e) {
    console.error("Failed to load meeting types:", e);
    els.meetingTypeSelect.innerHTML = '<option value="general">General Meeting</option>';
  }
}

function updateMeetingTypeNames() {
  // Update meeting type dropdown based on selected UI language
  if (!els.meetingTypeSelect) return;
  const currentValue = els.meetingTypeSelect.value;
  
  // Re-fetch and update labels (we could cache this too)
  loadMeetingTypes().then(() => {
    if (currentValue) {
      els.meetingTypeSelect.value = currentValue;
    }
  });
}

async function startRecording() {
  if (els.consentConfirmed && !els.consentConfirmed.checked) {
    syncStartButtonState();
    setStatus("Bitte bestÃ¤tigen Sie vor dem Start, dass die Zustimmung aller GesprÃ¤chsteilnehmer vorliegt.");
    return;
  }

  recordedChunks = [];
  recordedBlob = undefined;
  resetStreamingState();
  meetingId = "";
  selectedFile = undefined;
  liveTranscribeInFlight = false;
  lastTranscribedBlobSize = 0;
  if (liveTranscribeTimer) {
    clearInterval(liveTranscribeTimer);
    liveTranscribeTimer = null;
  }
  stopActiveStreams();

  if (!window.isSecureContext) {
    setStatus("Recording requires a secure context. Use http://localhost or https.");
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    setStatus("This browser does not support microphone recording. Use the file upload fallback.");
    return;
  }
  if (typeof MediaRecorder === "undefined") {
    setStatus("MediaRecorder is not available in this browser. Use the file upload fallback.");
    return;
  }
  if (isProbablyVsCodeSimpleBrowser()) {
    setStatus("VS Code Simple Browser usually cannot access the microphone. Open the app in Edge/Chrome, or use file upload.");
  }

  let micStream;
  let displayStream;
  try {
    const deviceId = els.micSelect ? els.micSelect.value : "";
    selectedMicDeviceId = deviceId;
    const constraints = deviceId
      ? { audio: { deviceId: { exact: deviceId } } }
      : { audio: true };
    micStream = await navigator.mediaDevices.getUserMedia(constraints);
    activeStreams.push(micStream);

    // After permission is granted, device labels become available.
    await refreshAudioInputs();
    startMicMeter(micStream);
  } catch (e) {
    setStatus(`Microphone permission failed: ${e && e.message ? e.message : String(e)}`);
    return;
  }

  const wantSystem = !!(els.captureSystem && els.captureSystem.checked);
  if (wantSystem) {
    try {
      setStatus(
        "Opening screen/tab share picker... Select a window/tab and enable its audio (e.g. 'Share tab audio' in browser)."
      );
      // Note: many browsers only provide tab/system audio when video is also requested.
      // We do NOT record the video track; we only keep the stream alive to get audio.
      displayStream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
      activeStreams.push(displayStream);
    } catch (e) {
      // Non-fatal: warn but continue with microphone-only recording.
      setStatus(
        `Screen/tab audio unavailable (${e && e.message ? e.message : String(e)}). Continuing with microphone only.`
      );
      displayStream = null;
    }
  }

  // If we are capturing system audio, mix mic + system into a single audio stream.
  let recordStream;
  if (wantSystem && displayStream) {
    try {
      audioContext = new (window.AudioContext || window.webkitAudioContext)();
      mixedDestination = audioContext.createMediaStreamDestination();

      const micSource = audioContext.createMediaStreamSource(micStream);
      micSource.connect(mixedDestination);

      // Display stream might not contain audio tracks depending on browser selection.
      if (displayStream.getAudioTracks().length > 0) {
        const sysSource = audioContext.createMediaStreamSource(displayStream);
        sysSource.connect(mixedDestination);
      } else {
        setStatus(
          "No audio track was provided by screen/tab share. If you shared a browser tab, ensure 'Share tab audio' is enabled."
        );
      }

      recordStream = mixedDestination.stream;

      // Start smart screenshot capture from the display stream
      startScreenshotCapture(displayStream);
    } catch (e) {
      setStatus(`Failed to set up audio mixing: ${e && e.message ? e.message : String(e)}`);
      stopActiveStreams();
      return;
    }
  } else {
    recordStream = micStream;
  }

  await startPcmCapture(recordStream);
  if (pcmAudioContext && pcmAudioContext.state === "suspended") {
    try {
      await pcmAudioContext.resume();
    } catch {
      // ignore and continue with MediaRecorder fallback
    }
  }

  const options = pickMediaRecorderOptions();
  try {
    mediaRecorder = options ? new MediaRecorder(recordStream, options) : new MediaRecorder(recordStream);
  } catch (e) {
    setStatus(
      `Could not start MediaRecorder (codec unsupported). Try Edge/Chrome or use file upload. ${
        e && e.message ? e.message : String(e)
      }`
    );
    stopActiveStreams();
    return;
  }

  recorderMimeType = (mediaRecorder && mediaRecorder.mimeType) || (options && options.mimeType) || "";

  mediaRecorder.ondataavailable = (e) => {
    if (e.data && e.data.size > 0) {
      // Keep the compact webm copy of the whole meeting; it is used only for the
      // single final diarization pass. Live transcription is driven by the PCM
      // sliding window on a timer (see below), not by this handler.
      recordedChunks.push(e.data);
    }
  };

  mediaRecorder.onerror = (e) => {
    const msg = (e && e.error && e.error.message) || (e && e.message) || String(e);
    setStatus(`Recording error: ${msg}`);
  };

  mediaRecorder.onstop = async () => {
    const mt = recorderMimeType || "audio/webm";
    const fullBlob = new Blob(recordedChunks, { type: mt });
    stopMicMeter();

    // Hide live indicator.
    if (els.liveBadge) els.liveBadge.hidden = true;
    if (els.transcript) delete els.transcript.dataset.live;

    if (liveTranscribeTimer) {
      clearInterval(liveTranscribeTimer);
      liveTranscribeTimer = null;
    }

    const wantDiarize = !!(els.diarize && els.diarize.checked);
    try {
      // Flush only the small remaining (uncommitted) tail â€” NOT the whole
      // meeting. The bulk of the transcript was already committed live, so this
      // returns almost immediately instead of taking minutes.
      setStatus("Finalizing transcript...");
      await liveTranscribeTick({ finalFlush: true });

      // Optionally add speaker labels in a single diarization pass over the full
      // recording, aligned to the already-streamed segments (no re-transcription).
      if (wantDiarize && committedSegments.length > 0 && fullBlob.size > 0) {
        setStatus("Adding speaker labels (diarization, this may take a moment)...");
        try {
          await diarizeFinalSegments(fullBlob);
        } catch (e) {
          console.error("[FINAL] diarization failed:", e);
          // Non-fatal: keep the transcript without speaker labels.
        }
      }

      const finalText = renderStreamingTranscript().trim();
      if (!finalText) {
        els.uploadBtn.disabled = true;
        setStatus(
          "No speech detected. Check your microphone and that it is not muted, then try again."
        );
      } else {
        setStatus(
          `Done. Language: ${lastDetectedLanguage || "?"} Â· ${committedSegments.length} segment` +
            `${committedSegments.length !== 1 ? "s" : ""}.`
        );
      }
    } catch (e) {
      console.error("[FINAL] finalize FAILED:", e);
      setStatus(`Transcription failed: ${e && e.message ? e.message : String(e)}`);
    } finally {
      // Mandatory privacy control: remove captured audio from browser memory
      // immediately after stop/finalization.
      purgeCapturedAudioData();
    }

    // Stop microphone + display capture (if any)
    stopActiveStreams();
  };

  // Emit chunks periodically to reduce the chance of getting an empty recording on some browsers.
  mediaRecorder.start(1000);

  syncStartButtonState();
  els.stopBtn.disabled = false;
  els.uploadBtn.disabled = true;
  els.memoBtn.disabled = true;

  // Background incremental transcription while recording (single source of
  // live ticks; the recorder's ondataavailable no longer triggers work).
  liveTranscribeTimer = setInterval(() => {
    liveTranscribeTick().catch(() => {
      /* ignore transient errors */
    });
  }, LIVE_TICK_MS);

  setStatus("Recording and transcribing in real time...");

  // Show live indicator on the transcript area.
  if (els.liveBadge) els.liveBadge.hidden = false;
  if (els.transcript) els.transcript.dataset.live = "1";
}

function stopRecording() {
  if (!mediaRecorder) return;
  if (mediaRecorder.state === "inactive") return;
  setStatus("Stopping transcription and deleting captured audio data...");
  stopScreenshotCapture();
  mediaRecorder.stop();
  stopMicMeter();

  syncStartButtonState();
  els.stopBtn.disabled = true;
}

async function transcribe() {
  if (!recordedBlob && !selectedFile) {
    setStatus("Nothing to transcribe. Record audio or select a file.");
    return;
  }

  if (isFileOrigin()) {
    setStatus(
      "You opened this page via file://, so it cannot call /api/transcribe. Open http://127.0.0.1:8000/ instead."
    );
    return;
  }

  const reachable = await checkBackendReachable();
  if (!reachable) {
    setStatus(
      "Backend is not reachable. Start the server (uvicorn) and open the UI via http://127.0.0.1:8000/."
    );
    return;
  }

  els.uploadBtn.disabled = true;
  els.memoBtn.disabled = true;
  setStatus("Uploading audio and transcribing (this can take a while)...");
  try {
    await sendTranscribeRequest(selectedFile || recordedBlob, { incremental: false });
  } catch (e) {
    const url = buildAbsoluteUrl("/api/transcribe");
    const msg = e && e.message ? e.message : String(e);
    setStatus(`Transcription failed: ${formatFetchFailureMessage({ message: msg }, url)}`);
    els.uploadBtn.disabled = false;
    return;
  }
}

function onFileSelected() {
  const f = els.fileInput?.files?.[0];
  selectedFile = f;
  recordedBlob = undefined;
  recordedChunks = [];
  meetingId = "";

  if (selectedFile) {
    els.uploadBtn.disabled = false;
    els.memoBtn.disabled = true;
    setStatus(`Selected file: ${selectedFile.name}. Click Transcribe.`);
  }
}

async function generateMemo() {
  const transcript = els.transcript.value || "";
  if (!transcript.trim()) return;

  els.memoBtn.disabled = true;
  setStatus("Generating memo...");

  const fd = new FormData();
  fd.append("title", els.title.value || "Team Meeting");
  fd.append("attendees", els.attendees.value || "");
  fd.append("transcript", transcript);
  if (meetingId) fd.append("meetingId", meetingId);

  // Advanced memo options
  const level = (els.detailLevel && els.detailLevel.value) || "standard";
  fd.append("detailLevel", level);
  if (level === "custom" && els.customPrompt && els.customPrompt.value.trim()) {
    fd.append("customPrompt", els.customPrompt.value.trim());
  }

  if (isFileOrigin()) {
    setStatus(
      "You opened this page via file://, so it cannot call /api/memo. Open http://127.0.0.1:8000/ instead."
    );
    els.memoBtn.disabled = false;
    return;
  }

  const url = buildAbsoluteUrl("/api/memo");

  let resp;
  try {
    resp = await authenticatedFetch("/api/memo", { method: "POST", body: fd });
  } catch (e) {
    setStatus(formatFetchFailureMessage(e, url));
    els.memoBtn.disabled = false;
    return;
  }

  const data = await safeReadJson(resp);

  if (!resp.ok) {
    const message =
      (data && (data.message || data.detail)) ||
      resp.statusText ||
      "Request failed";
    setStatus(`Memo generation failed: ${message}`);
    els.memoBtn.disabled = false;
    return;
  }

  els.memo.value = data.memoMarkdown || "";
  setStatus("Memo ready.");
  enableExportButton();
}

function clearCapturedScreenshots() {
  capturedScreenshots = [];
  lastScreenshotFingerprint = "";
  screenshotStableCount = 0;
  const gallery = document.getElementById("screenshotGallery");
  const section = document.getElementById("screenshotSection");
  const countEl = document.getElementById("screenshotCount");
  if (gallery) gallery.textContent = "";
  if (countEl) countEl.textContent = "0";
  if (section) section.style.display = "none";
}
function enableExportButton() {
  const exportBtn = document.getElementById("exportTxtBtn");
  const hasMemo = !!(els.memo && els.memo.value.trim());
  const hasTranscript = !!(els.transcript && els.transcript.value.trim());
  if (exportBtn) exportBtn.disabled = !(hasMemo || hasTranscript);
}

function downloadTextExport() {
  const title = (els.title && els.title.value ? els.title.value : "Meeting Memo").trim();
  const transcript = (els.transcript && els.transcript.value ? els.transcript.value : "").trim();
  const memo = (els.memo && els.memo.value ? els.memo.value : "").trim();
  if (!transcript && !memo) {
    setStatus("Nothing to export yet. Generate a transcript or memo first.");
    return;
  }

  const exportedAt = new Date().toISOString();
  const body = [
    title,
    `Exported: ${exportedAt}`,
    "",
    "=== Memo ===",
    memo || "No memo generated.",
    "",
    "=== Transcript ===",
    transcript || "No transcript available.",
    "",
    "Source: RECAP portfolio project by Dr. Pouya Hedayati",
  ].join("\n");

  const blob = new Blob([body], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  const safeTitle = title.replace(/[^a-z0-9_-]+/gi, "_").replace(/^_+|_+$/g, "") || "meeting_memo";
  link.href = url;
  link.download = `${safeTitle}_${exportedAt.slice(0, 10)}.txt`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  setStatus("Exported .txt file.");
}

const exportTxtBtn = document.getElementById("exportTxtBtn");
if (exportTxtBtn) exportTxtBtn.addEventListener("click", downloadTextExport);

// --- Smart Screenshot Capture ---
function startScreenshotCapture(displayStream) {
  if (!displayStream) return;
  screenshotStream = displayStream;
  const videoTrack = displayStream.getVideoTracks()[0];
  if (!videoTrack) return;

  screenshotVideo = document.createElement("video");
  screenshotVideo.srcObject = new MediaStream([videoTrack]);
  screenshotVideo.muted = true;
  screenshotVideo.play().catch(() => {});

  screenshotTimer = setInterval(() => captureScreenshotTick(), SC_INTERVAL_MS);
}

function stopScreenshotCapture() {
  if (screenshotTimer) { clearInterval(screenshotTimer); screenshotTimer = null; }
  if (screenshotVideo) { screenshotVideo.srcObject = null; screenshotVideo = null; }
  screenshotStream = null;
}

function computeBlockFingerprint(imageData, gridSize) {
  const { data, width, height } = imageData;
  const bw = Math.floor(width / gridSize);
  const bh = Math.floor(height / gridSize);
  const fp = [];
  for (let gy = 0; gy < gridSize; gy++) {
    for (let gx = 0; gx < gridSize; gx++) {
      let r = 0, g = 0, b = 0, count = 0;
      const y0 = gy * bh, y1 = y0 + bh;
      const x0 = gx * bw, x1 = x0 + bw;
      for (let y = y0; y < y1; y += 3) {
        for (let x = x0; x < x1; x += 3) {
          const idx = (y * width + x) * 4;
          r += data[idx]; g += data[idx+1]; b += data[idx+2]; count++;
        }
      }
      fp.push(Math.round(r/count), Math.round(g/count), Math.round(b/count));
    }
  }
  return fp.join(",");
}

function captureScreenshotTick() {
  if (!screenshotVideo || screenshotVideo.readyState < 2) return;
  const vw = screenshotVideo.videoWidth;
  const vh = screenshotVideo.videoHeight;
  if (!vw || !vh) return;

  const canvas = document.createElement("canvas");
  canvas.width = vw; canvas.height = vh;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(screenshotVideo, 0, 0);

  const imageData = ctx.getImageData(0, 0, vw, vh);

  // Dedup via fingerprint
  const fp = computeBlockFingerprint(imageData, SC_GRID);
  if (fp === lastScreenshotFingerprint) {
    screenshotStableCount++;
    return;
  }
  lastScreenshotFingerprint = fp;
  screenshotStableCount = 0;

  // Skin-tone rejection (webcam grids)
  const { data } = imageData;
  let skinPixels = 0;
  const totalSampled = Math.floor(data.length / 4 / 4);
  for (let i = 0; i < data.length; i += 16) {
    const r = data[i], g = data[i+1], b = data[i+2];
    if (r > 95 && g > 40 && b > 20 && r > g && r > b && Math.abs(r-g) > 15) skinPixels++;
  }
  if (skinPixels / totalSampled > SC_FACE_SKIN_MAX_RATIO) return;

  const dataUrl = canvas.toDataURL("image/png");
  capturedScreenshots.push({ dataUrl, timestamp: Date.now() });

  // Update gallery
  const gallery = document.getElementById("screenshotGallery");
  const section = document.getElementById("screenshotSection");
  const countEl = document.getElementById("screenshotCount");
  if (section) section.style.display = "";
  if (countEl) countEl.textContent = String(capturedScreenshots.length);
  if (gallery) {
    const thumb = document.createElement("img");
    thumb.src = dataUrl;
    thumb.className = "screenshot-thumb";
    thumb.title = new Date().toLocaleTimeString();
    gallery.appendChild(thumb);
  }
}

els.startBtn.addEventListener("click", () => startRecording().catch((e) => setStatus(String(e))));
els.stopBtn.addEventListener("click", stopRecording);
els.uploadBtn.addEventListener("click", () => transcribe().catch((e) => setStatus(String(e))));
els.memoBtn.addEventListener("click", () => generateMemo().catch((e) => setStatus(String(e))));

// --- Advanced Memo Options ---
const DETAIL_LEVEL_KEY = "meetingmemo.detailLevel";
const CUSTOM_PROMPT_KEY = "meetingmemo.customPrompt";
let _promptPresets = {};

// The shared server key is stored for convenience. Keep future rendered
// content on textContent/value paths so untrusted HTML cannot read it via XSS.
(function initAdvancedOptions() {
  if (!els.advancedToggle || !els.advancedOptions) return;

  els.advancedToggle.addEventListener("click", () => {
    const panel = els.advancedOptions;
    const visible = panel.style.display !== "none";
    panel.style.display = visible ? "none" : "block";
    const t = UI_TEXT[currentToolLanguage()] || UI_TEXT.en;
    els.advancedToggle.textContent = visible ? t.advanced : t.hideAdvanced;
  });

  const savedLevel = localStorage.getItem(DETAIL_LEVEL_KEY);
  if (savedLevel && els.detailLevel) els.detailLevel.value = savedLevel;
  const savedPrompt = localStorage.getItem(CUSTOM_PROMPT_KEY);
  if (savedPrompt && els.customPrompt) els.customPrompt.value = savedPrompt;

  function syncCustomPromptVisibility() {
    if (!els.customPromptRow || !els.detailLevel) return;
    els.customPromptRow.style.display = els.detailLevel.value === "custom" ? "block" : "none";
  }
  syncCustomPromptVisibility();

  if (els.detailLevel) {
    els.detailLevel.addEventListener("change", () => {
      localStorage.setItem(DETAIL_LEVEL_KEY, els.detailLevel.value);
      syncCustomPromptVisibility();
      if (els.detailLevel.value === "custom" && els.customPrompt && !els.customPrompt.value.trim()) {
        els.customPrompt.value = _promptPresets["standard"] || "";
      }
    });
  }

  if (els.customPrompt) {
    els.customPrompt.addEventListener("change", () => {
      localStorage.setItem(CUSTOM_PROMPT_KEY, els.customPrompt.value);
    });
  }

  fetch("/api/memo-presets")
    .then((r) => r.json())
    .then((data) => {
      _promptPresets = data.presets || {};
      if (els.detailLevel && els.detailLevel.value === "custom" && els.customPrompt && !els.customPrompt.value.trim()) {
        els.customPrompt.value = _promptPresets["standard"] || "";
      }
    })
    .catch(() => {});
})();
if (els.consentConfirmed) {
  els.consentConfirmed.checked = false;
  els.consentConfirmed.addEventListener("change", syncStartButtonState);
}

if (els.fileInput) {
  els.fileInput.addEventListener("change", onFileSelected);
}

if (els.micSelect) {
  els.micSelect.addEventListener("change", () => {
    selectedMicDeviceId = els.micSelect.value;
  });
}

if (els.languageSelect) {
  els.languageSelect.addEventListener("change", updateMeetingTypeNames);
}

const savedToolLanguage = localStorage.getItem(TOOL_LANGUAGE_KEY) || "en";
applyToolLanguage(UI_TEXT[savedToolLanguage] ? savedToolLanguage : "en");
document.querySelectorAll("[data-tool-language]").forEach((button) => {
  button.addEventListener("click", () => {
    const lang = button.dataset.toolLanguage || "en";
    localStorage.setItem(TOOL_LANGUAGE_KEY, UI_TEXT[lang] ? lang : "en");
    applyToolLanguage(currentToolLanguage());
    updateMeetingTypeNames();
  });
});

if (els.captureSystem) {
  // Default OFF â€” opt-in for system/tab audio only.
  // Defaulting ON caused the screen-share popup on every click, blocking recording on Linux.
  // If old session stored "1" (was default-on), reset to "0" once so users aren't stuck.
  const saved = localStorage.getItem(CAPTURE_SYSTEM_PREF_KEY);
  if (saved === null) {
    localStorage.setItem(CAPTURE_SYSTEM_PREF_KEY, "0");
  }
  els.captureSystem.checked = saved === "1";
  els.captureSystem.addEventListener("change", () => {
    localStorage.setItem(CAPTURE_SYSTEM_PREF_KEY, els.captureSystem.checked ? "1" : "0");
  });
}

// Load meeting types on page load
loadMeetingTypes().catch(() => {
  /* ignore */
});

(function pollServerLoad() {
  const indicator = document.getElementById("loadIndicator");
  if (!indicator) return;

  async function update() {
    try {
      const res = await fetch("/api/load");
      if (!res.ok) return;
      const data = await res.json();
      const active = data.active || 0;

      indicator.classList.remove("load-green", "load-yellow", "load-red");

      if (active === 0) {
        indicator.classList.add("load-green");
        indicator.innerHTML = "&#9679; Available";
        indicator.title = "No active transcriptions";
      } else if (active <= 2) {
        indicator.classList.add("load-yellow");
        indicator.innerHTML = "&#9679; Busy (" + active + ")";
        indicator.title = active + " active transcription" + (active > 1 ? "s" : "");
      } else {
        indicator.classList.add("load-red");
        indicator.innerHTML = "&#9679; High load (" + active + ")";
        indicator.title = active + " active transcriptions â€” expect slower responses";
      }
    } catch (_) {
      /* leave current indicator state as-is */
    }
  }

  update();
  setInterval(update, 5000);
})();

// Populate device list on load (labels may be blank until mic permission is granted).
refreshAudioInputs().catch(() => {
  /* ignore */
});

syncStartButtonState();

