"""Application-wide configuration and constants."""
import os

APP_NAME = "ExamPro"
APP_SUBTITLE = "WAEC • NECO • UTME Practice"
APP_TAGLINE = "Prepare smarter. Practice better."
APP_VERSION = "1.0.0"

# ---- Paths -----------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
STYLES_DIR = os.path.join(BASE_DIR, "styles")

# Local, writable app-data directory (DB + logs live outside the read-only
# install location so the app works even when installed system-wide).
APP_DATA_DIR = os.path.join(os.path.expanduser("~"), ".exampro")
os.makedirs(APP_DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(APP_DATA_DIR, "exampro.db")
DB_URL = f"sqlite:///{DB_PATH}"
LOG_PATH = os.path.join(APP_DATA_DIR, "exampro.log")

SAMPLE_QUESTIONS_PATH = os.path.join(DATA_DIR, "sample_data", "questions.json")

# ---- Demo account ------------------------------------------------------
DEMO_EMAIL = "demo@exampro.local"
DEMO_PASSWORD = "Demo@12345"
DEMO_NAME = "Adaeze Okonkwo"

# ---- Domain constants ---------------------------------------------------
EXAMINATIONS = ["WAEC", "NECO", "UTME", "Mixed Practice"]

STUDY_GOALS = [
    "Pass my examination",
    "Improve my score",
    "Practice daily",
    "Prepare for university admission",
    "Master difficult subjects",
]

DAILY_TARGETS = [10, 20, 30, 50, 100]

DIFFICULTIES = ["Easy", "Medium", "Hard"]

SUBJECT_CATEGORIES = {
    "Science": ["Mathematics", "Biology", "Chemistry", "Physics", "Agricultural Science"],
    "Commercial": ["Economics", "Accounting", "Commerce", "Financial Accounting"],
    "Arts": ["Government", "Literature-in-English", "CRS", "History"],
    "Languages": ["English Language", "Yoruba", "Igbo", "Hausa"],
}

ALL_SUBJECTS = [s for subs in SUBJECT_CATEGORIES.values() for s in subs]

# Always required regardless of the student's chosen combination — cannot
# be deselected during onboarding and is guaranteed present in every
# student's active-subject profile.
MANDATORY_SUBJECTS = ["English Language", "Mathematics"]

MOCK_EXAM_BLUEPRINTS = {
    "UTME": {"duration_minutes": 120, "questions": 180,
             "subjects": ["English Language", "Mathematics", "Physics", "Chemistry"]},
    "WAEC": {"duration_minutes": 150, "questions": 100,
             "subjects": ["Mathematics", "English Language", "Biology", "Chemistry"]},
    "NECO": {"duration_minutes": 150, "questions": 100,
             "subjects": ["Mathematics", "English Language", "Physics", "Economics"]},
    "Mixed Practice": {"duration_minutes": 90, "questions": 60,
                        "subjects": ["Mathematics", "English Language", "Biology"]},
}

WINDOW_MIN_WIDTH = 1180
WINDOW_MIN_HEIGHT = 700
SIDEBAR_EXPANDED_WIDTH = 250
SIDEBAR_COLLAPSED_WIDTH = 76
