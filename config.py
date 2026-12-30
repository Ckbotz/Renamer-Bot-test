"""Configuration - read from environment variables."""
import os

API_ID = int(os.environ.get("API_ID", 0))
API_HASH = os.environ.get("API_HASH", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

# Space or comma separated: "111111111,222222222"
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").replace(",", " ").split()]

PORT = int(os.environ.get("PORT", 8080))
MAX_JOBS = max(1, int(os.environ.get("MAX_JOBS", 1)))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
THUMB_SOURCE = os.path.join(BASE_DIR, "img", "thumbnail.png")
