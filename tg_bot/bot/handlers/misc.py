from aiogram import types
from aiogram.filters import Command
from bot.core import dp, logger


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Помощь"""
    user_id = message.from_user.id
    username = message.from_user.username
    
    logger.info(f"Пользователь {user_id} ({username}) запросил помощь")
    
    help_text = (
        "<b>🔎 Доступные команды</b>\n\n"
        "/register - регистрация\n"
        "/login логин пароль — вход в систему\n"
        "/logout — выход из системы\n"
        "/start — перезапустить бота\n\n"
        "<code>/add_task название | описание</code> — добавить задачу\n"
        "/tasks — список задач\n"
        "<code>/subtasks номер_задачи </code>— подзадачи\n"
        "<code>/subtask номер_задачи номер_подзадачи</code> — конкретная подзадача и информация о ней\n"
        "<code>/done номер_задачи</code> — выполнить задачу\n"
        "<code>/done_sub номер_задачи номер_подзадачи</code>— выполнить подзадачу\n"
        "<code>/delete_task номер_задачи </code>— удалить задачу\n\n"
        "💡 <b>Примеры</b>\n"
        "<code>/login user123 mypassword</code>\n"
        "<code>/add_task диплом | как написать диплом</code>\n"
        "<code>/done_sub 5 3</code>"        
    )
    await message.answer(help_text, parse_mode="HTML")


@dp.message()
async def handle_unknown(message: types.Message):
    """Неизвестная команда"""
    user_id = message.from_user.id
    username = message.from_user.username
    unknown_command = message.text
    
    logger.warning(f"Пользователь {user_id} ({username}) отправил неизвестную команду: {unknown_command}")
    
    await message.answer(
        "❌ Неизвестная команда\n"
        "Используйте /help для списка команд"
    )