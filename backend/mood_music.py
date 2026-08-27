from __future__ import annotations

MOOD_MUSIC = {
    "happy": "cheerful_loop.mp3",
    "sad": "rainy_day_loop.mp3",
    "angry": "tense_beat_loop.mp3",
    "surprise": "quirky_sting.mp3",
    "fear": "eerie_ambient.mp3",
    "disgust": "weird_bass_loop.mp3",
    "neutral": "calm_ambient_loop.mp3",
}


def get_track(emotion: str) -> str:
    return MOOD_MUSIC.get(emotion, MOOD_MUSIC["neutral"])
