const MOOD_PROFILES = {
  happy: { freqs: [261.63, 329.63, 392.0], type: "triangle", gain: 0.12 },
  sad: { freqs: [220.0, 261.63, 329.63], type: "sine", gain: 0.1 },
  angry: { freqs: [261.63, 369.99], type: "sawtooth", gain: 0.1 },
  surprise: { freqs: [261.63, 392.0, 523.25], type: "triangle", gain: 0.09 },
  fear: { freqs: [110.0, 220.0], type: "sine", gain: 0.08, tremolo: true },
  disgust: { freqs: [261.63, 311.13, 369.99], type: "square", gain: 0.09 },
  neutral: { freqs: [220.0], type: "sine", gain: 0.07 },
};

export class MoodMusicController {
  constructor() {
    this.audioContext = null;
    this.masterGain = null;
    this.sceneGain = null;
    this.activeNodes = [];
    this.enabled = true;
    this.currentEmotion = null;
    this._bindUnlock();
  }

  _bindUnlock() {
    const unlock = () => {
      if (!this.audioContext) {
        this.audioContext = new window.AudioContext();
        this.masterGain = this.audioContext.createGain();
        this.masterGain.gain.value = this.enabled ? 0.15 : 0;
        this.masterGain.connect(this.audioContext.destination);
      }
      if (this.audioContext.state === "suspended") {
        this.audioContext.resume();
      }
      document.removeEventListener("pointerdown", unlock);
      document.removeEventListener("keydown", unlock);
    };

    document.addEventListener("pointerdown", unlock, { once: true });
    document.addEventListener("keydown", unlock, { once: true });
  }

  _crossfadeOut() {
    if (!this.sceneGain || !this.audioContext) {
      this.activeNodes = [];
      return;
    }
    const endTime = this.audioContext.currentTime + 0.5;
    this.sceneGain.gain.cancelScheduledValues(this.audioContext.currentTime);
    this.sceneGain.gain.linearRampToValueAtTime(0, endTime);
    this.activeNodes.forEach((node) => {
      try {
        node.stop?.(endTime + 0.05);
      } catch (error) {
        void error;
      }
    });
    this.activeNodes = [];
  }

  _createScene(emotion) {
    if (!this.audioContext || !this.masterGain) {
      return;
    }
    const profile = MOOD_PROFILES[emotion] || MOOD_PROFILES.neutral;
    const sceneGain = this.audioContext.createGain();
    sceneGain.gain.value = 0;
    sceneGain.connect(this.masterGain);
    this.sceneGain = sceneGain;

    profile.freqs.forEach((freq, index) => {
      const oscillator = this.audioContext.createOscillator();
      const oscillatorGain = this.audioContext.createGain();
      oscillator.type = profile.type;
      oscillator.frequency.value = freq;
      oscillatorGain.gain.value = profile.gain / (index + 1.4);
      oscillator.connect(oscillatorGain);
      oscillatorGain.connect(sceneGain);

      if (profile.tremolo) {
        const lfo = this.audioContext.createOscillator();
        const lfoGain = this.audioContext.createGain();
        lfo.frequency.value = 5;
        lfoGain.gain.value = 0.04;
        lfo.connect(lfoGain);
        lfoGain.connect(oscillatorGain.gain);
        lfo.start();
        this.activeNodes.push(lfo);
      }

      oscillator.start();
      this.activeNodes.push(oscillator);
    });

    const endTime = this.audioContext.currentTime + 0.5;
    sceneGain.gain.linearRampToValueAtTime(this.enabled ? 1 : 0, endTime);
  }

  update_mood(emotion) {
    if (!emotion || emotion === this.currentEmotion) {
      return;
    }
    this.currentEmotion = emotion;
    this._crossfadeOut();
    this._createScene(emotion);
  }

  toggle(enabled = !this.enabled) {
    this.enabled = enabled;
    if (this.masterGain && this.audioContext) {
      this.masterGain.gain.cancelScheduledValues(this.audioContext.currentTime);
      this.masterGain.gain.linearRampToValueAtTime(enabled ? 0.15 : 0, this.audioContext.currentTime + 0.2);
    }
    return this.enabled;
  }
}
