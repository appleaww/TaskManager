import aiohttp
from aiogram import types
from aiogram.filters import Command
from bot.core import dp, user_tokens, BACKEND_URL, logger

# Кэш для соответствия номеров задачам
task_cache = {}
subtask_cache = {}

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
    
    task_number = int(args[1])  # Порядковый номер задачи
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Получаем все задачи, чтобы найти реальный ID по порядковому номеру
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as all_tasks_resp:
                if all_tasks_resp.status != 200:
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                all_tasks = await all_tasks_resp.json()
                
                # Сортируем задачи по ID для стабильности
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                # Проверяем, существует ли задача с таким порядковым номером
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    await message.answer(f"❌ Задача с номером #{task_number} не найдена")
                    return
                
                # Находим реальный ID задачи
                task_data = all_tasks_sorted[task_number - 1]
                real_task_id = task_data['id']
                
                # Сохраняем в кэш для других команд
                if user_id not in subtask_cache:
                    subtask_cache[user_id] = {}
                subtask_cache[user_id][task_number] = {
                    'real_id': real_task_id,
                    'task_data': task_data
                }
            
            # Проверяем существование задачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}", headers=headers) as task_resp:
                if task_resp.status != 200:
                    await message.answer("❌ Задача не найдена")
                    return
            
            # Получаем подзадачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}/subtasks", headers=headers) as resp:
                if resp.status == 200:
                    subtasks = await resp.json()
                    
                    if not subtasks:
                        await message.answer(f"📭 У задачи #{task_number} нет подзадач")
                        return
                    
                    # Сортируем подзадачи по ID
                    subtasks_sorted = sorted(subtasks, key=lambda x: x['id'])
                    
                    response = f"📊 *Подзадачи задачи #{task_number}:*\n\n"
                    
                    # Сохраняем соответствие номеров подзадач реальным ID
                    subtask_number_to_id = {}
                    
                    for i, subtask in enumerate(subtasks_sorted, 1):
                        status = "✅" if subtask.get("is_completed") else "⏳"
                        response += f"{status} *{subtask['name']}*\n"
                        response += f"ID подзадачи: `{i}`\n"
                        response += f"Дедлайн: {subtask['deadline'][:10]}\n"
                        response += f"Описание: {subtask.get('description', '')[:50]}...\n\n"
                        
                        # Сохраняем соответствие
                        subtask_number_to_id[i] = subtask['id']
                    
                    # Сохраняем кэш подзадач
                    if user_id not in subtask_cache:
                        subtask_cache[user_id] = {}
                    if task_number not in subtask_cache[user_id]:
                        subtask_cache[user_id][task_number] = {}
                    
                    subtask_cache[user_id][task_number]['subtasks'] = subtask_number_to_id
                    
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
    
    task_number = int(args[1])
    subtask_number = int(args[2])
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Получаем все задачи, чтобы найти реальный ID задачи
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as all_tasks_resp:
                if all_tasks_resp.status != 200:
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                all_tasks = await all_tasks_resp.json()
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                
                real_task_id = all_tasks_sorted[task_number - 1]['id']
            
            # Сначала проверяем, существует ли задача
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}", headers=headers) as task_resp:
                if task_resp.status != 200:
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
            
            # Получаем все подзадачи задачи, чтобы найти реальный ID подзадачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}/subtasks", headers=headers) as all_subtasks_resp:
                if all_subtasks_resp.status != 200:
                    await message.answer(f"❌ Ошибка загрузки подзадач задачи #{task_number}")
                    return
                
                all_subtasks = await all_subtasks_resp.json()
                all_subtasks_sorted = sorted(all_subtasks, key=lambda x: x['id'])
                
                if subtask_number < 1 or subtask_number > len(all_subtasks_sorted):
                    await message.answer(f"❌ Подзадача #{subtask_number} не найдена в задаче #{task_number}")
                    return
                
                real_subtask_id = all_subtasks_sorted[subtask_number - 1]['id']
            
            # Получаем конкретную подзадачу
            async with session.get(
                f"{BACKEND_URL}/tasks/{real_task_id}/subtasks/{real_subtask_id}",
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
                        f"└ ID подзадачи: `{subtask_number}`\n"
                        f"└ ID задачи: `{task_number}`\n"
                        f"└ Статус: {status_text}\n"
                        f"└ Дедлайн: {deadline}\n"
                        f"└ Создана: {created_at}\n\n"
                    )
                    
                    if subtask.get('description'):
                        response += f"📄 *Полное описание:*\n{subtask['description']}\n\n"
                    else:
                        response += "📄 *Описание:* отсутствует\n\n"
                    
                    response += (
                        f"💡 *Для выполнения:* `/done_sub {task_number} {subtask_number}`\n"
                        f"📋 *Все подзадачи задачи #{task_number}:* `/subtasks {task_number}`"
                    )
                    
                    await message.answer(response, parse_mode="Markdown")
                    
                elif resp.status == 404:
                    await message.answer(f"❌ Подзадача #{subtask_number} не найдена в задаче #{task_number}")
                    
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
    if len(args) != 3 or not args[1].isdigit() or not args[2].isdigit():
        await message.answer(
            "❌ Формат: `/done_sub номер_задачи номер_подзадачи`\n\n"
            "Пример: `/done_sub 5 3`\n\n"
            "Используйте `/subtasks 5` чтобы узнать номера подзадач задачи #5",
            parse_mode="Markdown"
        )
        return
    
    task_number = int(args[1])
    subtask_number = int(args[2])
    token = user_tokens[user_id]
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Получаем все задачи, чтобы найти реальный ID задачи
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as all_tasks_resp:
                if all_tasks_resp.status != 200:
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                all_tasks = await all_tasks_resp.json()
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                
                real_task_id = all_tasks_sorted[task_number - 1]['id']
            
            # Получаем все подзадачи задачи, чтобы найти реальный ID подзадачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}/subtasks", headers=headers) as all_subtasks_resp:
                if all_subtasks_resp.status != 200:
                    await message.answer(f"❌ Ошибка загрузки подзадач задачи #{task_number}")
                    return
                
                all_subtasks = await all_subtasks_resp.json()
                all_subtasks_sorted = sorted(all_subtasks, key=lambda x: x['id'])
                
                if subtask_number < 1 or subtask_number > len(all_subtasks_sorted):
                    await message.answer(f"❌ Подзадача #{subtask_number} не найдена в задаче #{task_number}")
                    return
                
                real_subtask_id = all_subtasks_sorted[subtask_number - 1]['id']
            
            # Выполняем подзадачу
            async with session.post(
                f"{BACKEND_URL}/tasks/{real_task_id}/subtasks/{real_subtask_id}/toggle", 
                headers=headers
            ) as toggle_resp:
                if toggle_resp.status == 200:
                    await message.answer(f"✅ Статус подзадачи #{subtask_number} задачи #{task_number} изменен")
                else:
                    await message.answer("❌ Ошибка")
    except Exception as e:
        logger.error(f"Done subtask error: {e}")
        await message.answer("❌ Ошибка сервера")