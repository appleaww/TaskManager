import logging
from typing import Dict

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand

from config import settings  

BOT_TOKEN = settings.bot_token
AUTH_URL = settings.auth_url
BACKEND_URL = settings.backend_url

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

user_tokens: Dict[int, str] = {}

async def set_bot_commands():
    """Настройка команд меню бота"""
    commands = [
        BotCommand(command="start", description="Запустить бота"),
        BotCommand(command="help", description="Справка по командам"),
    ]
    await bot.set_my_commands(commands)
    logger.info("Bot commands set")