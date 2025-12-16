from aiogram import types
from aiogram.filters import Command
from bot.core import dp

from aiogram import types
from aiogram.filters import Command
from bot.core import dp

from aiogram import types
from aiogram.filters import Command
from bot.core import dp

#from bot.keyboards import main_keyboard
@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Помощь"""
    help_text = (
        "<b>🔎 Доступные команды</b>\n\n"
        "<code>/register</code> — регистрация нового пользователя\n"
        "<code>/login логин пароль </code>— вход в систему\n"
        "/logout — выход из системы\n\n"
        "<code>/add_task название | описание</code> — добавить задачу\n"
        "/tasks — список задач\n"
        "<code>/subtasks номер_задачи </code>— подзадачи\n"
        "<code>/subtask номер_задачи номер_подзадачи</code> — конкретная подзадача и информация о ней\n"
        "<code>/done номер_задачи</code> — выполнить задачу\n"
        "<code>/done_sub номер_подзадачи </code>— выполнить подзадачу\n"
        "<code>/delete_task номер_задачи </code>— удалить задачу\n"
        "/start — перезапустить бота\n\n"
        "💡 <b>Примеры</b>\n"
        "<code>/login user123 mypassword</code>\n"
        "<code>/add_task диплом | как написать диплом</code>\n"
        "<code>/done_sub 25</code>"        
    )
    await message.answer(help_text, parse_mode="HTML") #,'''reply_markup=main_keyboard()'''


@dp.message()
async def handle_unknown(message: types.Message):
    """Неизвестная команда"""
    await message.answer(
        "❌ Неизвестная команда\n"
        "Используйте /help для списка команд"
    )
