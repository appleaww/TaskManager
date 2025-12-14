import os
import logging
from typing import Dict
from config import settings
import aiohttp
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command

BOT_TOKEN = settings.bot_token
AUTH_URL = settings.auth_url
BACKEND_URL = settings.backend_url


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


user_tokens: Dict[int, str] = {}

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Начало работы"""
    await message.answer(
        "🤖 Бот для управления задачами\n\n"
        "🔐 *Войти:* `/login логин пароль`\n"
        "📋 *Задачи:* `/tasks`\n"
        "📊 *Подзадачи:* `/subtasks номер_задачи`\n"
        "✅ *Выполнить задачу:* `/done номер_задачи`\n"
        "✅ *Выполнить подзадачу:* `/done_sub номер_подзадачи`\n"
        "🚪 *Выйти:* `/logout`",
        parse_mode="Markdown"
    )

@dp.message(Command("login"))
async def cmd_login(message: types.Message):
    user_id = message.from_user.id
    args = message.text.split()
    
    if len(args) != 3:
        await message.answer("❌ Формат: `/login логин пароль`", parse_mode="Markdown")
        return
    
    _, login, password = args
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{AUTH_URL}/login",
                                  json={"login": login, "password": password}) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    token = data["access_token"]
                    
                    headers = {"Authorization": f"Bearer {token}"}
                    async with session.put(f"{AUTH_URL}/me",
                                         headers=headers,
                                         json={"telegram_id": user_id}) as bind_resp:
                        
                        if bind_resp.status == 200:
                            user_tokens[user_id] = token
                            await message.answer("✅ Успешный вход! Теперь доступны команды.")
                        else:
                            user_tokens[user_id] = token
                            await message.answer("✅ Успешный вход! (Telegram ID не привязан)")
                else:
                    error_data = await resp.json()
                    await message.answer(f"❌ Ошибка: {error_data.get('detail', 'Неверный логин или пароль')}")
    except Exception as e:
        logger.error(f"Login error: {e}")
        await message.answer("Ошибка сервера")

@dp.message(Command("logout"))
async def cmd_logout(message: types.Message):
    user_id = message.from_user.id
    if user_id in user_tokens:
        del user_tokens[user_id]
    await message.answer("✅ Вы вышли из системы")

@dp.message(Command("tasks"))
async def cmd_tasks(message: types.Message):
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as resp:
                if resp.status == 200:
                    tasks = await resp.json()
                    
                    if not tasks:
                        await message.answer("📭 Задач нет")
                        return
                    
                    response = "📋 *Ваши задачи:*\n\n"
                    for task in tasks:
                        status = "✅" if task.get("is_completed") else "⏳"
                        response += f"{status} *{task['name']}*\n"
                        response += f"ID: `{task['id']}`\n"
                        response += f"Описание: {task.get('description', '')[:50]}...\n\n"
                    
                    await message.answer(response, parse_mode="Markdown")
                else:
                    await message.answer("❌ Ошибка загрузки задач")
    except Exception as e:
        logger.error(f"Tasks error: {e}")
        await message.answer("❌ Ошибка сервера")

@dp.message(Command("subtasks"))
async def cmd_subtasks(message: types.Message):
    """Показать подзадачи задачи"""
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    args = message.text.split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("❌ Формат: `/subtasks номер_задачи`", parse_mode="Markdown")
        return
    
    task_id = int(args[1])
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            async with session.get(f"{BACKEND_URL}/tasks/{task_id}", headers=headers) as task_resp:
                if task_resp.status != 200:
                    await message.answer("❌ Задача не найдена")
                    return
            
            async with session.get(f"{BACKEND_URL}/tasks/{task_id}/subtasks", headers=headers) as resp:
                if resp.status == 200:
                    subtasks = await resp.json()
                    
                    if not subtasks:
                        await message.answer(f"📭 У задачи #{task_id} нет подзадач")
                        return
                    
                    response = f"📊 *Подзадачи задачи #{task_id}:*\n\n"
                    for subtask in subtasks:
                        status = "✅" if subtask.get("is_completed") else "⏳"
                        response += f"{status} *{subtask['name']}*\n"
                        response += f"ID подзадачи: `{subtask['id']}`\n"
                        response += f"Дедлайн: {subtask['deadline'][:10]}\n"
                        response += f"Описание: {subtask.get('description', '')[:50]}...\n\n"
                    
                    await message.answer(response, parse_mode="Markdown")
                else:
                    await message.answer("❌ Ошибка загрузки подзадач")
    except Exception as e:
        logger.error(f"Subtasks error: {e}")
        await message.answer("❌ Ошибка сервера")

@dp.message(Command("done"))
async def cmd_done_task(message: types.Message):
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    args = message.text.split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("❌ Формат: `/done номер_задачи`", parse_mode="Markdown")
        return
    
    task_id = int(args[1])
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            async with session.post(f"{BACKEND_URL}/tasks/{task_id}/toggle", headers=headers) as resp:
                if resp.status == 200:
                    await message.answer(f"✅ Статус задачи #{task_id} изменен")
                else:
                    await message.answer("❌ Задача не найдена")
    except Exception as e:
        logger.error(f"Done task error: {e}")
        await message.answer("❌ Ошибка сервера")

@dp.message(Command("done_sub"))
async def cmd_done_subtask(message: types.Message):
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    args = message.text.split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("❌ Формат: `/done_sub номер_подзадачи`", parse_mode="Markdown")
        return
    
    subtask_id = int(args[1])
    token = user_tokens[user_id]
    
    try:
        # Нужно найти задачу, к которой принадлежит подзадача
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Получаем все задачи
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as resp:
                if resp.status != 200:
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                tasks = await resp.json()

                task_id = None
                for task in tasks:
                    async with session.get(f"{BACKEND_URL}/tasks/{task['id']}/subtasks", headers=headers) as sub_resp:
                        if sub_resp.status == 200:
                            subtasks = await sub_resp.json()
                            for subtask in subtasks:
                                if subtask['id'] == subtask_id:
                                    task_id = task['id']
                                    break
                    if task_id:
                        break
                
                if not task_id:
                    await message.answer("❌ Подзадача не найдена")
                    return
                
                async with session.post(f"{BACKEND_URL}/tasks/{task_id}/subtasks/{subtask_id}/toggle", headers=headers) as toggle_resp:
                    if toggle_resp.status == 200:
                        await message.answer(f"✅ Статус подзадачи #{subtask_id} изменен")
                    else:
                        await message.answer("❌ Ошибка")
    except Exception as e:
        logger.error(f"Done subtask error: {e}")
        await message.answer("❌ Ошибка сервера")

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Помощь"""
    help_text = """
📚 *Доступные команды:*

`/start` - начало работы
`/login логин пароль` - вход в систему
`/logout` - выход

`/tasks` - список задач
`/subtasks номер_задачи` - подзадачи задачи
`/done номер_задачи` - выполнить задачу
`/done_sub номер_подзадачи` - выполнить подзадачу

*Примеры:*
`/login user123 mypassword`
`/tasks`
`/subtasks 5`
`/done 5`
`/done_sub 12`
    """
    await message.answer(help_text, parse_mode="Markdown")

@dp.message()
async def handle_unknown(message: types.Message):
    """Неизвестная команда"""
    await message.answer(
        "❌ Неизвестная команда\n"
        "Используйте /help для списка команд"
    )


async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())