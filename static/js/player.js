/**
 * Audio player for TTS output.
 * Receives PCM16 base64-encoded audio from the WebSocket
 * and plays it through the browser's audio output.
 */

class AudioPlayer {
  constructor() {
    this.audioContext = null;
    this.isPlaying = false;
    this.onPlaybackStart = null;
    this.onPlaybackEnd = null;
    this._gainNode = null;
  }

  async _ensureContext() {
    if (!this.audioContext) {
      this.audioContext = new AudioContext({ sampleRate: 16000 });
    }
    if (this.audioContext.state === 'suspended') {
      await this.audioContext.resume();
    }
  }

  async playPCM16(base64Audio, sampleRate = 16000) {
    await this._ensureContext();

    const binaryStr = atob(base64Audio);
    const bytes = new Uint8Array(binaryStr.length);
    for (let i = 0; i < binaryStr.length; i++) {
      bytes[i] = binaryStr.charCodeAt(i);
    }

    const pcm16 = new Int16Array(bytes.buffer);
    const float32 = new Float32Array(pcm16.length);
    for (let i = 0; i < pcm16.length; i++) {
      float32[i] = pcm16[i] / 32768.0;
    }

    const buffer = this.audioContext.createBuffer(1, float32.length, sampleRate);
    buffer.getChannelData(0).set(float32);

    const source = this.audioContext.createBufferSource();
    source.buffer = buffer;

    this._gainNode = this.audioContext.createGain();
    this._gainNode.gain.value = 1.0;

    source.connect(this._gainNode);
    this._gainNode.connect(this.audioContext.destination);

    this.isPlaying = true;
    if (this.onPlaybackStart) this.onPlaybackStart();

    return new Promise((resolve) => {
      source.onended = () => {
        this.isPlaying = false;
        if (this.onPlaybackEnd) this.onPlaybackEnd();
        resolve();
      };
      source.start(0);
    });
  }

  stop() {
    if (this.audioContext && this.audioContext.state !== 'closed') {
      return this.audioContext.close().then(() => {
        this.audioContext = null;
        this.isPlaying = false;
      });
    }
    this.isPlaying = false;
    return Promise.resolve();
  }
}
