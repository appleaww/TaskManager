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
        "удалить задачу `/delete_task`\n"
        "удалить подзадачу `/delete_subtask`\n"
        "📋 *Задачи:* `/tasks`\n"
        "*Добавить задачу `/add_taks` `имя задачи | описание`\n*"
        "📊 *Подзадачи:* `/subtask` ` номер_задачи номер_подзадачи`\n"
        "📊 *Конкретная подзадача:* `/subtasks` номер_задачи`\n"
        "✅ *Выполнить задачу:* `/done номер_задачи`\n"
        "✅ *Выполнить подзадачу:* `/done_sub номер_подзадачи`\n"
        "🚪 *Выйти:* `/logout`",
        parse_mode="Markdown"
    )
@dp.message(Command("delete_subtask"))
async def cmd_delete_subtask(message: types.Message):
    """Удалить подзадачу"""
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    args = message.text.split()
    if len(args) != 3 or not args[1].isdigit() or not args[2].isdigit():
        await message.answer(
            "❌ Формат: `/delete_subtask номер_задачи номер_подзадачи`\n\n"
            "Пример: `/delete_subtask 5 3`\n\n"
            "Сначала используйте `/subtasks 5` чтобы узнать ID подзадач задачи #5\n\n"
            "⚠️ *Внимание:* Это действие нельзя отменить!",
            parse_mode="Markdown"
        )
        return
    
    task_id = int(args[1])
    subtask_id = int(args[2])
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Сначала проверяем существование подзадачи
            async with session.get(
                f"{BACKEND_URL}/tasks/{task_id}/subtasks/{subtask_id}",
                headers=headers
            ) as check_resp:
                if check_resp.status == 404:
                    await message.answer(f"❌ Подзадача #{subtask_id} не найдена в задаче #{task_id}")
                    return
                elif check_resp.status != 200:
                    await message.answer("❌ Ошибка при проверке подзадачи")
                    return
            
            # Запрашиваем подтверждение
            confirm_keyboard = types.InlineKeyboardMarkup(row_width=2)
            confirm_keyboard.add(
                types.InlineKeyboardButton("✅ Да, удалить", callback_data=f"confirm_delete_subtask_{task_id}_{subtask_id}"),
                types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_delete_subtask")
            )
            
            await message.answer(
                f"⚠️ *Вы уверены, что хотите удалить подзадачу #{subtask_id} из задачи #{task_id}?*\n\n"
                "Это действие нельзя отменить.",
                parse_mode="Markdown",
                reply_markup=confirm_keyboard
            )
            
    except Exception as e:
        logger.error(f"Delete subtask check error: {e}")
        await message.answer("❌ Ошибка сервера")

