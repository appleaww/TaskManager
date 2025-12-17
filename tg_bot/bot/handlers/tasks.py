import aiohttp
from aiogram import types
from aiogram.filters import Command
from bot.core import dp, user_tokens, BACKEND_URL, logger

task_cache = {}

@dp.message(Command("tasks"))
async def cmd_tasks(message: types.Message):
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    full_text = message.text.strip()
    if full_text != "/tasks":
        await message.answer(
            "⚠️ Команда `/tasks` не принимает аргументов.\n"
            "Просто введите: `/tasks`",
            parse_mode="Markdown"
        )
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
                    
                    tasks_sorted = sorted(tasks, key=lambda x: x['id'])
                    
                    number_to_id = {}
                    
                    response = "📋 *Ваши задачи:*\n\n"
                    for i, task in enumerate(tasks_sorted, 1):
                        status = "✅" if task.get("is_completed") else "⏳"
                        response += f"{status} *{task['name']}*\n"
                        response += f"ID: `{i}`\n"
                        response += f"Описание: {task.get('description', '')[:50]}...\n\n"
                        
                        number_to_id[i] = task['id']
                    
                    task_cache[user_id] = number_to_id
                    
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
            
            task_data = {
                "name": task_name,
                "description": task_description
            }
            
            # Создаем задачу
            async with session.post(
                f"{BACKEND_URL}/tasks",
                headers=headers,
                json=task_data
            ) as resp:
                
                if resp.status == 201:  
                    created_task = await resp.json()
                    
                    # Теперь получаем все задачи, чтобы определить порядковый номер новой задачи
                    async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as all_tasks_resp:
                        if all_tasks_resp.status == 200:
                            all_tasks = await all_tasks_resp.json()
                            
                            # Сортируем задачи по ID для стабильности
                            all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                            
                            # Находим порядковый номер новой задачи
                            task_number = None
                            for i, task in enumerate(all_tasks_sorted, 1):  # Начинаем с 1
                                if task['id'] == created_task['id']:
                                    task_number = i
                                    break
                            
                            response = (
                                "✅ *Задача успешно создана!*\n\n"
                                f"📝 *Название:* {created_task['name']}\n"
                                f"📋 *Номер задачи:* `{task_number}`\n"
                            )
                            
                            if created_task.get('description'):
                                response += f"📄 *Описание:* {created_task['description']}\n"
                            
                            response += (
                                f"📅 *Создана:* {created_task['created_at'][:10]}\n\n"
                                "Для просмотра всех задач: /tasks"
                            )
                            
                            await message.answer(response, parse_mode="Markdown")
                        else:
                            # Если не удалось получить все задачи, показываем только базовую информацию
                            response = (
                                "✅ *Задача успешно создана!*\n\n"
                                f"📝 *Название:* {created_task['name']}\n"
                                f"📋 *ID задачи:* `{created_task['id']}`\n\n"
                                "⚠️ *Внимание:* Используйте `/tasks` чтобы увидеть номер задачи.\n"
                                "Сначала посмотрите номер задачи в общем списке, затем используйте\n"
                                f"например `/done X` где X - номер задачи из списка `/tasks`."
                            )
                            await message.answer(response, parse_mode="Markdown")
                    
                elif resp.status == 422:  
                    error_data = await resp.json()
                    error_detail = error_data.get('detail', [{}])[0]
                    error_msg = error_detail.get('msg', 'Ошибка валидации')
                    await message.answer(f"❌ Ошибка валидации: /add_task название | описание")
                    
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
    
    task_number = int(args[1])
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
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                
                real_task_id = all_tasks_sorted[task_number - 1]['id']
            
            # Проверяем существование задачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}", headers=headers) as check_resp:
                if check_resp.status == 404:
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                elif check_resp.status != 200:
                    await message.answer("❌ Ошибка при проверке задачи")
                    return
            
            # Удаляем задачу
            async with session.delete(f"{BACKEND_URL}/tasks/{real_task_id}", headers=headers) as delete_resp:
                if delete_resp.status == 204:
                    await message.answer(f"✅ Задача #{task_number} успешно удалена")
                elif delete_resp.status == 404:
                    await message.answer(f"❌ Задача #{task_number} не найдена")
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
    
    task_number = int(args[1])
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
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                
                real_task_id = all_tasks_sorted[task_number - 1]['id']
            
            # 1. Сначала получаем текущий статус задачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}", headers=headers) as task_resp:
                if task_resp.status != 200:
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                current_task = await task_resp.json()
                is_task_already_completed = current_task.get("is_completed", False)
            
            # 2. Получаем все подзадачи задачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}/subtasks", headers=headers) as subtasks_resp:
                if subtasks_resp.status == 200:
                    subtasks = await subtasks_resp.json()
                    
                    # Сортируем подзадачи по ID
                    subtasks_sorted = sorted(subtasks, key=lambda x: x['id'])
                    
                    # 3. ВЫПОЛНЯЕМ ВСЕ подзадачи (даже уже выполненные)
                    total_subtasks = len(subtasks_sorted)
                    completed_now = 0
                    already_completed = 0
                    
                    for subtask in subtasks_sorted:
                        # Проверяем текущий статус подзадачи
                        is_subtask_completed = subtask.get("is_completed", False)
                        
                        if is_subtask_completed:
                            already_completed += 1
                        else:
                            # Выполняем только незавершенные подзадачи
                            async with session.post(
                                f"{BACKEND_URL}/tasks/{real_task_id}/subtasks/{subtask['id']}/toggle", 
                                headers=headers
                            ) as toggle_subtask_resp:
                                if toggle_subtask_resp.status == 200:
                                    completed_now += 1
                                else:
                                    logger.error(f"Failed to complete subtask {subtask['id']}")
                    
                    subtask_info = ""
                    if total_subtasks > 0:
                        subtask_info = f"\n📊 Подзадачи: {total_subtasks} всего, {already_completed} уже были выполнены, {completed_now} выполнены сейчас."
                    else:
                        subtask_info = "\nℹ️ У задачи нет подзадач."
                        
                else:
                    subtask_info = "\n⚠️ Не удалось получить подзадачи"
                    total_subtasks = 0
            
            # 4. Выполняем саму задачу
            async with session.post(f"{BACKEND_URL}/tasks/{real_task_id}/toggle", headers=headers) as resp:
                if resp.status == 200:
                    task_data = await resp.json()
                    
                    # Определяем новый статус
                    new_status = task_data.get("is_completed", False)
                    
                    if new_status:
                        status_text = "✅ выполнена"
                    else:
                        status_text = "⏳ в работе (отменена)"
                    
                    # Формируем финальное сообщение
                    message_text = (
                        f"✅ Задача #{task_number} отмечена как {status_text}"
                        f"{subtask_info}"
                    )
                    
                    # Добавляем информацию, если задача уже была выполнена
                    if is_task_already_completed:
                        message_text += "\n\n⚠️ Задача уже была выполнена ранее, статус изменен на 'в работе'."
                    
                    await message.answer(message_text, parse_mode="Markdown")
                else:
                    await message.answer("❌ Задача не найдена или произошла ошибка")
                    
    except aiohttp.ClientError as e:
        logger.error(f"Network error in done_task: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        logger.error(f"Unexpected error in done_task: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")