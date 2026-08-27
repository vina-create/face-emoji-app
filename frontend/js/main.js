import { AccessibilityController } from "./accessibility.js";
import { CameraController } from "./camera.js";
import { ChatWidget } from "./chat_widget.js";
import { EmojiOverlay } from "./emoji_overlay.js";
import { GamificationController } from "./gamification.js";
import { registerKeyboardShortcuts, renderShortcutLegend } from "./keyboard_shortcuts.js";
import { MoodMusicController } from "./mood_music.js";
import { SnapshotController } from "./snapshot.js";
import { SessionSummaryController } from "./session_summary.js";
import { cycleTheme, restoreTheme, switchTheme } from "./theme.js";
import { TrendChart } from "./trend_chart.js";

export const FRAME_INTERVAL_MS = 200;

const state = {
  sessionId: null,
  sessionStartedAt: null,
  currentEmotion: "neutral",
  currentConfidence: 0,
  musicEnabled: true,
  mirrored: true,
  autoSnapEnabled: false,
};

async function jsonFetch(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json();
}

document.addEventListener("DOMContentLoaded", async () => {
  restoreTheme();

  const refs = {
    socketIndicator: document.getElementById("socket-indicator"),
    fpsCount: document.getElementById("fps-count"),
    sessionTimer: document.getElementById("session-timer"),
    currentEmotion: document.getElementById("current-emotion"),
    currentConfidence: document.getElementById("current-confidence"),
    currentConfidenceBar: document.getElementById("current-confidence-bar"),
    dominantEmoji: document.getElementById("dominant-emoji"),
    dominantLabel: document.getElementById("dominant-label"),
    dominantMeta: document.getElementById("dominant-meta"),
    liveScanEmotion: document.getElementById("live-scan-emotion"),
    stabilityScore: document.getElementById("stability-score"),
    avgConfidence: document.getElementById("avg-confidence"),
    reactionCooldown: document.getElementById("reaction-cooldown"),
    holdDuration: document.getElementById("hold-duration"),
    signalQuality: document.getElementById("signal-quality"),
    estimatedAccuracy: document.getElementById("estimated-accuracy"),
    estimatedPrecision: document.getElementById("estimated-precision"),
    estimatedRecall: document.getElementById("estimated-recall"),
    f1Score: document.getElementById("f1-score"),
    processingLatency: document.getElementById("processing-latency"),
    timelineStatus: document.getElementById("timeline-status"),
    moodTimeline: document.getElementById("mood-timeline"),
    expressionCounts: document.getElementById("expression-counts"),
    totalExpressionCount: document.getElementById("total-expression-count"),
    streakCount: document.getElementById("streak-count"),
    streakInline: document.getElementById("streak-count-inline"),
    streakProgress: document.getElementById("streak-progress"),
    historyChips: document.getElementById("emotion-history"),
    faceCount: document.getElementById("face-count"),
    moodOfHour: document.getElementById("mood-of-hour"),
    switchCount: document.getElementById("switch-count"),
    challengeList: document.getElementById("challenge-list"),
    badgeShelf: document.getElementById("badge-shelf"),
    toastStack: document.getElementById("toast-stack"),
    streakBadge: document.getElementById("streak-badge"),
    liveRegion: document.getElementById("sr-live"),
  };

  const video = document.getElementById("webcam");
  const overlayCanvas = document.getElementById("overlay-canvas");
  const trendCanvas = document.getElementById("trend-chart");
  const distributionContainer = document.getElementById("distribution-bars");
  const chatLog = document.getElementById("chat-log");
  const chatInput = document.getElementById("chat-input");
  const chatSend = document.getElementById("chat-send");
  const chatClear = document.getElementById("chat-clear");
  const snapshotGallery = document.getElementById("snapshot-gallery");
  const snapshotModal = document.getElementById("snapshot-modal");
  const summaryModal = document.getElementById("summary-modal");
  const videoPanel = document.getElementById("video-panel");
  const themeSelect = document.getElementById("theme-select");
  const musicToggle = document.getElementById("music-toggle");
  const footerMusicToggle = document.getElementById("footer-music-toggle");
  const cameraToggle = document.getElementById("camera-toggle");
  const mirrorToggle = document.getElementById("mirror-toggle");
  const fullscreenToggle = document.getElementById("fullscreen-toggle");
  const autoSnapToggle = document.getElementById("auto-snap-toggle");
  const snapshotButton = document.getElementById("snapshot-button");
  const endSessionButton = document.getElementById("end-session-button");

  themeSelect.value = document.documentElement.getAttribute("data-theme") || "dark";

  const socket = io();
  const overlay = new EmojiOverlay(overlayCanvas);
  const trendChart = new TrendChart(trendCanvas, distributionContainer);
  const chatWidget = new ChatWidget({ logEl: chatLog, inputEl: chatInput, sendButton: chatSend, clearButton: chatClear });
  const gamification = new GamificationController({
    challengeListEl: refs.challengeList,
    badgeShelfEl: refs.badgeShelf,
    toastStackEl: refs.toastStack,
    streakBadgeEl: refs.streakBadge,
  });
  const accessibility = new AccessibilityController({
    liveRegion: refs.liveRegion,
    currentEmotionEl: refs.currentEmotion,
    chartCanvas: trendCanvas,
    chatLog,
    video,
  });
  const moodMusic = new MoodMusicController();
  const snapshotController = new SnapshotController({
    video,
    overlayCanvas,
    galleryEl: snapshotGallery,
    modalEl: snapshotModal,
  });
  const summaryController = new SessionSummaryController(summaryModal);
  let analysisMonitorTimer = null;

  function showUiError(message) {
    if (refs.currentEmotion) {
      refs.currentEmotion.textContent = message;
    }
    if (refs.dominantLabel) {
      refs.dominantLabel.textContent = "OFFLINE";
    }
    if (refs.dominantMeta) {
      refs.dominantMeta.textContent = "Fix the issue and retry";
    }
    if (refs.socketIndicator) {
      refs.socketIndicator.classList.remove("live");
      const label = refs.socketIndicator.querySelector(".status-label");
      if (label) {
        label.textContent = "Issue";
      }
      refs.socketIndicator.title = message;
    }
  }

  async function refreshAnalysisStatus() {
    try {
      const status = await jsonFetch("/analysis/status");
      camera.setAnalysisStatus(status);
      return status;
    } catch (error) {
      console.error("Failed to fetch analysis status", error);
      camera.setAnalysisStatus({ warmup_in_progress: false, face_detection_ready: false, emotion_model_ready: false });
      return null;
    }
  }

  async function ensureAnalysisWarmup() {
    try {
      await jsonFetch("/analysis/warmup", { method: "POST" });
    } catch (error) {
      console.error("Failed to start analysis warmup", error);
    }

    window.clearInterval(analysisMonitorTimer);
    await refreshAnalysisStatus();
    analysisMonitorTimer = window.setInterval(async () => {
      const status = await refreshAnalysisStatus();
      if (status?.emotion_model_ready) {
        window.clearInterval(analysisMonitorTimer);
      }
    }, 1200);
  }

  async function refreshChallenges() {
    try {
      const payload = await jsonFetch("/challenges");
      gamification.updateChallengeList(payload.challenges || []);
      gamification.setExistingBadges(payload.session_badges || payload.earned_badges || []);
    } catch (error) {
      console.error("Failed to refresh challenges", error);
    }
  }

  const camera = new CameraController({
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
    onResult: (result) => {
      state.currentEmotion = result.dominant || "neutral";
      state.currentConfidence = result.confidence || 0;
      if (state.autoSnapEnabled && state.sessionId) {
        void snapshotController.takeSnapshot(state.currentEmotion, state.sessionId);
      }
    },
  });

  let timerInterval = null;

  function startTimer(startedAt) {
    window.clearInterval(timerInterval);
    const start = new Date(startedAt);
    timerInterval = window.setInterval(() => {
      const elapsed = Math.max(0, Date.now() - start.getTime());
      const seconds = Math.floor(elapsed / 1000);
      const hours = String(Math.floor(seconds / 3600)).padStart(2, "0");
      const minutes = String(Math.floor((seconds % 3600) / 60)).padStart(2, "0");
      const secs = String(seconds % 60).padStart(2, "0");
      refs.sessionTimer.textContent = `${hours}:${minutes}:${secs}`;
    }, 1000);
  }

  async function startSession() {
    void ensureAnalysisWarmup();
    const payload = await jsonFetch("/session/start", { method: "POST" });
    state.sessionId = payload.session_id;
    state.sessionStartedAt = payload.started_at;
    startTimer(payload.started_at);
    try {
      await camera.start(payload.session_id);
    } catch (error) {
      console.error("Camera startup failed", error);
      showUiError("Camera blocked or unavailable");
      return;
    }
    await refreshChallenges();
  }

  async function endSession() {
    if (!state.sessionId) {
      try {
        await startSession();
      } catch (error) {
        console.error("Failed to start session", error);
        showUiError("Session could not start");
      }
      return;
    }
    const summary = await jsonFetch("/session/end", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.sessionId }),
    });
    window.clearInterval(timerInterval);
    camera.stop();
    const challengePayload = await jsonFetch("/challenges");
    summaryController.showSummaryModal(summary, challengePayload.session_badges || [], state.sessionId, startSession);
    state.sessionId = null;
  }

  themeSelect.addEventListener("change", (event) => switchTheme(event.target.value));
  document.addEventListener("themechange", ({ detail }) => {
    themeSelect.value = detail.theme;
  });

  musicToggle.addEventListener("click", () => {
    state.musicEnabled = moodMusic.toggle();
    musicToggle.textContent = state.musicEnabled ? "Music: ON" : "Music: OFF";
    footerMusicToggle.textContent = `🎵 Mood Music: ${state.musicEnabled ? "ON" : "OFF"}`;
  });
  footerMusicToggle.addEventListener("click", () => musicToggle.click());

  cameraToggle.addEventListener("click", async () => {
    const paused = await camera.toggleCamera();
    cameraToggle.textContent = paused ? "Resume Camera" : "Pause Camera";
  });

  mirrorToggle.addEventListener("click", () => {
    state.mirrored = !state.mirrored;
    camera.toggleMirror(state.mirrored);
    mirrorToggle.textContent = state.mirrored ? "Mirror: ON" : "Mirror: OFF";
  });
  camera.toggleMirror(state.mirrored);

  fullscreenToggle.addEventListener("click", () => camera.toggleFullscreen(videoPanel));
  autoSnapToggle.addEventListener("click", () => {
    state.autoSnapEnabled = !state.autoSnapEnabled;
    autoSnapToggle.textContent = `Auto Mood Snap: ${state.autoSnapEnabled ? "ON" : "OFF"}`;
    autoSnapToggle.classList.toggle("active", state.autoSnapEnabled);
  });
  snapshotButton.addEventListener("click", () => snapshotController.takeSnapshot(state.currentEmotion, state.sessionId));
  endSessionButton.addEventListener("click", () => endSession());

  renderShortcutLegend(document.getElementById("shortcut-legend"));
  registerKeyboardShortcuts({
    takeSnapshot: () => snapshotController.takeSnapshot(state.currentEmotion, state.sessionId),
    clearChat: () => chatWidget.clearChat(),
    toggleMusic: () => musicToggle.click(),
    cycleTheme: () => cycleTheme(),
    toggleSession: () => endSession(),
    toggleHistory: () => camera.toggleHistoryVisibility(),
    closeModals: () => {
      snapshotController.closeModal();
      summaryController.close();
    },
    openDashboard: () => window.open("/pages/dashboard.html", "_blank"),
  });

  try {
    await startSession();
  } catch (error) {
    console.error("Application startup failed", error);
    showUiError("Backend unavailable");
  }
});