@dp.message(Command("delete_task"))
async def cmd_delete_task(message: types.Message):
    """Удалить задачу"""
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    args = message.text.split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer(
            "❌ Формат: `/delete_task номер_задачи`\n\n"
            "Пример: `/delete_task 5`\n\n"
            "⚠️ *Внимание:* Это действие нельзя отменить!",
            parse_mode="Markdown"
        )
        return
    
    task_id = int(args[1])
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Проверяем существование задачи
            async with session.get(f"{BACKEND_URL}/tasks/{task_id}", headers=headers) as check_resp:
                if check_resp.status == 404:
                    await message.answer(f"❌ Задача #{task_id} не найдена")
                    return
                elif check_resp.status != 200:
                    await message.answer("❌ Ошибка при проверке задачи")
                    return
            
            # Удаляем задачу
            async with session.delete(f"{BACKEND_URL}/tasks/{task_id}", headers=headers) as delete_resp:
                if delete_resp.status == 204:
                    await message.answer(f"✅ Задача #{task_id} успешно удалена")
                elif delete_resp.status == 404:
                    await message.answer(f"❌ Задача #{task_id} не найдена")
                elif delete_resp.status == 401:
                    await message.answer("❌ Токен устарел. Войдите снова: `/login логин пароль`", parse_mode="Markdown")
                    del user_tokens[user_id]
                else:
                    error_text = await delete_resp.text()
                    logger.error(f"Delete task error: {delete_resp.status} - {error_text}")
                    await message.answer("❌ Ошибка при удалении задачи")
                    
    except aiohttp.ClientError as e:
        logger.error(f"Network error in delete_task: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        logger.error(f"Unexpected error in delete_task: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")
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
                        user_tokens[user_id] = token
                        await message.answer("✅ Успешный вход! Теперь доступны команды.")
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
@dp.message(Command("add_task"))
async def cmd_add_task(message: types.Message):
    """Добавить новую задачу"""
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    args_text = message.text.replace('/add_task', '').strip()
    
    if not args_text:
        await message.answer(
            "❌ Формат команды:\n"
            "`/add_task Название задачи | Описание задачи`\n\n"
            "Примеры:\n"
            "• `/add_task Купить продукты | Молоко, хлеб, яйца`\n"
            "• `/add_task Сделать отчет` (описание можно опустить)",
            parse_mode="Markdown"
        )
        return
    
    if '|' in args_text:
        parts = args_text.split('|', 1) 
        task_name = parts[0].strip()
        task_description = parts[1].strip() if len(parts) > 1 else ""
    else:
        task_name = args_text
        task_description = ""
    
    
    if not task_name:
        await message.answer("❌ Название задачи не может быть пустым")
        return
    
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            
            # Подготовка данных для создания задачи
            task_data = {
                "name": task_name,
                "description": task_description
            }
            
            async with session.post(
                f"{BACKEND_URL}/tasks",
                headers=headers,
                json=task_data
            ) as resp:
                
                if resp.status == 201:  
                    created_task = await resp.json()
                    
                    
                    response = (
                        "✅ *Задача успешно создана!*\n\n"
                        f"📝 *Название:* {created_task['name']}\n"
                        f"📋 *ID:* `{created_task['id']}`\n"
                    )
                    
                    if created_task.get('description'):
                        response += f"📄 *Описание:* {created_task['description']}\n"
                    
                    response += (
                        f"👤 *Создатель:* {created_task['user_id']}\n"
                        f"📅 *Создана:* {created_task['created_at'][:10]}\n\n"
                        "Используйте `/tasks` для просмотра всех задач."
                    )
                    
                    await message.answer(response, parse_mode="Markdown")
                    
                elif resp.status == 422:  
                    error_data = await resp.json()
                    error_detail = error_data.get('detail', [{}])[0]
                    error_msg = error_detail.get('msg', 'Ошибка валидации')
                    await message.answer(f"❌ Ошибка валидации: {error_msg}")
                    
                elif resp.status == 401:  
                    await message.answer("❌ Токен устарел. Войдите снова: `/login логин пароль`", parse_mode="Markdown")
                    del user_tokens[user_id]  
                    
                else:
                    error_text = await resp.text()
                    logger.error(f"Create task error: {resp.status} - {error_text}")
                    await message.answer("❌ Ошибка при создании задачи")
                    
    except aiohttp.ClientError as e:
        logger.error(f"Network error in add_task: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        logger.error(f"Unexpected error in add_task: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")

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
@dp.message(Command("subtask"))
async def cmd_get_subtask(message: types.Message):
    """Получить информацию о конкретной подзадаче"""
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    args = message.text.split()
    if len(args) != 3 or not args[1].isdigit() or not args[2].isdigit():
        await message.answer(
            "❌ Формат: `/subtask номер_задачи номер_подзадачи`\n\n"
            "Пример: `/subtask 5 3`\n\n"
            "Сначала используйте `/subtasks 5` чтобы узнать ID подзадач задачи #5",
            parse_mode="Markdown"
        )
        return
    
    task_id = int(args[1])
    subtask_id = int(args[2])
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Сначала проверяем, существует ли задача
            async with session.get(f"{BACKEND_URL}/tasks/{task_id}", headers=headers) as task_resp:
                if task_resp.status != 200:
                    await message.answer(f"❌ Задача #{task_id} не найдена")
                    return
            
            # Получаем конкретную подзадачу
            async with session.get(
                f"{BACKEND_URL}/tasks/{task_id}/subtasks/{subtask_id}",
                headers=headers
            ) as resp:
                
                if resp.status == 200:
                    subtask = await resp.json()
                    
                    # Форматируем даты для красивого вывода
                    deadline = subtask['deadline'][:10] if subtask.get('deadline') else "Не установлен"
                    created_at = subtask['created_at'][:10] if subtask.get('created_at') else "Неизвестно"
                    
                    # Определяем статус
                    if subtask.get('is_completed'):
                        status_emoji = "✅"
                        status_text = "Выполнена"
                    else:
                        status_emoji = "⏳"
                        status_text = "В работе"
                    
                    response = (
                        f"📊 *Детальная информация о подзадаче:*\n\n"
                        f"{status_emoji} *{subtask['name']}*\n"
                        f"└ ID подзадачи: `{subtask['id']}`\n"
                        f"└ ID задачи: `{subtask['task_id']}`\n"
                        f"└ Статус: {status_text}\n"
                        f"└ Дедлайн: {deadline}\n"
                        f"└ Создана: {created_at}\n\n"
                    )
                    
                    if subtask.get('description'):
                        response += f"📄 *Полное описание:*\n{subtask['description']}\n\n"
                    else:
                        response += "📄 *Описание:* отсутствует\n\n"
                    
                    response += (
                        f"💡 *Для выполнения:* `/done_sub {subtask['id']}`\n"
                        f"📋 *Все подзадачи задачи #{task_id}:* `/subtasks {task_id}`"
                    )
                    
                    await message.answer(response, parse_mode="Markdown")
                    
                elif resp.status == 404:
                    await message.answer(f"❌ Подзадача #{subtask_id} не найдена в задаче #{task_id}")
                    
                elif resp.status == 401:
                    await message.answer("❌ Токен устарел. Войдите снова: `/login логин пароль`", parse_mode="Markdown")
                    del user_tokens[user_id]
                    
                else:
                    error_text = await resp.text()
                    logger.error(f"Get subtask error: {resp.status} - {error_text}")
                    await message.answer("❌ Ошибка при получении подзадачи")
                    
    except aiohttp.ClientError as e:
        logger.error(f"Network error in get_subtask: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        logger.error(f"Unexpected error in get_subtask: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")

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

`/add_task название | описание` - добавить новую задачу
`/tasks` - список задач
`/subtasks номер_задачи` - подзадачи задачи
`/subtask номер_задачи номер_подзадачи` - детальная информация о подзадаче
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