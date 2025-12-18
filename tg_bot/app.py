import asyncio
import logging
import bot.handlers 
from bot.core import set_bot_commands, dp, bot
from config import settings

lvl = logging.ERROR
if settings.logging_level == "INFO":
    lvl = logging.INFO

logging.basicConfig(
    level=lvl,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

async def main():
    try:
        await set_bot_commands()
    except Exception as e:
        logger.exception("Не удалось установить команды бота: %s", e)

    logger.info("🤖 Бот запущен! Начинаю polling...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        logger.info("Бот остановлен, сессия закрыта.")

if __name__ == "__main__":
    asyncio.run(main())