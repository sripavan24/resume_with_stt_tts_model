/**
 * AudioWorklet-based microphone recorder.
 * Captures microphone audio, converts to PCM16,
 * and passes chunks to a callback for WebSocket streaming.
 */

class AudioRecorder {
  constructor() {
    this.audioContext = null;
    this.mediaStream = null;
    this.audioWorkletNode = null;
    this.source = null;
    this.isRecording = false;
    this.onChunk = null; // callback(bytes)
    this.sampleRate = 16000;
    this._workletRegistered = false;
  }

  async init() {
    this.mediaStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        sampleRate: this.sampleRate,
        channelCount: 1,
      },
    });

    this.audioContext = new AudioContext({ sampleRate: this.sampleRate });

    // Register AudioWorklet processor
    if (!this._workletRegistered) {
      const processorCode = `
        class PCMProcessor extends AudioWorkletProcessor {
          constructor() {
            super();
            this.port.onmessage = (event) => {
              if (event.data === 'stop') {
                // handled externally
              }
            };
          }

          process(inputs, outputs, parameters) {
            const input = inputs[0];
            if (input && input[0]) {
              const channelData = input[0];
              // Convert Float32 to PCM16
              const pcm16 = new Int16Array(channelData.length);
              for (let i = 0; i < channelData.length; i++) {
                const s = Math.max(-1, Math.min(1, channelData[i]));
                pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
              }
              this.port.postMessage(pcm16.buffer, [pcm16.buffer]);
            }
            return true;
          }
        }
        registerProcessor('pcm-processor', PCMProcessor);
      `;

      const blob = new Blob([processorCode], { type: 'application/javascript' });
      const url = URL.createObjectURL(blob);
      await this.audioContext.audioWorklet.addModule(url);
      URL.revokeObjectURL(url);
      this._workletRegistered = true;
    }

    this.source = this.audioContext.createMediaStreamSource(this.mediaStream);
    this.audioWorkletNode = new AudioWorkletNode(this.audioContext, 'pcm-processor');

    this.audioWorkletNode.port.onmessage = (event) => {
      if (this.onChunk && event.data instanceof ArrayBuffer) {
        this.onChunk(new Uint8Array(event.data));
      }
    };

    this.source.connect(this.audioWorkletNode);
    this.audioWorkletNode.connect(this.audioContext.destination);
    this.isRecording = true;
  }

  start(onChunk) {
    this.onChunk = onChunk;
    if (!this.audioContext) {
      return this.init();
    }
    this.isRecording = true;
    return Promise.resolve();
  }

  stop() {
    this.isRecording = false;
    if (this.source) {
      this.source.disconnect();
      this.source = null;
    }
    if (this.audioWorkletNode) {
      this.audioWorkletNode.disconnect();
      this.audioWorkletNode = null;
    }
    if (this.mediaStream) {
      this.mediaStream.getTracks().forEach((t) => t.stop());
      this.mediaStream = null;
    }
    if (this.audioContext) {
      this.audioContext.close();
      this.audioContext = null;
    }
  }
}
