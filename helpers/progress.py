"""Progress message that refreshes itself every INTERVAL seconds."""
import asyncio
import contextlib
import logging
import time

from cbgram import enums
from cbgram.errors import FloodWait, MessageNotModified

INTERVAL = 7
logger = logging.getLogger(__name__)


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.2f} {unit}"
        n /= 1024


def human_time(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}h {m}m {s}s" if h else f"{m}m {s}s" if m else f"{s}s"


async def safe_edit(message, text: str):
    try:
        await message.edit_text(text, parse_mode=enums.ParseMode.HTML)
    except MessageNotModified:
        pass
    except FloodWait as e:
        await asyncio.sleep(e.value)
    except Exception:
        logger.warning("Could not edit status message", exc_info=True)


class Progress:
    """
    The transfer callback only records byte counts. A separate task edits the
    message on a fixed timer, so updates arrive every 7s however often (or
    rarely) the library calls back.

        async with Progress(msg, "📥 Downloading", "Download", size) as p:
            await client.download_media(..., progress=p.update)
    """

    def __init__(self, message, title: str, speed_label: str, total: int):
        self.message = message
        self.title = title
        self.speed_label = speed_label
        self.current = 0
        self.total = total
        self._task = None

    async def update(self, current: int, total: int):
        self.current = current
        self.total = total or self.total

    def render(self, speed: float) -> str:
        ratio = min(self.current / self.total, 1) if self.total else 0
        filled = int(ratio * 12)
        eta = human_time((self.total - self.current) / speed) if speed > 0 and self.total else "-"
        return (
            f"<b>{self.title}</b>\n"
            f"<code>[{'█' * filled}{'░' * (12 - filled)}]</code> {ratio * 100:.1f}%\n\n"
            f"Done: {human_size(self.current)} / {human_size(self.total)}\n"
            f"{self.speed_label} speed: {human_size(speed)}/s\n"
            f"ETA: {eta}"
        )

    async def _loop(self):
        last_bytes, last_time = 0, time.monotonic()
        await safe_edit(self.message, self.render(0))
        while True:
            await asyncio.sleep(INTERVAL)
            now, done = time.monotonic(), self.current
            speed = max(done - last_bytes, 0) / (now - last_time)
            last_bytes, last_time = done, now
            await safe_edit(self.message, self.render(speed))

    async def __aenter__(self):
        self._task = asyncio.create_task(self._loop())
        return self

    async def __aexit__(self, *exc):
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
