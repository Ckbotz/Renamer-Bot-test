import logging

from cbgram import Client

from config import ADMIN_IDS, API_HASH, API_ID, BOT_TOKEN
from webserver import run_webserver

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class RenamerBot(Client):
    def __init__(self):
        super().__init__(
            name="renamer_bot",
            api_id=API_ID,
            api_hash=API_HASH,
            bot_token=BOT_TOKEN,
            # Auto-discovers and imports every module in plugins/ on start,
            # which is what actually registers any @Client.on_message handlers.
            plugins=dict(root="plugins"),
        )

    async def start(self, *args, **kwargs):
        await super().start(*args, **kwargs)
        me = await self.get_me()
        logger.info(f"Bot started: @{me.username}")

        self._web_runner = await run_webserver()

    async def stop(self, *args, **kwargs):
        if hasattr(self, "_web_runner"):
            await self._web_runner.cleanup()
        await super().stop(*args, **kwargs)
        logger.info("Bot stopped.")


app = RenamerBot()


if __name__ == "__main__":
    if not (API_ID and API_HASH and BOT_TOKEN and ADMIN_IDS):
        raise SystemExit("Set API_ID, API_HASH, BOT_TOKEN and ADMIN_IDS")
    app.run()
