export class AccessibilityController {
  constructor({ liveRegion, currentEmotionEl, chartCanvas, chatLog, video }) {
    this.liveRegion = liveRegion;
    this.currentEmotionEl = currentEmotionEl;
    this.chartCanvas = chartCanvas;
    this.chatLog = chatLog;
    this.video = video;
    this.lastEmotion = null;
    this.lastAnnouncedAt = 0;
    this.synth = window.speechSynthesis || null;
    this._applyAria();
  }

  _applyAria() {
    this.video?.setAttribute("aria-label", "Live webcam feed");
    this.chartCanvas?.setAttribute("aria-label", "Emotion trend chart");
    this.chatLog?.setAttribute("role", "log");
    this.chatLog?.setAttribute("aria-live", "polite");
    this.currentEmotionEl?.setAttribute("aria-live", "assertive");
    this.liveRegion?.setAttribute("aria-live", "polite");
  }

  announce(emotion, confidence) {
    const now = Date.now();
    const confidencePct = Math.round((confidence || 0) * 100);
    if (emotion !== this.lastEmotion || now - this.lastAnnouncedAt > 10000) {
      const message = `Detected ${emotion} with ${confidencePct}% confidence`;
      if (this.liveRegion) {
        this.liveRegion.textContent = message;
      }
      if (this.synth) {
        this.synth.cancel();
        const utterance = new SpeechSynthesisUtterance(message);
        utterance.rate = 1;
        utterance.pitch = 1;
        this.synth.speak(utterance);
      }
      this.lastEmotion = emotion;
      this.lastAnnouncedAt = now;
    }
  }
}
