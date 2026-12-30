"""File name, thumbnail and metadata helpers."""
import logging
import os
import re

from hachoir.metadata import extractMetadata
from hachoir.parser import createParser
from PIL import Image

from config import DOWNLOAD_DIR, THUMB_SOURCE

logger = logging.getLogger(__name__)

VIDEO_EXT = {".mp4", ".mkv", ".mov", ".webm", ".m4v", ".avi"}
AUDIO_EXT = {".mp3", ".m4a", ".flac", ".ogg", ".opus", ".wav", ".aac"}
PHOTO_EXT = {".jpg", ".jpeg", ".png"}
PHOTO_LIMIT = 10 * 1024 * 1024


def clean_name(raw: str):
    """Return a safe file name that has an extension, or None."""
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", raw.strip()).lstrip(". ")
    stem, ext = os.path.splitext(name)
    if not stem or not re.fullmatch(r"\.[A-Za-z0-9]{1,10}", ext):
        return None
    # Linux limits names to 255 BYTES; leave room for temporary suffixes.
    return name if len(name.encode()) <= 200 else None


def media_kind(name: str, size: int) -> str:
    """What 'Media' means for this file."""
    ext = os.path.splitext(name)[1].lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in PHOTO_EXT and size <= PHOTO_LIMIT:
        return "photo"
    return "document"


def get_thumbnail():
    """
    Telegram wants a JPEG, max 320px and under 200 KB, so convert the PNG.
    Returns None if img/thumbnail.png is missing or broken.
    """
    if not os.path.isfile(THUMB_SOURCE):
        return None
    target = os.path.join(DOWNLOAD_DIR, "thumb.jpg")
    if os.path.isfile(target) and os.path.getmtime(target) >= os.path.getmtime(THUMB_SOURCE):
        return target
    try:
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        with Image.open(THUMB_SOURCE) as img:
            rgba = img.convert("RGBA")
            flat = Image.new("RGB", rgba.size, "white")
            flat.paste(rgba, mask=rgba.getchannel("A"))
            flat.thumbnail((320, 320))
            flat.save(target, "JPEG", quality=85)
        return target
    except Exception:
        logger.exception("Could not prepare thumbnail")
        return None


def probe(path: str) -> dict:
    """Best-effort duration/width/height so videos don't show as 0:00."""
    info = {}
    try:
        parser = createParser(path)
        if not parser:
            return info
        with parser:
            meta = extractMetadata(parser)
        if not meta:
            return info
        if meta.has("duration"):
            info["duration"] = int(meta.get("duration").total_seconds())
        for group in [meta, *getattr(meta, "_MultipleMetadata__groups", [])]:
            for key in ("width", "height"):
                if key not in info and group.has(key):
                    info[key] = group.get(key)
    except Exception:
        logger.warning("Metadata read failed for %s", path, exc_info=True)
    return info
