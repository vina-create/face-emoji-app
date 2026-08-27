function hexToRgba(hex, alpha = 1) {
  const safe = hex.replace("#", "");
  const value = safe.length === 3 ? safe.split("").map((c) => c + c).join("") : safe;
  const int = Number.parseInt(value, 16);
  const r = (int >> 16) & 255;
  const g = (int >> 8) & 255;
  const b = int & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function easeOutBack(t) {
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}

export class EmojiOverlay {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.faceState = new Map();
    this.animationFrame = null;
    this.activeFaces = [];
  }

  clear() {
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
  }

  _drawRoundedRect(x, y, w, h, radius, strokeStyle, lineWidth) {
    const ctx = this.ctx;
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.arcTo(x + w, y, x + w, y + h, radius);
    ctx.arcTo(x + w, y + h, x, y + h, radius);
    ctx.arcTo(x, y + h, x, y, radius);
    ctx.arcTo(x, y, x + w, y, radius);
    ctx.closePath();
    ctx.strokeStyle = strokeStyle;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }

  _drawFace(face, index, now) {
    const ctx = this.ctx;
    const key = String(face.face_index ?? index);
    const bbox = face.bbox || {};
    const x = bbox.x || 0;
    const y = bbox.y || 0;
    const w = bbox.w || 0;
    const h = bbox.h || 0;
    const previous = this.faceState.get(key) || {
      emotion: face.emotion,
      confidence: face.confidence,
      displayedConfidence: face.confidence,
      changedAt: now,
    };
    if (previous.emotion !== face.emotion) {
      previous.changedAt = now;
    }
    previous.emotion = face.emotion;
    previous.displayedConfidence += (face.confidence - previous.displayedConfidence) * 0.35;
    previous.confidence = face.confidence;
    this.faceState.set(key, previous);

    const accent = face.color || "#6C63FF";
    const glow = hexToRgba(accent, 0.25);
    this._drawRoundedRect(x - 2, y - 2, w + 4, h + 4, 14, glow, 4);
    this._drawRoundedRect(x, y, w, h, 14, accent, 2);

    const elapsed = Math.min(1, (now - previous.changedAt) / 220);
    const scale = previous.changedAt === now ? 0 : easeOutBack(elapsed);
    ctx.save();
    ctx.translate(x + w / 2, y - 12);
    ctx.scale(scale || 1, scale || 1);
    ctx.font = "52px system-ui";
    ctx.textAlign = "center";
    ctx.fillText(face.emoji, 0, 0);
    ctx.restore();

    const confidencePct = Math.round(previous.displayedConfidence * 100);
    const barWidth = Math.max(0, Math.min(w, w * previous.displayedConfidence));
    const barY = y + h + 8;
    const barColor = previous.displayedConfidence > 0.7 ? "#56d364" : previous.displayedConfidence > 0.4 ? "#f4bf4f" : "#ff5b5b";
    ctx.fillStyle = "rgba(255,255,255,0.12)";
    ctx.beginPath();
    ctx.roundRect(x, barY, w, 6, 3);
    ctx.fill();
    ctx.fillStyle = barColor;
    ctx.beginPath();
    ctx.roundRect(x, barY, barWidth, 6, 3);
    ctx.fill();

    ctx.fillStyle = "rgba(0,0,0,0.55)";
    ctx.font = "bold 13px system-ui";
    ctx.strokeStyle = "rgba(0,0,0,0.55)";
    ctx.lineWidth = 4;
    const label = `${face.emotion} (${confidencePct}%)`;
    ctx.strokeText(label, x + 2, barY + 22);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(label, x + 2, barY + 22);
  }

  render(faces) {
    this.activeFaces = Array.isArray(faces) ? faces : [];
    const renderFrame = (timestamp) => {
      this.clear();
      this.activeFaces.forEach((face, index) => this._drawFace(face, index, timestamp));
      this.animationFrame = requestAnimationFrame(renderFrame);
    };
    if (this.animationFrame) {
      cancelAnimationFrame(this.animationFrame);
    }
    this.animationFrame = requestAnimationFrame(renderFrame);
  }
}
