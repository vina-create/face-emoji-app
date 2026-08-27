# FaceEmoji AI

## Overview

FaceEmoji AI is a real-time facial expression analysis system built with Flask, Flask-SocketIO, OpenCV, DeepFace, FER, SQLite, ReportLab, and a vanilla JavaScript frontend. It detects up to five faces, classifies seven emotions, overlays animated emoji reactions on the live camera feed, tracks emotion trends in real time, generates session reports, and adds gamified challenges, accessibility tooling, mood-based ambient audio, snapshots, and analytics dashboards.

## Features

1. Real-time webcam face detection at 5 FPS
2. Emotion classification for happy, sad, angry, surprise, fear, disgust, and neutral
3. Emoji overlay on each detected face with animated bounding boxes
4. Animated, color-coded confidence bars per face
5. Multi-face support for up to 5 simultaneous faces
6. Real-time emotion trend chart with 7 lines
7. Live emotion distribution mini-bars
8. Chat panel with AI emoji reactions on emotion changes
9. User chat input with AI auto-replies
10. Keyword-based emoji suggestion in chat
11. 12 gamified challenges with progress tracking
12. Badge unlock toast notifications
13. Streak counter with visual progress ring
14. Confetti for repeated high-confidence happy detections
15. Temporary streak badge overlay on the video
16. All-time badge collection in the dashboard
17. UUID-based session tracking
18. Live session timer
19. End-session summary modal
20. Session summary with doughnut chart and badges
21. SQLite persistence for readings
22. Session history browser page
23. CSV export for session readings
24. PDF session report generation with ReportLab
25. Snapshot gallery with emotion labels
26. Click-to-enlarge snapshot modal and download action
27. Text-to-speech emotion announcements
28. ARIA live regions and accessibility labeling
29. Keyboard shortcuts for the major actions
30. Keyboard shortcut legend in the footer
31. Live FPS counter
32. Live/offline Socket.IO indicator
33. Dark, light, neon, and pastel themes
34. Theme persistence in localStorage
35. Theme-aware chart rendering
36. Mood-based ambient tones using Web Audio API
37. Smooth mood crossfades
38. Header and footer music toggles
39. Emotion velocity indicators
40. Dominant emotion badge with glow
41. Scrollable emotion history chips
42. Live face count badge
43. Historical analytics dashboard
44. Auto-snapshot capture on badge unlocks
45. Mood-of-the-hour stat from the latest rolling window
46. Live emotion switch counter
47. Camera pause/resume without reload
48. Mirror mode toggle
49. Fullscreen video mode
50. Dark-mode-aware chart styling

## Tech Stack

### Backend

- Python 3.10+
- Flask
- Flask-SocketIO with eventlet
- Flask-CORS
- OpenCV
- DeepFace
- FER
- SQLite via `sqlite3`
- ReportLab
- `python-dotenv`

### Frontend

- Vanilla JavaScript ES modules
- Socket.IO client
- Chart.js
- Canvas API
- Web Audio API
- SpeechSynthesis API
- canvas-confetti

## Directory Structure

```text
face-emoji-app/
├── backend/
│   ├── app.py
│   ├── auth.py
│   ├── challenge_engine.py
│   ├── config.py
│   ├── emotion_engine.py
│   ├── emoji_mapper.py
│   ├── mood_music.py
│   ├── report_generator.py
│   ├── trend_tracker.py
│   ├── websocket_handler.py
│   └── routes/
│       ├── __init__.py
│       ├── analysis.py
│       ├── challenges.py
│       ├── export.py
│       └── session.py
├── frontend/
│   ├── assets/
│   │   ├── badges/
│   │   └── sounds/
│   ├── css/
│   │   ├── animations.css
│   │   ├── overlay.css
│   │   ├── styles.css
│   │   └── themes.css
│   ├── js/
│   │   ├── accessibility.js
│   │   ├── camera.js
│   │   ├── chat_widget.js
│   │   ├── emoji_overlay.js
│   │   ├── gamification.js
│   │   ├── keyboard_shortcuts.js
│   │   ├── main.js
│   │   ├── mood_music.js
│   │   ├── session_summary.js
│   │   ├── snapshot.js
│   │   ├── theme.js
│   │   └── trend_chart.js
│   ├── pages/
│   │   ├── dashboard.html
│   │   └── history.html
│   └── index.html
├── logs/
├── exports/
├── models/
├── snapshots/
├── utils/
│   ├── csv_exporter.py
│   ├── history_store.py
│   ├── logger.py
│   ├── pdf_exporter.py
│   └── snapshot_saver.py
├── .env
├── README.md
└── requirements.txt
```

## Setup

1. Clone or unzip the project.
2. `cd face-emoji-app`
3. `python -m venv venv`
4. Activate the virtual environment.
   Windows: `venv\Scripts\activate`
   macOS/Linux: `source venv/bin/activate`
5. `pip install -r requirements.txt`
6. `python backend/app.py`
7. Open `http://localhost:5000`
8. Allow camera access. Emotion detection and overlays begin automatically.

## Keyboard Shortcuts

| Shortcut | Action |
| --- | --- |
| `S` | Save snapshot |
| `C` | Clear chat |
| `M` | Toggle mood music |
| `T` | Cycle themes |
| `E` | Start or end the session |
| `H` | Toggle history chips |
| `Escape` | Close open modal |
| `Ctrl+Shift+D` | Open analytics dashboard |

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/analyze` | Analyze a single base64 frame and return emotion results |
| `GET` | `/history?n=60` | Read the current in-memory trend history |
| `POST` | `/snapshot` | Save a snapshot for the active session |
| `GET` | `/snapshots` | List snapshot records |
| `POST` | `/session/start` | Start a fresh session and reset trackers |
| `POST` | `/session/end` | Finish a session and persist the summary |
| `GET` | `/sessions` | List historical sessions |
| `GET` | `/sessions/<session_id>` | Fetch a single historical session with readings |
| `DELETE` | `/sessions/<session_id>` | Delete a historical session |
| `GET` | `/analytics/overview` | Historical analytics payload for dashboard views |
| `GET` | `/challenges` | Current challenge progress and earned badges |
| `POST` | `/challenges/claim` | Claim a completed challenge badge |
| `GET` | `/export/csv?session_id=...` | Download a CSV export |
| `GET` | `/export/pdf?session_id=...` | Download a PDF export |
| `GET` | `/health` | Basic health check |

## Troubleshooting

- DeepFace can be slow on the first run because the model may download and warm up.
- If the camera is not found, confirm browser permissions and that no other application is holding the webcam.
- If port 5000 is already in use, change `PORT` in `.env` and restart the server.
- If your project lives in a OneDrive or non-ASCII path and SQLite reports a disk I/O error, the app will automatically fall back to a local app-data database path. You can also force one manually with `FACE_EMOJI_DB_PATH=C:\temp\face_emoji.db`.
- If OpenCV or TensorFlow installation fails on Windows, create a new virtual environment and reinstall with the latest `pip`, `setuptools`, and `wheel`.
- If the dashboard or history page appears empty, make sure you have started and completed at least one session so data is persisted into `face_emoji.db`.
