const REACTION_DELAY_MS = 2000;

const SUGGESTION_MAP = [
  { emoji: "😄", words: ["haha", "lol", "yay", "awesome", "fun"] },
  { emoji: "🤢", words: ["ugh", "gross", "ew", "nasty"] },
  { emoji: "😢", words: ["sad", "cry", "sorry", "down"] },
  { emoji: "😠", words: ["angry", "mad", "rage", "annoyed"] },
  { emoji: "😲", words: ["wow", "whoa", "omg", "no way"] },
  { emoji: "😨", words: ["scared", "afraid", "panic", "nervous"] },
];

function suggestEmoji(text) {
  const lowered = text.toLowerCase();
  const match = SUGGESTION_MAP.find((entry) => entry.words.some((word) => lowered.includes(word)));
  return match?.emoji || "💬";
}

function timestamp() {
  return new Date().toLocaleTimeString();
}

export class ChatWidget {
  constructor({ logEl, inputEl, sendButton, clearButton }) {
    this.logEl = logEl;
    this.inputEl = inputEl;
    this.sendButton = sendButton;
    this.clearButton = clearButton;
    this.messages = [];
    this.currentEmotion = "neutral";
    this.currentReaction = "😐 All quiet on the expression front.";
    this.currentEmoji = "😐";
    this.previousDominant = null;
    this.lastReactionAt = 0;
    this._bind();
    this._systemMessage("Chat ready for calmer reactions.");
  }

  _bind() {
    this.sendButton?.addEventListener("click", () => this.sendUserMessage(this.inputEl.value));
    this.clearButton?.addEventListener("click", () => this.clearChat());
    this.inputEl?.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        this.sendUserMessage(this.inputEl.value);
      }
    });
  }

  _pushMessage(message) {
    this.messages.push(message);
    if (this.messages.length > 40) {
      this.messages.shift();
    }
    this.renderChat();
  }

  _systemMessage(text) {
    this._pushMessage({ type: "ai", text, emotion: "neutral", emoji: "🧹" });
  }

  renderChat() {
    this.logEl.innerHTML = "";
    this.messages.forEach((message) => {
      const bubble = document.createElement("div");
      bubble.className = `chat-bubble ${message.type}`;
      if (message.type === "ai" && message.color) {
        bubble.style.borderLeftColor = message.color;
      }
      bubble.textContent = `[${message.time || timestamp()}] ${message.emoji || ""} ${message.text}`;
      this.logEl.appendChild(bubble);
    });
    this.logEl.scrollTop = this.logEl.scrollHeight;
  }

  setEmotionContext(emotion, reaction, emoji) {
    this.currentEmotion = emotion;
    this.currentReaction = reaction;
    this.currentEmoji = emoji;
  }

  maybeAddReaction(dominant, reaction, didChange, emoji = "😐", color = "var(--accent)") {
    const now = Date.now();
    if (!didChange || !dominant || this.previousDominant === dominant || now - this.lastReactionAt < REACTION_DELAY_MS) {
      return;
    }
    this.previousDominant = dominant;
    this.lastReactionAt = now;
    this._pushMessage({
      type: "ai",
      emoji,
      text: reaction,
      emotion: dominant,
      color,
      time: timestamp(),
    });
  }

  sendUserMessage(text) {
    const trimmed = text.trim();
    if (!trimmed) {
      return;
    }
    this._pushMessage({ type: "user", emoji: suggestEmoji(trimmed), text: trimmed, time: timestamp() });
    this.inputEl.value = "";
    const replyEmoji = suggestEmoji(trimmed) === "💬" ? this.currentEmoji : suggestEmoji(trimmed);
    window.setTimeout(() => {
      this._pushMessage({
        type: "ai",
        emoji: replyEmoji,
        text: this.currentReaction,
        emotion: this.currentEmotion,
        color: "var(--accent)",
        time: timestamp(),
      });
    }, 700);
  }

  clearChat() {
    this.messages = [];
    this.lastReactionAt = 0;
    this._systemMessage("Chat cleared cleanly.");
  }
}
