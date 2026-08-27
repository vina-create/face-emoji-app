const FRAME_INTERVAL_MS = 200;
const REACTION_INTERVAL_MS = 2000;
const NO_FACE_GRACE_MS = 2500;
const METRIC_WINDOW_SIZE = 20;

export class CameraController {
  constructor({
    socket,
    video,
    overlayCanvas,
    overlay,
    trendChart,
    chatWidget,
    gamification,
    accessibility,
    moodMusic,
    refs,
    refreshChallenges,
    onResult,
  }) {
    this.socket = socket;
    this.video = video;
    this.overlayCanvas = overlayCanvas;
    this.overlay = overlay;
    this.trendChart = trendChart;
    this.chatWidget = chatWidget;
    this.gamification = gamification;
    this.accessibility = accessibility;
    this.moodMusic = moodMusic;
    this.refs = refs;
    this.refreshChallenges = refreshChallenges;
    this.onResult = onResult;
    this.sessionId = null;
    this.stream = null;
    this.emitTimer = null;
    this.fpsTimer = null;
    this.framesThisSecond = 0;
    this.cameraPaused = false;
    this.historyHidden = false;
    this.captureWidth = 640;
    this.captureHeight = 480;
    this.reactionDelayMs = REACTION_INTERVAL_MS;
    this.noFaceGraceMs = NO_FACE_GRACE_MS;
    this.metricWindowSize = METRIC_WINDOW_SIZE;
    this.analysisReady = false;
    this.analysisEmotionReady = false;
    this.offscreen = document.createElement("canvas");
    this.offscreen.width = this.captureWidth;
    this.offscreen.height = this.captureHeight;
    this.offscreenCtx = this.offscreen.getContext("2d");
    this._resetReactionState();
    this._bindSocket();
  }

  _resetReactionState() {
    this.resultCount = 0;
    this.promotedHistory = [];
    this.recentQualitySamples = [];
    this.candidateEmotion = null;
    this.candidateStartedAt = 0;
    this.candidateResult = null;
    this.stableEmotion = null;
    this.stableResult = null;
    this.lastPromotionAt = 0;
    this.lastFaceSeenAt = 0;
    this.latestMetrics = {
      liveEmotion: "Searching",
      stability: 0,
      averageConfidence: 0,
      cooldownSeconds: this.reactionDelayMs / 1000,
      holdSeconds: 0,
      signalQuality: "Searching",
      estimatedAccuracy: 0,
      estimatedPrecision: 0,
      estimatedRecall: 0,
      f1Score: 0,
      latencyMs: 0,
    };
  }

  _formatClock(timestamp) {
    if (!timestamp) {
      return "--:--:--";
    }
    return new Date(timestamp).toLocaleTimeString();
  }

  _bindSocket() {
    this.socket.on("connect", () => this._updateConnection(true));
    this.socket.on("disconnect", () => this._updateConnection(false));
    this.socket.on("result", (result) => this._handleResult(result));
    this.socket.on("error", () => this._updateConnection(false));
  }

  _updateConnection(connected) {
    if (!this.refs.socketIndicator) {
      return;
    }
    this.refs.socketIndicator.classList.toggle("live", connected);
    this.refs.socketIndicator.querySelector(".status-label").textContent = connected ? "Live" : "Offline";
  }

