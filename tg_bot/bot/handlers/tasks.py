import aiohttp
from aiogram import types
from aiogram.filters import Command
from bot.core import dp, user_tokens, BACKEND_URL, logger

@dp.message(Command("tasks"))
async def cmd_tasks(message: types.Message):
    user_id = message.from_user.id
    
    if user_id not in user_tokens:
        await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
        return
    
    full_text = message.text.strip()
    if full_text != "/tasks":  # Если есть что-то кроме "/tasks"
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
                        "Используйте /tasks для просмотра всех задач."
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


# @dp.message(Command("done"))
# async def cmd_done_task(message: types.Message):
#     user_id = message.from_user.id
    
#     if user_id not in user_tokens:
#         await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
#         return
    
#     args = message.text.split()
#     if len(args) != 2 or not args[1].isdigit():
#         await message.answer("❌ Формат: `/done номер_задачи`", parse_mode="Markdown")
#         return
    
#     task_id = int(args[1])
#     token = user_tokens[user_id]
    
#     try:
#         async with aiohttp.ClientSession() as session:
#             headers = {"Authorization": f"Bearer {token}"}
            
#             async with session.post(f"{BACKEND_URL}/tasks/{task_id}/toggle", headers=headers) as resp:
#                 if resp.status == 200:
#                     await message.answer(f"✅ Статус задачи #{task_id} изменен")
#                 else:
#                     await message.answer("❌ Задача не найдена")
#     except Exception as e:
#         logger.error(f"Done task error: {e}")
#         await message.answer("❌ Ошибка сервера")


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
            
            # 1. Сначала получаем все подзадачи задачи
            async with session.get(f"{BACKEND_URL}/tasks/{task_id}/subtasks", headers=headers) as subtasks_resp:
                if subtasks_resp.status == 200:
                    subtasks = await subtasks_resp.json()
                    
                    # 2. Выполняем все подзадачи
                    completed_subtasks = 0
                    if subtasks:
                        for subtask in subtasks:
                            if not subtask.get("is_completed"):  # Выполняем только незавершенные
                                async with session.post(
                                    f"{BACKEND_URL}/tasks/{task_id}/subtasks/{subtask['id']}/toggle", 
                                    headers=headers
                                ) as toggle_subtask_resp:
                                    if toggle_subtask_resp.status == 200:
                                        completed_subtasks += 1
                        subtask_info = f"\n✅ Выполнено подзадач: {completed_subtasks}/{len(subtasks)}"
                    else:
                        subtask_info = "\nℹ️ У задачи нет подзадач"
                else:
                    subtask_info = "\n⚠️ Не удалось получить подзадачи"
            
            # 3. Выполняем саму задачу
            async with session.post(f"{BACKEND_URL}/tasks/{task_id}/toggle", headers=headers) as resp:
                if resp.status == 200:
                    task_data = await resp.json()
                    status = "✅ выполнена" if task_data.get("is_completed") else "⏳ в работе"
                    await message.answer(
                        f"✅ Задача #{task_id} отмечена как {status}{subtask_info}",
                        parse_mode="Markdown"
                    )
                else:
                    await message.answer("❌ Задача не найдена или произошла ошибка")
                    
    except aiohttp.ClientError as e:
        logger.error(f"Network error in done_task: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        logger.error(f"Unexpected error in done_task: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")