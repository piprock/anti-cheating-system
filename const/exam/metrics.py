"""
Exam, Audio, Gaze Tracking, and Cache Constants.
"""

# Audio / Whisper
AUDIO_SAMPLE_RATE: int = 16000
DEFAULT_RECORD_DURATION_SEC: int = 5

# Gaze tracking
GAZE_DEFAULT_THRESH: int = 170
GAZE_CENTER_SCALE_FACTOR: float = 1.3
GAZE_MAX_SAMPLES: int = 60
GAZE_CALIBRATION_MIN_SAMPLES: int = 20
GAZE_PENALTY_THRESHOLD_PCT: float = 35.0
GAZE_CAPTURE_INTERVAL_MS: int = 350  # keep in sync with GAZE_CONFIG.CAPTURE_INTERVAL in main.js
GAZE_MIN_EYE_WIDTH_PX: int = 16  # smaller eyes (student too far away) cannot be classified
GAZE_MIN_COVERAGE_PCT: float = 50.0  # below this share of received frames gaze data is unreliable

# Exam / Grading
PLAGIARISM_PENALTY_THRESHOLD: int = 20
GRADE_BANDS: tuple[tuple[int, int], ...] = (
    (90, 5),
    (75, 4),
    (60, 3),
    (40, 2),
    (0, 1),  # fallback
)

# Cache timeouts (seconds)
EXAM_STATE_TIMEOUT: int = 3600
GAZE_STATE_TIMEOUT: int = 3600
CHAT_HISTORY_TIMEOUT: int = 7200

__all__ = [
    "AUDIO_SAMPLE_RATE",
    "DEFAULT_RECORD_DURATION_SEC",
    "GAZE_DEFAULT_THRESH",
    "GAZE_CENTER_SCALE_FACTOR",
    "GAZE_MAX_SAMPLES",
    "GAZE_CALIBRATION_MIN_SAMPLES",
    "GAZE_PENALTY_THRESHOLD_PCT",
    "GAZE_CAPTURE_INTERVAL_MS",
    "GAZE_MIN_COVERAGE_PCT",
    "GAZE_MIN_EYE_WIDTH_PX",
    "PLAGIARISM_PENALTY_THRESHOLD",
    "GRADE_BANDS",
    "EXAM_STATE_TIMEOUT",
    "GAZE_STATE_TIMEOUT",
    "CHAT_HISTORY_TIMEOUT",
]
