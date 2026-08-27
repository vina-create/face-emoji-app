from __future__ import annotations

EMOTION_MAP = {
    "happy": {"emoji": "😄", "color": "#FFD700", "sound": "upbeat", "reaction": "😄 Haha, love the energy!"},
    "sad": {"emoji": "😢", "color": "#6699CC", "sound": "mellow", "reaction": "😢 Aw, sending you good vibes..."},
    "angry": {"emoji": "😠", "color": "#FF4444", "sound": "tense", "reaction": "😠 Whoa, deep breaths!"},
    "surprise": {"emoji": "😲", "color": "#FF9900", "sound": "sting", "reaction": "😲 No way!! Did not see that coming!"},
    "fear": {"emoji": "😨", "color": "#9966CC", "sound": "eerie", "reaction": "😨 It's okay... you've got this."},
    "disgust": {"emoji": "🤢", "color": "#66BB66", "sound": "weird", "reaction": "🤢 Oof... that bad, huh?"},
    "neutral": {"emoji": "😐", "color": "#AAAAAA", "sound": "ambient", "reaction": "😐 All quiet on the expression front."},
}

TEXT_EMOJI_KEYWORDS = {
    "😄": ["haha", "lol", "yay", "great", "awesome", "fun", "excited"],
    "🤢": ["ugh", "gross", "ew", "yuck", "nasty"],
    "😢": ["sad", "cry", "sorry", "down", "miss"],
    "😠": ["angry", "mad", "furious", "annoyed", "rage"],
    "😲": ["wow", "omg", "whoa", "no way", "surprise"],
    "😨": ["afraid", "scared", "nervous", "anxious", "panic"],
    "😐": ["meh", "fine", "okay", "whatever", "hmm"],
}

EMOTION_MAP_CLEAN = {
    "happy": {"emoji": "\U0001F604", "color": "#FFD700", "sound": "upbeat", "reaction": "\U0001F604 Haha, love the energy!"},
    "sad": {"emoji": "\U0001F622", "color": "#6699CC", "sound": "mellow", "reaction": "\U0001F622 Aw, sending you good vibes..."},
    "angry": {"emoji": "\U0001F620", "color": "#FF4444", "sound": "tense", "reaction": "\U0001F620 Whoa, deep breaths!"},
    "surprise": {"emoji": "\U0001F632", "color": "#FF9900", "sound": "sting", "reaction": "\U0001F632 No way!! Did not see that coming!"},
    "fear": {"emoji": "\U0001F628", "color": "#9966CC", "sound": "eerie", "reaction": "\U0001F628 It's okay... you've got this."},
    "disgust": {"emoji": "\U0001F922", "color": "#66BB66", "sound": "weird", "reaction": "\U0001F922 Oof... that bad, huh?"},
    "neutral": {"emoji": "\U0001F610", "color": "#AAAAAA", "sound": "ambient", "reaction": "\U0001F610 All quiet on the expression front."},
}

TEXT_EMOJI_KEYWORDS_CLEAN = {
    "\U0001F604": ["haha", "lol", "yay", "great", "awesome", "fun", "excited"],
    "\U0001F922": ["ugh", "gross", "ew", "yuck", "nasty"],
    "\U0001F622": ["sad", "cry", "sorry", "down", "miss"],
    "\U0001F620": ["angry", "mad", "furious", "annoyed", "rage"],
    "\U0001F632": ["wow", "omg", "whoa", "no way", "surprise"],
    "\U0001F628": ["afraid", "scared", "nervous", "anxious", "panic"],
    "\U0001F610": ["meh", "fine", "okay", "whatever", "hmm"],
}


def _entry(emotion: str) -> dict[str, str]:
    return EMOTION_MAP_CLEAN.get(emotion, EMOTION_MAP_CLEAN["neutral"])


def get_emoji(emotion: str) -> str:
    return _entry(emotion)["emoji"]


def get_color(emotion: str) -> str:
    return _entry(emotion)["color"]


def get_chat_reaction(emotion: str) -> str:
    return _entry(emotion)["reaction"]


def get_sound_cue(emotion: str) -> str:
    return _entry(emotion)["sound"]


def get_full_map(emotion: str) -> dict[str, str]:
    return dict(_entry(emotion))


def get_confidence_label(score: float) -> str:
    if score < 0.40:
        return "Low"
    if score < 0.75:
        return "Medium"
    return "High"


def suggest_emoji_for_text(text: str) -> str:
    lowered = text.lower()
    for emoji, keywords in TEXT_EMOJI_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            return emoji
    return "💬"
