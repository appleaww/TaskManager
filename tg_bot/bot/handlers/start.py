import logging
from aiogram import types
from aiogram.filters import Command
from bot.core import dp

logger = logging.getLogger(__name__)


if not logger.handlers:
    from logging.handlers import RotatingFileHandler
    import os
    

    if not os.path.exists('logs'):
        os.makedirs('logs')
    

    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
  
    file_handler = RotatingFileHandler(
        'logs/bot_commands.log',
        maxBytes=10485760,  
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)
    

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)
    

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.setLevel(logging.INFO)



@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Начало работы"""
    user_id = message.from_user.id
    username = message.from_user.username or "Без имени пользователя"
    
    # Логируем вызов команды start
    logger.info(f"Пользователь {user_id} (@{username}) запустил бота командой /start")
    
    await message.answer(
        "🤖 <b>Бот для управления задачами</b>\n\n"
        "👤 <b>Регистрация:</b> /register\n"
        "🔐 <b>Войти:</b>/login<code> логин пароль</code>\n"
        "✍️ <b>Добавить задачу:</b> <code>/add_task имя | описание</code>\n"
        "🗒 <b>Задачи:</b> /tasks\n"
        "✉️ <b>Подзадачи:</b> <code>/subtasks номер_задачи</code>\n"
        "📊 <b>Конкретная подзадача и информация о ней:</b> <code>/subtask номер_задачи номер_подзадачи</code>\n"
        "✅ <b>Выполнить задачу:</b> <code>/done номер_задачи</code>\n"
        "🎯 <b>Выполнить подзадачу:</b> <code>/done_sub номер_задачи номер_подзадачи</code>\n"
        "🕊️ <b>Помощь (если забыли команды):</b> /help\n"
        "🗑 <b>Удалить задачу:</b> <code>/delete_task номер_задачи</code>\n"
        "🚪 <b>Выйти:</b> /logout",
        parse_mode="HTML"
    )





