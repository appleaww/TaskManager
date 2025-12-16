import logging
from typing import Dict
from config import settings
from aiogram import Bot, Dispatcher

BOT_TOKEN = settings.bot_token
AUTH_URL = settings.auth_url
BACKEND_URL = settings.backend_url

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

user_tokens: Dict[int, str] = {}
