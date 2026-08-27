export class GamificationController {
  constructor({ challengeListEl, badgeShelfEl, toastStackEl, streakBadgeEl }) {
    this.challengeListEl = challengeListEl;
    this.badgeShelfEl = badgeShelfEl;
    this.toastStackEl = toastStackEl;
    this.streakBadgeEl = streakBadgeEl;
    this.earnedBadges = [];
    this.claimedIds = new Set();
    this.happyCombo = 0;
  }

  setExistingBadges(badges = []) {
    this.earnedBadges = badges;
    badges.forEach((badge) => this.claimedIds.add(badge.id));
    this._renderBadges();
  }

  async check_completed(challengeIds = []) {
    for (const challengeId of challengeIds) {
      if (this.claimedIds.has(challengeId)) {
        continue;
      }
      const response = await fetch("/challenges/claim", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ challenge_id: challengeId }),
      });
      if (!response.ok) {
        continue;
      }
      const badge = await response.json();
      this.claimedIds.add(challengeId);
      this.earnedBadges.unshift(badge);
      this.showBadgeToast(badge);
      this._renderBadges();
    }
  }

  showBadgeToast(challenge) {
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.innerHTML = `<strong>🏆 Badge Unlocked: ${challenge.title}!</strong><div>${challenge.description}</div>`;
    this.toastStackEl?.appendChild(toast);
    window.setTimeout(() => toast.remove(), 4000);
  }

  updateChallengeList(challenges = []) {
    if (!this.challengeListEl) {
      return;
    }
    this.challengeListEl.innerHTML = "";
    challenges.forEach((challenge) => {
      const percent = Math.round(((challenge.progress || 0) / (challenge.target || 1)) * 100);
      const card = document.createElement("div");
      card.className = `challenge-card ${challenge.completed ? "completed" : ""}`;
      card.innerHTML = `
        <div class="challenge-meta">
          <strong>${challenge.title}</strong>
          <span>${challenge.completed ? "✅" : "🔒"}</span>
        </div>
        <p>${challenge.desc}</p>
        <div class="challenge-progress"><span style="width:${Math.min(percent, 100)}%; background:var(--accent);"></span></div>
        <div class="challenge-meta">
          <span>${challenge.progress}/${challenge.target}</span>
          <span>${percent}%</span>
        </div>
      `;
      this.challengeListEl.appendChild(card);
    });
  }

  _renderBadges() {
    if (!this.badgeShelfEl) {
      return;
    }
    this.badgeShelfEl.innerHTML = "";
    this.earnedBadges.slice(0, 12).forEach((badge) => {
      const item = document.createElement("div");
      item.className = "badge-item";
      item.innerHTML = `
        <div class="badge-icon">${badge.svg_data}</div>
        <span>${badge.title}</span>
      `;
      this.badgeShelfEl.appendChild(item);
    });
  }

  showStreakBadge(emotion, count) {
    if (!this.streakBadgeEl || count < 5) {
      return;
    }
    this.streakBadgeEl.innerHTML = `<span>${emotion === "happy" ? "😄" : "🔥"}</span><strong>× ${count} STREAK!</strong>`;
    this.streakBadgeEl.classList.add("visible");
    window.clearTimeout(this.streakTimeout);
    this.streakTimeout = window.setTimeout(() => this.streakBadgeEl.classList.remove("visible"), 2000);
  }

  confettiExplosion() {
    if (window.confetti) {
      window.confetti({
        particleCount: 120,
        spread: 90,
        origin: { x: 0.5, y: 0.45 },
      });
    }
  }

  showBadgeToast(challenge) {
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.innerHTML = `<strong>\u{1F3C6} Badge Unlocked: ${challenge.title}!</strong><div>${challenge.description}</div>`;
    this.toastStackEl?.appendChild(toast);
    window.setTimeout(() => toast.remove(), 4000);
  }

  updateChallengeList(challenges = []) {
    if (!this.challengeListEl) {
      return;
    }
    this.challengeListEl.innerHTML = "";
    challenges.forEach((challenge) => {
      const percent = Math.round(((challenge.progress || 0) / (challenge.target || 1)) * 100);
      const card = document.createElement("div");
      card.className = `challenge-card ${challenge.completed ? "completed" : ""}`;
      card.innerHTML = `
        <div class="challenge-meta">
          <strong>${challenge.title}</strong>
          <span>${challenge.completed ? "\u2714" : "\u{1F512}"}</span>
        </div>
        <p>${challenge.desc}</p>
        <div class="challenge-progress"><span style="width:${Math.min(percent, 100)}%; background:var(--accent);"></span></div>
        <div class="challenge-meta">
          <span>${challenge.progress}/${challenge.target}</span>
          <span>${percent}%</span>
        </div>
      `;
      this.challengeListEl.appendChild(card);
    });
  }

  showStreakBadge(emotion, count) {
    if (!this.streakBadgeEl || count < 5) {
      return;
    }
    this.streakBadgeEl.innerHTML = `<span>${emotion === "happy" ? "\u{1F604}" : "\u{1F525}"}</span><strong>\u00D7 ${count} STREAK!</strong>`;
    this.streakBadgeEl.classList.add("visible");
    window.clearTimeout(this.streakTimeout);
    this.streakTimeout = window.setTimeout(() => this.streakBadgeEl.classList.remove("visible"), 2000);
  }

  handleConfidenceCelebration(emotion, confidence) {
    if (emotion === "happy" && confidence > 0.85) {
      this.happyCombo += 1;
      if (this.happyCombo >= 3) {
        this.confettiExplosion();
        this.happyCombo = 0;
      }
    } else {
      this.happyCombo = 0;
    }
  }
}
