from aiogram import types
from aiogram.filters import Command
from bot.core import dp
#from bot.keyboards import main_keyboard

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Начало работы"""
    await message.answer(
        "🤖 <b>Бот для управления задачами</b>\n\n"
        "👤 <b>Регистрация:</b> <code>/register</code>\n"
        "🔐 <b>Войти:</b> <code>/login логин пароль</code>\n"
        "✍️ <b>Добавить задачу:</b> <code>/add_task имя | описание</code>\n"
        "🗒 <b>Задачи:</b> <code>/tasks</code>\n"
        "✉️ <b>Подзадачи:</b> <code>/subtasks номер_задачи</code>\n"
        "📊 <b>Конкретная подзадача и информация о ней:</b> <code>/subtask номер_задачи номер_подзадачи</code>\n"
        "✅ <b>Выполнить задачу:</b> <code>/done номер_задачи</code>\n"
        "🎯 <b>Выполнить подзадачу:</b> <code>/done_sub номер_подзадачи</code>\n"
        "🕊️ <b>Помощь (если забыли команды):</b> <code>/help</code>\n"
        "🗑 <b>Удалить задачу:</b> <code>/delete_task номер_задачи</code>\n"
        "🚪 <b>Выйти:</b> <code>/logout</code>",
        parse_mode="HTML",
        #reply_markup=main_keyboard()
    )