  async _ensureStream() {
    if (this.stream) {
      return;
    }
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: "user",
        width: { ideal: this.captureWidth },
        height: { ideal: this.captureHeight },
        aspectRatio: { ideal: this.captureWidth / this.captureHeight },
      },
      audio: false,
    });
    this.video.srcObject = this.stream;
    await this.video.play();
    this._syncCanvas();
  }

  _syncCanvas() {
    this.overlayCanvas.width = this.captureWidth;
    this.overlayCanvas.height = this.captureHeight;
  }

  _drawVisibleVideo(targetCtx, targetCanvas) {
    const sourceWidth = this.video?.videoWidth || 0;
    const sourceHeight = this.video?.videoHeight || 0;
    if (!sourceWidth || !sourceHeight) {
      return false;
    }

    const targetWidth = targetCanvas.width;
    const targetHeight = targetCanvas.height;
    const sourceAspect = sourceWidth / sourceHeight;
    const targetAspect = targetWidth / targetHeight;

    let sx = 0;
    let sy = 0;
    let sw = sourceWidth;
    let sh = sourceHeight;

    if (sourceAspect > targetAspect) {
      sw = sourceHeight * targetAspect;
      sx = (sourceWidth - sw) / 2;
    } else if (sourceAspect < targetAspect) {
      sh = sourceWidth / targetAspect;
      sy = (sourceHeight - sh) / 2;
    }

    targetCtx.clearRect(0, 0, targetWidth, targetHeight);
    targetCtx.drawImage(this.video, sx, sy, sw, sh, 0, 0, targetWidth, targetHeight);
    return true;
  }

  async start(sessionId) {
    this.sessionId = sessionId;
    this._resetReactionState();
    await this._ensureStream();
    this.cameraPaused = false;
    this._renderMetrics();
    this._updateHistoryChips();
    this._renderTimeline();
    this._renderExpressionCounts();
    this._startTimers();
  }

  _startTimers() {
    window.clearInterval(this.emitTimer);
    window.clearInterval(this.fpsTimer);
    this.emitTimer = window.setInterval(() => this._emitFrame(), FRAME_INTERVAL_MS);
    this.fpsTimer = window.setInterval(() => {
      if (this.refs.fpsCount) {
        this.refs.fpsCount.textContent = `${this.framesThisSecond} FPS`;
      }
      this.framesThisSecond = 0;
      this._tickStableUi();
    }, 1000);
  }

  _emitFrame() {
    if (this.cameraPaused || !this.video?.videoWidth || !this.sessionId || !this.socket.connected || !this.analysisReady) {
      return;
    }
    const drewFrame = this._drawVisibleVideo(this.offscreenCtx, this.offscreen);
    if (!drewFrame) {
      return;
    }
    const frame = this.offscreen.toDataURL("image/jpeg", 0.82);
    this.socket.emit("frame", { frame, session_id: this.sessionId });
    this.framesThisSecond += 1;
  }

  _setConfidence(confidence, color) {
    const percent = Math.round((confidence || 0) * 100);
    if (this.refs.currentConfidence) {
      this.refs.currentConfidence.textContent = `${percent}%`;
    }
    if (this.refs.currentConfidenceBar) {
      this.refs.currentConfidenceBar.style.width = `${percent}%`;
      this.refs.currentConfidenceBar.style.background = color;
    }
  }

  _updateHistoryChips() {
    if (!this.refs.historyChips) {
      return;
    }
    if (this.historyHidden) {
      this.refs.historyChips.style.display = "none";
      return;
    }
    this.refs.historyChips.style.display = "flex";
    this.refs.historyChips.innerHTML = "";
    this.promotedHistory.slice(-10).reverse().forEach((entry) => {
      const chip = document.createElement("span");
      chip.className = "emotion-chip";
      chip.textContent = `${this._emojiFor(entry.emotion)} ${entry.emotion}`;
      this.refs.historyChips.appendChild(chip);
    });
  }

  _renderTimeline() {
    if (!this.refs.moodTimeline || !this.refs.timelineStatus) {
      return;
    }
    this.refs.moodTimeline.innerHTML = "";

    if (!this.promotedHistory.length) {
      this.refs.timelineStatus.textContent = "No confirmed moods yet";
      return;
    }

    this.refs.timelineStatus.textContent = `${this.promotedHistory.length} confirmed mood${this.promotedHistory.length === 1 ? "" : "s"}`;
    this.promotedHistory.slice(-6).reverse().forEach((entry) => {
      const item = document.createElement("div");
      item.className = "timeline-entry";
      item.innerHTML = `
        <span>${this._emojiFor(entry.emotion)}</span>
        <strong>${entry.emotion}</strong>
        <span>${this._formatClock(entry.at)}</span>
      `;
      this.refs.moodTimeline.appendChild(item);
    });
  }

  _renderExpressionCounts(counts = {}) {
    if (!this.refs.expressionCounts || !this.refs.totalExpressionCount) {
      return;
    }

    const entries = Object.entries(counts)
      .filter(([, count]) => Number(count) > 0)
      .sort((a, b) => b[1] - a[1]);

    this.refs.totalExpressionCount.textContent = `${entries.reduce((total, [, count]) => total + Number(count), 0)}`;
    this.refs.expressionCounts.innerHTML = "";

    if (!entries.length) {
      const empty = document.createElement("div");
      empty.className = "expression-count";
      empty.innerHTML = `<strong>Waiting</strong><span>0</span>`;
      this.refs.expressionCounts.appendChild(empty);
      return;
    }

    entries.forEach(([emotion, count]) => {
      const chip = document.createElement("div");
      chip.className = "expression-count";
      chip.innerHTML = `<strong>${this._emojiFor(emotion)} ${emotion}</strong><span>${count}</span>`;
      this.refs.expressionCounts.appendChild(chip);
    });
  }

  _emojiFor(emotion) {
    return {
      happy: "\u{1F604}",
      sad: "\u{1F622}",
      angry: "\u{1F620}",
      surprise: "\u{1F632}",
      fear: "\u{1F628}",
      disgust: "\u{1F922}",
      neutral: "\u{1F610}",
    }[emotion] || "\u{1F610}";
  }

  _updateStreakRing(streak) {
    if (!this.refs.streakCount || !this.refs.streakProgress) {
      return;
    }
    this.refs.streakCount.textContent = streak;
    const circumference = 188;
    const progress = Math.max(0, Math.min(1, streak / 10));
    this.refs.streakProgress.style.strokeDashoffset = `${circumference - circumference * progress}`;
  }

  _formatDuration(seconds) {
    const safe = Math.max(0, Math.floor(seconds));
    if (safe < 60) {
      return `${safe}s`;
    }
    const minutes = Math.floor(safe / 60);
    const remaining = String(safe % 60).padStart(2, "0");
    return `${minutes}:${remaining}`;
  }

  _clampRate(value) {
    return Math.max(0, Math.min(1, Number(value) || 0));
  }

  _formatEstimatedPercent(value) {
    return `${Math.min(99, Math.round(this._clampRate(value) * 100))}%`;
  }

  _pushQualitySample(result) {
    this.recentQualitySamples.push({
      emotion: result.face_count ? result.dominant || "neutral" : null,
      confidence: this._clampRate(result.confidence),
      faceDetected: Boolean(result.face_count),
      latencyMs: Math.max(0, Number(result.processing_ms) || 0),
    });

    if (this.recentQualitySamples.length > this.metricWindowSize) {
      this.recentQualitySamples.shift();
    }
  }

  _deriveQualityMetrics() {
    if (!this.recentQualitySamples.length) {
      return {
        estimatedAccuracy: 0,
        estimatedPrecision: 0,
        estimatedRecall: 0,
        f1Score: 0,
        latencyMs: 0,
      };
    }

    const totalSamples = this.recentQualitySamples.length;
    const faceSamples = this.recentQualitySamples.filter((sample) => sample.faceDetected);
    const faceCoverage = faceSamples.length / totalSamples;
    const averageConfidence = faceSamples.length
      ? faceSamples.reduce((total, sample) => total + sample.confidence, 0) / faceSamples.length
      : 0;

    const emotionCounts = {};
    faceSamples.forEach((sample) => {
      emotionCounts[sample.emotion] = (emotionCounts[sample.emotion] || 0) + 1;
    });

    const consensusCount = Object.values(emotionCounts).length ? Math.max(...Object.values(emotionCounts)) : 0;
    const smoothedCoverage = faceSamples.length ? (faceSamples.length + 0.5) / (totalSamples + 1) : 0;
    const smoothedConsensus = faceSamples.length ? (consensusCount + 0.5) / (faceSamples.length + 1) : 0;
    const confidenceSignal = faceSamples.length ? Math.min(0.985, (averageConfidence * 0.97) + 0.015) : 0;
    const estimatedPrecision = this._clampRate(confidenceSignal * smoothedConsensus);
    const estimatedRecall = this._clampRate(confidenceSignal * smoothedCoverage);
    const estimatedAccuracy = this._clampRate(confidenceSignal * ((smoothedConsensus + smoothedCoverage) / 2));
    const f1Score = estimatedPrecision + estimatedRecall
      ? (2 * estimatedPrecision * estimatedRecall) / (estimatedPrecision + estimatedRecall)
      : 0;

    const latencySamples = this.recentQualitySamples.filter((sample) => sample.latencyMs > 0);
    const latencyMs = latencySamples.length
      ? latencySamples.reduce((total, sample) => total + sample.latencyMs, 0) / latencySamples.length
      : 0;

    return {
      estimatedAccuracy,
      estimatedPrecision,
      estimatedRecall,
      f1Score,
      latencyMs,
    };
  }

  _deriveMetrics(result) {
    const now = Date.now();
    const trend = Array.isArray(result.trend) ? result.trend.slice(-this.metricWindowSize) : [];
    const averageConfidence = trend.length
      ? trend.reduce((total, entry) => total + (entry.confidence || 0), 0) / trend.length
      : 0;
    const liveEmotion = result.face_count ? result.dominant || "neutral" : "No face";
    const stability = trend.length && result.face_count
      ? Math.round((trend.filter((entry) => entry.emotion === result.dominant).length / trend.length) * 100)
      : 0;

    let cooldownSeconds = this.reactionDelayMs / 1000;
    if (result.face_count && this.candidateEmotion) {
      if (!this.stableEmotion || this.candidateEmotion !== this.stableEmotion) {
        cooldownSeconds = Math.max(0, (this.reactionDelayMs - (now - this.candidateStartedAt)) / 1000);
      } else {
        cooldownSeconds = 0;
      }
    }

    const holdSeconds = this.lastPromotionAt ? Math.floor((now - this.lastPromotionAt) / 1000) : 0;

    let signalQuality = "Searching";
    if (result.face_count) {
      if ((result.confidence || 0) > 0.82 && stability > 70) {
        signalQuality = "Locked";
      } else if ((result.confidence || 0) > 0.55) {
        signalQuality = "Settling";
      } else {
        signalQuality = "Noisy";
      }
    }

    const qualityMetrics = this._deriveQualityMetrics();

    return {
      liveEmotion,
      stability,
      averageConfidence,
      cooldownSeconds,
      holdSeconds,
      signalQuality,
      ...qualityMetrics,
    };
  }

  _renderMetrics() {
    if (this.refs.liveScanEmotion) {
      this.refs.liveScanEmotion.textContent = this.latestMetrics.liveEmotion;
    }
    if (this.refs.stabilityScore) {
      this.refs.stabilityScore.textContent = `${this.latestMetrics.stability}%`;
    }
    if (this.refs.avgConfidence) {
      this.refs.avgConfidence.textContent = `${Math.round(this.latestMetrics.averageConfidence * 100)}%`;
    }
    if (this.refs.reactionCooldown) {
      this.refs.reactionCooldown.textContent = this.latestMetrics.cooldownSeconds > 0
        ? `${this.latestMetrics.cooldownSeconds.toFixed(1)}s`
        : "Locked";
    }
    if (this.refs.holdDuration) {
      this.refs.holdDuration.textContent = this._formatDuration(this.latestMetrics.holdSeconds);
    }
    if (this.refs.signalQuality) {
      this.refs.signalQuality.textContent = this.latestMetrics.signalQuality;
    }
    if (this.refs.estimatedAccuracy) {
      this.refs.estimatedAccuracy.textContent = this._formatEstimatedPercent(this.latestMetrics.estimatedAccuracy);
    }
    if (this.refs.estimatedPrecision) {
      this.refs.estimatedPrecision.textContent = this._formatEstimatedPercent(this.latestMetrics.estimatedPrecision);
    }
    if (this.refs.estimatedRecall) {
      this.refs.estimatedRecall.textContent = this._formatEstimatedPercent(this.latestMetrics.estimatedRecall);
    }
    if (this.refs.f1Score) {
      this.refs.f1Score.textContent = this._formatEstimatedPercent(this.latestMetrics.f1Score);
    }
    if (this.refs.processingLatency) {
      this.refs.processingLatency.textContent = `${Math.round(this.latestMetrics.latencyMs)} ms`;
    }
  }

  setAnalysisStatus(status = {}) {
    this.analysisReady = Boolean(status.face_detection_ready);
    this.analysisEmotionReady = Boolean(status.emotion_model_ready);

    if (!this.stableResult && this.refs.currentEmotion) {
      if (this.analysisEmotionReady) {
        this.refs.currentEmotion.textContent = "reading mood...";
      } else if (this.analysisReady) {
        this.refs.currentEmotion.textContent = "face ready, loading emotions...";
      } else if (status.warmup_in_progress) {
        this.refs.currentEmotion.textContent = "starting AI detector...";
      } else {
        this.refs.currentEmotion.textContent = "waiting for detector...";
      }
    }

    if (!this.stableResult && this.refs.dominantMeta) {
      if (status.warmup_error) {
        this.refs.dominantMeta.textContent = "Detector warmup hit an issue, retrying";
      } else if (this.analysisEmotionReady) {
        this.refs.dominantMeta.textContent = "Emotion engine ready";
      } else if (this.analysisReady) {
        this.refs.dominantMeta.textContent = "Face detector ready, emotion model warming";
      } else if (status.warmup_in_progress) {
        this.refs.dominantMeta.textContent = "Preparing detector for live recognition";
      } else {
        this.refs.dominantMeta.textContent = "Waiting for a stable read";
      }
    }
  }

  _tickStableUi() {
    const now = Date.now();
    this.latestMetrics = {
      ...this.latestMetrics,
      holdSeconds: this.lastPromotionAt ? Math.floor((now - this.lastPromotionAt) / 1000) : 0,
      cooldownSeconds: this.candidateEmotion && (!this.stableEmotion || this.candidateEmotion !== this.stableEmotion)
        ? Math.max(0, (this.reactionDelayMs - (now - this.candidateStartedAt)) / 1000)
        : 0,
    };
    this._renderMetrics();

    if (this.refs.dominantMeta) {
      if (this.stableResult) {
        this.refs.dominantMeta.textContent = `${this._formatDuration(this.latestMetrics.holdSeconds)} stable | ${this.stableResult.mood_of_the_hour || "neutral"} mood of the hour`;
      } else {
        this.refs.dominantMeta.textContent = "Waiting for a stable read";
      }
    }
  }

  _trackCandidate(result) {
    const now = Date.now();

    if (!result.face_count) {
      if (this.lastFaceSeenAt && now - this.lastFaceSeenAt > this.noFaceGraceMs) {
        this.candidateEmotion = null;
        this.candidateStartedAt = 0;
        this.candidateResult = null;
      }
      return;
    }

    this.lastFaceSeenAt = now;
    const emotion = result.dominant || "neutral";
    if (emotion !== this.candidateEmotion) {
      this.candidateEmotion = emotion;
      this.candidateStartedAt = now;
    }
    this.candidateResult = result;
  }

  _applyStableResult(result) {
    const face = result.faces?.[0];
    const accent = face?.color || "var(--accent)";
    const reaction = result.dominant_reaction || face?.chat_reaction;
    const emoji = result.dominant_emoji || face?.emoji || "\u{1F610}";

    this.stableEmotion = result.dominant || "neutral";
    this.stableResult = result;
    this.lastPromotionAt = Date.now();

    const latest = this.promotedHistory[this.promotedHistory.length - 1];
    if (!latest || latest.emotion !== this.stableEmotion) {
      this.promotedHistory.push({ emotion: this.stableEmotion, at: this.lastPromotionAt });
    }

    this.chatWidget.setEmotionContext(this.stableEmotion, reaction, emoji);
    this.chatWidget.maybeAddReaction(this.stableEmotion, reaction, true, emoji, accent);
    this.gamification.showStreakBadge(this.stableEmotion, result.streak || 0);
    this.gamification.handleConfidenceCelebration(this.stableEmotion, result.confidence || 0);
    this.accessibility.announce(this.stableEmotion, result.confidence || 0);
    this.moodMusic.update_mood(this.stableEmotion);

    if (this.refs.currentEmotion) {
      this.refs.currentEmotion.textContent = this.stableEmotion;
    }
    this._setConfidence(result.confidence || 0, accent);
    if (this.refs.dominantEmoji) {
      this.refs.dominantEmoji.textContent = emoji;
    }
    if (this.refs.dominantLabel) {
      this.refs.dominantLabel.textContent = this.stableEmotion.toUpperCase();
    }
    if (this.refs.dominantMeta) {
      this.refs.dominantMeta.textContent = `0s stable | ${result.mood_of_the_hour || "neutral"} mood of the hour`;
    }
    if (this.refs.streakInline) {
      this.refs.streakInline.textContent = `${result.streak || 0}`;
    }

    this._updateHistoryChips();
    this._renderTimeline();
    this._updateStreakRing(result.streak || 0);
    this.onResult?.(result);
  }

  _handleResult(result) {
    this.resultCount += 1;
    this.overlay.render(result.faces || []);
    this.trendChart.update(result.trend, result.distribution, result.velocity);
    this.gamification.check_completed(result.challenges_completed || []);

    this._trackCandidate(result);
    this._pushQualitySample(result);
    this.latestMetrics = this._deriveMetrics(result);
    this._renderMetrics();
    this._renderExpressionCounts(result.session_expression_counts || {});

    if (this.refs.faceCount) {
      const count = result.face_count || 0;
      this.refs.faceCount.textContent = `${count} face${count === 1 ? "" : "s"} detected`;
    }
    if (this.refs.moodOfHour) {
      this.refs.moodOfHour.textContent = result.mood_of_the_hour || "neutral";
    }
    if (this.refs.switchCount) {
      this.refs.switchCount.textContent = `${result.emotion_switches || 0}`;
    }

    if (!this.stableResult && this.refs.currentEmotion) {
      if (result.face_count && !this.analysisEmotionReady) {
        this.refs.currentEmotion.textContent = "face found, loading mood model...";
      } else {
        this.refs.currentEmotion.textContent = result.face_count ? "stabilizing..." : "reading mood...";
      }
    }

    const now = Date.now();
    if (
      result.face_count &&
      this.candidateEmotion &&
      this.candidateResult &&
      now - this.candidateStartedAt >= this.reactionDelayMs &&
      this.candidateEmotion !== this.stableEmotion
    ) {
      this._applyStableResult(this.candidateResult);
      this.latestMetrics = this._deriveMetrics(this.candidateResult);
      this._renderMetrics();
    }

    if (this.resultCount % 25 === 0) {
      this.refreshChallenges?.();
    }
  }

  async toggleCamera() {
    if (this.cameraPaused) {
      await this._ensureStream();
      this.cameraPaused = false;
      this._startTimers();
      return this.cameraPaused;
    }
    this.cameraPaused = true;
    window.clearInterval(this.emitTimer);
    if (this.stream) {
      this.stream.getTracks().forEach((track) => track.stop());
      this.stream = null;
      this.video.srcObject = null;
    }
    this.overlay.clear();
    return this.cameraPaused;
  }

  toggleHistoryVisibility() {
    this.historyHidden = !this.historyHidden;
    this.refs.historyChips.style.display = this.historyHidden ? "none" : "flex";
    return this.historyHidden;
  }

  toggleMirror(enabled) {
    this.video.classList.toggle("mirrored", enabled);
    this.overlayCanvas.classList.toggle("mirrored", enabled);
  }

  async toggleFullscreen(container) {
    if (!document.fullscreenElement) {
      await container.requestFullscreen?.();
    } else {
      await document.exitFullscreen?.();
    }
  }

  stop() {
    window.clearInterval(this.emitTimer);
    window.clearInterval(this.fpsTimer);
    if (this.stream) {
      this.stream.getTracks().forEach((track) => track.stop());
      this.stream = null;
      this.video.srcObject = null;
    }
  }
}
