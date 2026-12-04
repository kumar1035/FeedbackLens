import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or "dev-only-not-secret"
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "reviews",
]
MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {"default": dj_database_url.config(default="sqlite:///" + str(BASE_DIR / "db.sqlite3"))}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
REST_FRAMEWORK = {"UNAUTHENTICATED_USER": None}

# --- LLM (Gemini) ---------------------------------------------------------
# The key is only read on the server (backend + worker). It is never sent to React.
# The app must still start when no key is set; the worker then waits and the UI shows a message.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
LLM_MODEL = os.environ.get("LLM_MODEL", "").strip() or "gemini-2.5-flash"
LLM_CONFIGURED = bool(GEMINI_API_KEY)
LLM_BATCH_SIZE = int(os.environ.get("LLM_BATCH_SIZE", "20"))      # reviews per Gemini call
LLM_CONCURRENCY = int(os.environ.get("LLM_CONCURRENCY", "3"))     # parallel Gemini calls

# Optional secondary model: CardiffNLP RoBERTa overall sentiment (needs torch + transformers).
ENABLE_ROBERTA = os.environ.get("ENABLE_ROBERTA", "0") == "1"
