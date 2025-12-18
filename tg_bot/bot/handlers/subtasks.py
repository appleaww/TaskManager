import aiohttp
from aiogram import types
from aiogram.filters import Command
from bot.core import dp, user_tokens, BACKEND_URL, logger
from html import escape

# Настройка логгера для подзадач
import logging
import os
from logging.handlers import RotatingFileHandler

# Создаем отдельный логгер для этого модуля
subtasks_logger = logging.getLogger('subtasks_module')

# Проверяем, не настроен ли уже логгер
if not subtasks_logger.handlers:
    # Создаем директорию для логов, если ее нет
    if not os.path.exists('logs'):
        os.makedirs('logs')
    
    # Форматтер с временем
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Файловый обработчик для логов подзадач
    file_handler = RotatingFileHandler(
        'logs/subtasks.log',
        maxBytes=10485760,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)
    
    # Консольный обработчик (опционально)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)
    
    # Добавляем обработчики
    subtasks_logger.addHandler(file_handler)
    subtasks_logger.addHandler(console_handler)
    subtasks_logger.setLevel(logging.INFO)

@dp.message(Command("subtasks"))
async def cmd_subtasks(message: types.Message):
    """Показать подзадачи задачи (по порядковому номеру задачи)"""
    user_id = message.from_user.id
    username = message.from_user.username or "Без имени пользователя"
    command_text = message.text
    
    subtasks_logger.info(f"Пользователь {user_id} (@{username}) вызвал команду: {command_text}")
    
    if user_id not in user_tokens:
        subtasks_logger.warning(f"Пользователь {user_id} (@{username}) не авторизован для команды /subtasks")
        await message.answer("❌ Сначала войдите: <code>/login логин пароль</code>", parse_mode="HTML")
        return
    
    args = message.text.split()
    if len(args) != 2 or not args[1].isdigit():
        subtasks_logger.warning(f"Неправильный формат команды от пользователя {user_id}: {command_text}")
        await message.answer("❌ Формат: <code>/subtasks номер_задачи</code>", parse_mode="HTML")
        return
    
    task_number = int(args[1])  # Порядковый номер задачи
    token = user_tokens[user_id]
    
    subtasks_logger.info(f"Пользователь {user_id} запросил подзадачи задачи #{task_number}")
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # 1. Получаем все задачи, чтобы найти реальный ID по порядковому номеру
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as all_tasks_resp:
                if all_tasks_resp.status != 200:
                    subtasks_logger.error(f"Ошибка загрузки задач для пользователя {user_id}. Статус: {all_tasks_resp.status}")
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                all_tasks = await all_tasks_resp.json()
                
                # Сортируем задачи по ID для стабильности
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                # Проверяем, существует ли задача с таким порядковым номером
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    subtasks_logger.warning(f"Задача #{task_number} не найдена у пользователя {user_id}")
                    await message.answer(f"❌ Задача с номером #{task_number} не найдена")
                    return
                
                # Находим реальный ID задачи
                real_task_id = all_tasks_sorted[task_number - 1]['id']
                task_name = all_tasks_sorted[task_number - 1].get('name', f'Задача #{task_number}')
            
            # 2. Проверяем существование задачи (опционально, для уверенности)
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}", headers=headers) as task_resp:
                if task_resp.status != 200:
                    subtasks_logger.error(f"Задача #{task_number} (ID: {real_task_id}) не найдена. Статус: {task_resp.status}")
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
            
            # 3. Получаем подзадачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}/subtasks", headers=headers) as resp:
                if resp.status == 200:
                    subtasks = await resp.json()
                    
                    if not subtasks:
                        subtasks_logger.info(f"У задачи #{task_number} ({task_name}) нет подзадач")
                        await message.answer(f"📭 У задачи #{task_number} ({escape(task_name)}) нет подзадач")
                        return
                    
                    # Сортируем подзадачи по ID для стабильности
                    subtasks_sorted = sorted(subtasks, key=lambda x: x['id'])
                    
                    subtasks_logger.info(f"Загружено {len(subtasks)} подзадач для задачи #{task_number} ({task_name})")
                    
                    response = f"📊 <b>Подзадачи задачи #{task_number} ({escape(task_name)}):</b>\n\n"
                    
                    for i, subtask in enumerate(subtasks_sorted, 1):
                        status = "✅" if subtask.get("is_completed") else "⏳"
                        subtask_name = escape(subtask['name'])
                        deadline = subtask['deadline'][:10] if subtask.get('deadline') else "Нет дедлайна"
                        description = escape(subtask.get('description', ''))[:50]
                        
                        response += f"{status} <b>{subtask_name}</b>\n"
                        response += f"└ ID подзадачи: <code>{i}</code>\n"
                        response += f"└ Дедлайн: {deadline}\n"
                        if description:
                            response += f"└ Описание: {description}...\n\n"
                        else:
                            response += "└ Описание: отсутствует\n\n"
                    
                    response += "ℹ️ <i>Используйте</i> <code>/subtask номер_задачи номер_подзадачи</code> <i>для подробной информации</i>"
                    
                    await message.answer(response, parse_mode="HTML")
                else:
                    subtasks_logger.error(f"Ошибка загрузки подзадач для задачи #{task_number}. Статус: {resp.status}")
                    await message.answer("❌ Ошибка загрузки подзадач")
    except aiohttp.ClientError as e:
        subtasks_logger.error(f"Network error in subtasks for user {user_id}: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        subtasks_logger.error(f"Unexpected error in subtasks for user {user_id}: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")

@dp.message(Command("subtask"))
async def cmd_get_subtask(message: types.Message):
    """Получить информацию о конкретной подзадаче (по порядковым номерам)"""
    user_id = message.from_user.id
    username = message.from_user.username or "Без имени пользователя"
    command_text = message.text
    
    subtasks_logger.info(f"Пользователь {user_id} (@{username}) вызвал команду: {command_text}")
    
    if user_id not in user_tokens:
        subtasks_logger.warning(f"Пользователь {user_id} (@{username}) не авторизован для команды /subtask")
        await message.answer("❌ Сначала войдите: <code>/login логин пароль</code>", parse_mode="HTML")
        return
    
    args = message.text.split()
    if len(args) != 3 or not args[1].isdigit() or not args[2].isdigit():
        subtasks_logger.warning(f"Неправильный формат команды от пользователя {user_id}: {command_text}")
        await message.answer(
            "❌ Формат: <code>/subtask номер_задачи номер_подзадачи</code>\n\n"
            "Пример: <code>/subtask 5 3</code>\n\n"
            "Сначала используйте <code>/subtasks 5</code> чтобы узнать номера подзадач задачи #5",
            parse_mode="HTML"
        )
        return
    
    task_number = int(args[1])  # Порядковый номер задачи
    subtask_number = int(args[2])  # Порядковый номер подзадачи
    token = user_tokens[user_id]
    
    subtasks_logger.info(f"Пользователь {user_id} запросил подзадачу #{subtask_number} задачи #{task_number}")
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # 1. Получаем все задачи, чтобы найти реальный ID задачи
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as all_tasks_resp:
                if all_tasks_resp.status != 200:
                    subtasks_logger.error(f"Ошибка загрузки задач для пользователя {user_id}. Статус: {all_tasks_resp.status}")
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                all_tasks = await all_tasks_resp.json()
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    subtasks_logger.warning(f"Задача #{task_number} не найдена у пользователя {user_id}")
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                
                real_task_id = all_tasks_sorted[task_number - 1]['id']
                task_name = all_tasks_sorted[task_number - 1].get('name', f'Задача #{task_number}')
            
            # 2. Проверяем существование задачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}", headers=headers) as task_resp:
                if task_resp.status != 200:
                    subtasks_logger.error(f"Задача #{task_number} (ID: {real_task_id}) не найдена. Статус: {task_resp.status}")
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
            
            # 3. Получаем все подзадачи задачи, чтобы найти реальный ID подзадачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}/subtasks", headers=headers) as all_subtasks_resp:
                if all_subtasks_resp.status != 200:
                    subtasks_logger.error(f"Ошибка загрузки подзадач задачи #{task_number} для пользователя {user_id}. Статус: {all_subtasks_resp.status}")
                    await message.answer(f"❌ Ошибка загрузки подзадач задачи #{task_number}")
                    return
                
                all_subtasks = await all_subtasks_resp.json()
                all_subtasks_sorted = sorted(all_subtasks, key=lambda x: x['id'])
                
                if subtask_number < 1 or subtask_number > len(all_subtasks_sorted):
                    subtasks_logger.warning(f"Подзадача #{subtask_number} не найдена в задаче #{task_number} у пользователя {user_id}")
                    await message.answer(f"❌ Подзадача #{subtask_number} не найдена в задаче #{task_number}")
                    return
                
                real_subtask_id = all_subtasks_sorted[subtask_number - 1]['id']
                subtask_data = all_subtasks_sorted[subtask_number - 1]
            
            # 4. Получаем конкретную подзадачу (можно использовать данные из шага 3 или запросить отдельно)
            subtask = subtask_data  # Используем уже полученные данные
            
            subtasks_logger.info(f"Загружена подзадача #{subtask_number} (ID: {real_subtask_id}) задачи #{task_number} для пользователя {user_id}")
            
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
            
            # Экранируем HTML-сущности
            subtask_name = escape(subtask['name'])
            description = escape(subtask.get('description', '')) if subtask.get('description') else ""
            
            response = (
                f"📊 <b>Детальная информация о подзадаче:</b>\n\n"
                f"{status_emoji} <b>{subtask_name}</b>\n"
                f"└ ID подзадачи: <code>{subtask_number}</code>\n"
                f"└ ID задачи: <code>{task_number}</code> ({escape(task_name)})\n"
                f"└ Статус: {status_text}\n"
                f"└ Дедлайн: {deadline}\n"
                f"└ Создана: {created_at}\n\n"
            )
            
            if description:
                response += f"📄 <b>Полное описание:</b>\n{description}\n\n"
            else:
                response += "📄 <b>Описание:</b> отсутствует\n\n"
            
            response += (
                f"💡 <b>Для выполнения:</b> <code>/done_sub {task_number} {subtask_number}</code>\n"
                f"📋 <b>Все подзадачи задачи #{task_number}:</b> <code>/subtasks {task_number}</code>"
            )
            
            await message.answer(response, parse_mode="HTML")
                    
    except aiohttp.ClientError as e:
        subtasks_logger.error(f"Network error in get_subtask for user {user_id}: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        subtasks_logger.error(f"Unexpected error in get_subtask for user {user_id}: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")

@dp.message(Command("done_sub"))
async def cmd_done_subtask(message: types.Message):
    """Выполнить подзадачу (поддерживает два формата)"""
    user_id = message.from_user.id
    username = message.from_user.username or "Без имени пользователя"
    command_text = message.text
    
    subtasks_logger.info(f"Пользователь {user_id} (@{username}) вызвал команду: {command_text}")
    
    if user_id not in user_tokens:
        subtasks_logger.warning(f"Пользователь {user_id} (@{username}) не авторизован для команды /done_sub")
        await message.answer("❌ Сначала войдите: <code>/login логин пароль</code>", parse_mode="HTML")
        return
    
    args = message.text.split()
    token = user_tokens[user_id]
    
    # Определяем формат команды
    if len(args) == 2 and args[1].isdigit():
        # Старый формат: /done_sub номер_подзадачи (по реальному ID)
        subtasks_logger.info(f"Пользователь {user_id} использует старый формат: {command_text}")
        await process_old_done_subtask(message, int(args[1]), token, user_id, username)
    elif len(args) == 3 and args[1].isdigit() and args[2].isdigit():
        # Новый формат: /done_sub номер_задачи номер_подзадачи
        subtasks_logger.info(f"Пользователь {user_id} использует новый формат: {command_text}")
        await process_new_done_subtask(message, int(args[1]), int(args[2]), token, user_id, username)
    else:
        subtasks_logger.warning(f"Неправильный формат команды от пользователя {user_id}: {command_text}")
        await message.answer(
            "❌ Формат команды:\n\n"
            "📌 <b>Новый формат (рекомендуется):</b>\n"
            "<code>/done_sub номер_задачи номер_подзадачи</code>\n\n"
            "📌 <b>Старый формат (устаревший):</b>\n"
            "<code>/done_sub номер_подзадачи</code>\n\n"
            "Примеры:\n"
            "• <code>/done_sub 5 3</code> - выполнить подзадачу №3 задачи №5\n"
            "• <code>/done_sub 87</code> - выполнить подзадачу с ID 87",
            parse_mode="HTML"
        )

async def process_new_done_subtask(message: types.Message, task_number: int, subtask_number: int, token: str, user_id: int, username: str):
    """Обработка нового формата команды /done_sub (два аргумента)"""
    subtasks_logger.info(f"Обработка новой подзадачи: задача #{task_number}, подзадача #{subtask_number} для пользователя {user_id}")
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Получаем все задачи, чтобы найти реальный ID задачи
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as all_tasks_resp:
                if all_tasks_resp.status != 200:
                    subtasks_logger.error(f"Ошибка загрузки задач для пользователя {user_id}. Статус: {all_tasks_resp.status}")
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                all_tasks = await all_tasks_resp.json()
                all_tasks_sorted = sorted(all_tasks, key=lambda x: x['id'])
                
                if task_number < 1 or task_number > len(all_tasks_sorted):
                    subtasks_logger.warning(f"Задача #{task_number} не найдена у пользователя {user_id}")
                    await message.answer(f"❌ Задача #{task_number} не найдена")
                    return
                
                real_task_id = all_tasks_sorted[task_number - 1]['id']
            
            # Получаем все подзадачи задачи, чтобы найти реальный ID подзадачи
            async with session.get(f"{BACKEND_URL}/tasks/{real_task_id}/subtasks", headers=headers) as all_subtasks_resp:
                if all_subtasks_resp.status != 200:
                    subtasks_logger.error(f"Ошибка загрузки подзадач задачи #{task_number} для пользователя {user_id}. Статус: {all_subtasks_resp.status}")
                    await message.answer(f"❌ Ошибка загрузки подзадач задачи #{task_number}")
                    return
                
                all_subtasks = await all_subtasks_resp.json()
                all_subtasks_sorted = sorted(all_subtasks, key=lambda x: x['id'])
                
                if subtask_number < 1 or subtask_number > len(all_subtasks_sorted):
                    subtasks_logger.warning(f"Подзадача #{subtask_number} не найдена в задаче #{task_number} у пользователя {user_id}")
                    await message.answer(f"❌ Подзадача #{subtask_number} не найдена в задаче #{task_number}")
                    return
                
                real_subtask_id = all_subtasks_sorted[subtask_number - 1]['id']
            
            subtasks_logger.info(f"Переключение статуса подзадачи #{subtask_number} (ID: {real_subtask_id}) задачи #{task_number} для пользователя {user_id}")
            
            # Выполняем подзадачу
            async with session.post(
                f"{BACKEND_URL}/tasks/{real_task_id}/subtasks/{real_subtask_id}/toggle", 
                headers=headers
            ) as toggle_resp:
                if toggle_resp.status == 200:
                    subtasks_logger.info(f"Статус подзадачи #{subtask_number} задачи #{task_number} успешно изменен для пользователя {user_id}")
                    await message.answer(f"✅ Статус подзадачи #{subtask_number} задачи #{task_number} изменен")
                else:
                    error_text = await toggle_resp.text()
                    subtasks_logger.error(f"Toggle subtask error for user {user_id}: {toggle_resp.status} - {error_text}")
                    await message.answer("❌ Ошибка при изменении статуса подзадачи")
    except aiohttp.ClientError as e:
        subtasks_logger.error(f"Network error in done_sub for user {user_id}: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        subtasks_logger.error(f"Unexpected error in done_sub for user {user_id}: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")

async def process_old_done_subtask(message: types.Message, subtask_id: int, token: str, user_id: int, username: str):
    """Обработка старого формата команды /done_sub (один аргумент - реальный ID)"""
    subtasks_logger.info(f"Обработка старой подзадачи с ID {subtask_id} для пользователя {user_id}")
    
    try:
        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {token}"}
            
            # Получаем все задачи, чтобы найти, к какой задаче принадлежит подзадача
            async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as resp:
                if resp.status != 200:
                    subtasks_logger.error(f"Ошибка загрузки задач для пользователя {user_id}. Статус: {resp.status}")
                    await message.answer("❌ Ошибка загрузки задач")
                    return
                
                tasks = await resp.json()
                tasks_sorted = sorted(tasks, key=lambda x: x['id'])

                task_id = None
                task_number = None
                
                for task in tasks_sorted:
                    async with session.get(f"{BACKEND_URL}/tasks/{task['id']}/subtasks", headers=headers) as sub_resp:
                        if sub_resp.status == 200:
                            subtasks = await sub_resp.json()
                            for subtask in subtasks:
                                if subtask['id'] == subtask_id:
                                    task_id = task['id']
                                    # Находим порядковый номер задачи
                                    for i, t in enumerate(tasks_sorted, 1):
                                        if t['id'] == task_id:
                                            task_number = i
                                            break
                                    break
                    if task_id:
                        break
                
                if not task_id:
                    subtasks_logger.warning(f"Подзадача с ID {subtask_id} не найдена у пользователя {user_id}")
                    await message.answer(f"❌ Подзадача #{subtask_id} не найдена")
                    return
                
                subtasks_logger.info(f"Найдена задача #{task_number} (ID: {task_id}) для подзадачи {subtask_id}")
                
                # Выполняем подзадачу
                async with session.post(
                    f"{BACKEND_URL}/tasks/{task_id}/subtasks/{subtask_id}/toggle", 
                    headers=headers
                ) as toggle_resp:
                    if toggle_resp.status == 200:
                        if task_number:
                            # Пытаемся найти порядковый номер подзадачи
                            async with session.get(f"{BACKEND_URL}/tasks/{task_id}/subtasks", headers=headers) as sub_resp:
                                if sub_resp.status == 200:
                                    subtasks = await sub_resp.json()
                                    subtasks_sorted = sorted(subtasks, key=lambda x: x['id'])
                                    
                                    # Находим порядковый номер подзадачи
                                    subtask_number = None
                                    for i, subtask in enumerate(subtasks_sorted, 1):
                                        if subtask['id'] == subtask_id:
                                            subtask_number = i
                                            break
                                    
                                    if subtask_number:
                                        subtasks_logger.info(f"Статус подзадачи #{subtask_number} (ID: {subtask_id}) задачи #{task_number} изменен для пользователя {user_id}")
                                        await message.answer(
                                            f"✅ Статус подзадачи #{subtask_number} задачи #{task_number} изменен\n\n"
                                            f"💡 <b>Совет:</b> Теперь используйте новый формат:\n"
                                            f"<code>/done_sub {task_number} {subtask_number}</code>",
                                            parse_mode="HTML"
                                        )
                                    else:
                                        subtasks_logger.info(f"Статус подзадачи с ID {subtask_id} изменен для пользователя {user_id}")
                                        await message.answer(f"✅ Статус подзадачи #{subtask_id} изменен")
                                else:
                                    subtasks_logger.info(f"Статус подзадачи с ID {subtask_id} изменен для пользователя {user_id}")
                                    await message.answer(f"✅ Статус подзадачи #{subtask_id} изменен")
                        else:
                            subtasks_logger.info(f"Статус подзадачи с ID {subtask_id} изменен для пользователя {user_id}")
                            await message.answer(f"✅ Статус подзадачи #{subtask_id} изменен")
                    else:
                        subtasks_logger.error(f"Ошибка при изменении статуса подзадачи {subtask_id} для пользователя {user_id}. Статус: {toggle_resp.status}")
                        await message.answer("❌ Ошибка при изменении статуса")
    except aiohttp.ClientError as e:
        subtasks_logger.error(f"Network error in done_sub (old format) for user {user_id}: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        subtasks_logger.error(f"Unexpected error in done_sub (old format) for user {user_id}: {e}")
        await message.answer("❌ Произошла непредвиденная ошибка")