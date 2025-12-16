import aiohttp
from aiogram import types
from aiogram.filters import Command
from bot.core import dp, user_tokens, AUTH_URL, BACKEND_URL, logger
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


@dp.message(Command("register"))
async def cmd_register(message: types.Message):
    user_id = message.from_user.id
    args = message.text.split()
    
    if len(args) != 4:
        await message.answer(
            "❌ Формат: `/register имя_пользователя логин пароль`\n\n"
            "Пример: `/register Иван Иванов ivan123 mypassword`\n\n"
            "⚠️ *Внимание:* Пароль будет виден в истории сообщений!",
            parse_mode="Markdown"
        )
        return
    
    _, username, login, password = args
    
    # Проверка минимальных требований
    if len(username) < 3:
        await message.answer("❌ Имя пользователя должно содержать минимум 3 символа")
        return
    
    if len(login) < 3:
        await message.answer("❌ Логин должен содержать минимум 3 символа")
        return
    
    if len(password) < 6:
        await message.answer("❌ Пароль должен содержать минимум 6 символов")
        return
    
    try:
        async with aiohttp.ClientSession() as session:
            # Отправляем запрос на регистрацию
            async with session.post(
                f"{AUTH_URL}/register",
                json={
                    "username": username,
                    "login": login,
                    "password": password,
                    "telegram_id": user_id
                }
            ) as resp:
                
                if resp.status == 200:
                    # Успешная регистрация
                    data = await resp.json()
                    token = data["access_token"]
                    
                    # Сохраняем токен (пользователь автоматически входит)
                    user_tokens[user_id] = token
                    
                    await message.answer(
                        "✅ *Регистрация успешна!*\n\n"
                        f"👤 *Имя пользователя:* {username}\n"
                        f"🔑 *Логин:* {login}\n"
                        f"🆔 *Telegram ID:* {user_id}\n\n"
                        "Вы автоматически вошли в систему. Теперь доступны все команды!",
                        parse_mode="Markdown"
                    )
                    
                elif resp.status == 422:
                    # Ошибка валидации
                    error_data = await resp.json()
                    error_detail = error_data.get('detail', [{}])[0]
                    error_msg = error_detail.get('msg', 'Ошибка валидации')
                    
                    if 'login' in error_msg.lower():
                        await message.answer("❌ Пользователь с таким логином уже существует")
                    else:
                        await message.answer(f"❌ Ошибка валидации: {error_msg}")
                        
                elif resp.status == 400:
                    # Пользователь уже существует
                    await message.answer(
                        "❌ Пользователь с таким логином или Telegram ID уже существует\n\n"
                        "Если это вы, используйте: `/login логин пароль`"
                    )
                    
                else:
                    # Другие ошибки сервера
                    await message.answer(f"❌ Ошибка сервера: статус {resp.status}")
                    
    except aiohttp.ClientError as e:
        logger.error(f"Register network error: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        logger.error(f"Register error: {e}")
        await message.answer("❌ Произошла ошибка при регистрации")