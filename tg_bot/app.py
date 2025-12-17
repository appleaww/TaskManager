# app.py
import asyncio
import logging
import bot.handlers 
from bot.core import set_bot_commands, dp, bot

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

async def main():
    try:
        await set_bot_commands()
    except Exception as e:
        logger.exception("Не удалось установить команды бота: %s", e)

    logger.info("🤖 Бот запущен! Начинаю polling...")
    try:
        # start_polling принимает объект бота и будет блокировать до остановки
        await dp.start_polling(bot)
    finally:
        # Корректно закрываем сессию бота
        await bot.session.close()
        logger.info("Бот остановлен, сессия закрыта.")

if __name__ == "__main__":
    asyncio.run(main())
