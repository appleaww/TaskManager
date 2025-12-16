import aiohttp
from aiogram import types
from aiogram.filters import Command
from bot.core import dp, user_tokens, BACKEND_URL, logger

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