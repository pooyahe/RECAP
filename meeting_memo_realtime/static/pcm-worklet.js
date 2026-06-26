// AudioWorklet processor for realtime PCM capture.
//
// Runs on the dedicated audio thread (not the main/UI thread) so capturing
// audio never causes UI jank, unlike the deprecated ScriptProcessorNode.
// It downmixes whatever channel layout it receives to mono and posts the
// Float32 samples back to the main thread. The AudioContext is created at
// 16 kHz on the main thread, so the data arrives already at the rate Whisper
// expects — no extra resampling or large 48 kHz buffers.
class PcmRecorderProcessor extends AudioWorkletProcessor {
  process(inputs) {
    const input = inputs[0];
    if (!input || input.length === 0) {
      // No connected input this quantum; keep the processor alive.
      return true;
    }

    const channelCount = input.length;
    const frameCount = input[0].length;
    if (!frameCount) return true;

    const mono = new Float32Array(frameCount);
    for (let channel = 0; channel < channelCount; channel += 1) {
      const data = input[channel];
      for (let frame = 0; frame < frameCount; frame += 1) {
        mono[frame] += data[frame] || 0;
      }
    }
    if (channelCount > 1) {
      for (let frame = 0; frame < frameCount; frame += 1) {
        mono[frame] /= channelCount;
      }
    }

    // Transfer the underlying buffer to avoid a copy.
    this.port.postMessage(mono, [mono.buffer]);
    return true;
  }
}

registerProcessor("pcm-recorder", PcmRecorderProcessor);
