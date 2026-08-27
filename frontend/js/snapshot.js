export class SnapshotController {
  constructor({ video, overlayCanvas, galleryEl, modalEl }) {
    this.video = video;
    this.overlayCanvas = overlayCanvas;
    this.galleryEl = galleryEl;
    this.modalEl = modalEl;
    this.items = [];
  }

  _drawVisibleVideo(ctx, canvas) {
    const sourceWidth = this.video?.videoWidth || 0;
    const sourceHeight = this.video?.videoHeight || 0;
    if (!sourceWidth || !sourceHeight) {
      return false;
    }

    const targetWidth = canvas.width;
    const targetHeight = canvas.height;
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

    ctx.clearRect(0, 0, targetWidth, targetHeight);
    ctx.drawImage(this.video, sx, sy, sw, sh, 0, 0, targetWidth, targetHeight);
    return true;
  }

  restoreSnapshots(items = []) {
    items.forEach((item) =>
      this.appendThumbnail(
        item.path || `/snapshots/${encodeURIComponent(item.filename)}`,
        item.emotion || "neutral",
        item.download_path || `${item.path || `/snapshots/${encodeURIComponent(item.filename)}`}?download=1`,
      ),
    );
  }

  async takeSnapshot(currentEmotion, sessionId) {
    if (!this.video?.videoWidth) {
      return null;
    }
    const canvas = document.createElement("canvas");
    canvas.width = this.overlayCanvas?.width || 640;
    canvas.height = this.overlayCanvas?.height || 480;
    const ctx = canvas.getContext("2d");
    if (!this._drawVisibleVideo(ctx, canvas)) {
      return null;
    }
    if (this.overlayCanvas) {
      ctx.drawImage(this.overlayCanvas, 0, 0, canvas.width, canvas.height);
    }

    const frame = canvas.toDataURL("image/jpeg", 0.85);
    const response = await fetch("/snapshot", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ frame, emotion: currentEmotion, session_id: sessionId }),
    });
    if (!response.ok) {
      return null;
    }
    const payload = await response.json();
    this.appendThumbnail(payload.path, currentEmotion, payload.download_path);
    return payload;
  }

  appendThumbnail(path, emotion, downloadPath = null) {
    if (!path || !this.galleryEl) {
      return;
    }
    this.items.unshift({ path, emotion, downloadPath: downloadPath || `${path}?download=1` });
    this.items = this.items.slice(0, 10);
    this.renderGallery();
  }

  renderGallery() {
    this.galleryEl.innerHTML = "";
    this.items.forEach((item) => {
      const thumb = document.createElement("button");
      thumb.type = "button";
      thumb.className = "snapshot-thumb";
      thumb.innerHTML = `<img src="${item.path}" alt="${item.emotion} snapshot"><span>${item.emotion}</span>`;
      thumb.addEventListener("click", () => this.openModal(item));
      this.galleryEl.appendChild(thumb);
    });
  }

  openModal(item) {
    if (!this.modalEl) {
      return;
    }
    this.modalEl.innerHTML = `
      <div class="modal-card">
        <div class="page-topbar">
          <h2>${item.emotion} snapshot</h2>
          <button type="button" class="ghost-button" data-close>Close</button>
        </div>
        <a href="${item.path}" target="_blank" rel="noopener">
          <img src="${item.path}" alt="${item.emotion} snapshot enlarged" style="width:100%; max-height:520px; object-fit:contain; border-radius:20px; border:1px solid var(--border);">
        </a>
        <div class="modal-actions" style="margin-top:18px;">
          <a class="action-button primary" href="${item.downloadPath}" target="_blank" rel="noopener">Download</a>
        </div>
      </div>
    `;
    this.modalEl.classList.add("open");
    this.modalEl.querySelector("[data-close]")?.addEventListener("click", () => this.closeModal());
  }

  closeModal() {
    this.modalEl?.classList.remove("open");
  }
}
