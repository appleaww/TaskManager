import aiohttp
from aiogram import types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.core import dp, user_tokens, AUTH_URL, BACKEND_URL, logger

# Состояния для пошагового логина
class LoginStates(StatesGroup):
    waiting_for_login = State()
    waiting_for_password = State()

class RegisterStates(StatesGroup):
    waiting_for_username = State()
    waiting_for_login = State()
    waiting_for_password = State()

# Команда /login - начало процесса
@dp.message(Command("login"))
async def cmd_login_start(message: types.Message, state: FSMContext):
    """Начало процесса входа"""
    user_id = message.from_user.id
    
    # Если уже авторизован
    if user_id in user_tokens:
        await message.answer(
            "ℹ️ Вы уже вошли в систему.\n"
            "Используйте `/logout` чтобы выйти.",
            parse_mode="Markdown"
        )
        return
    
    # Проверяем аргументы команды
    args = message.text.split()
    
    # Если пользователь ввел логин и пароль сразу
    if len(args) == 3:
        # Используем старый способ
        _, login, password = args
        await process_login_api(message, login, password)
        return
    
    # Иначе начинаем пошаговый процесс
    await message.answer(
        "🔐 <b>Вход в систему</b>\n\n"
        "Введите ваш <b>логин</b>:",
        parse_mode="HTML"
    )
    await state.set_state(LoginStates.waiting_for_login)

# Обработка логина
@dp.message(LoginStates.waiting_for_login)
async def process_login_step(message: types.Message, state: FSMContext):
    login = message.text.strip()
    
    if not login or len(login) < 3:
        await message.answer(
            "❌ Логин должен содержать минимум 3 символа.\n"
            "Пожалуйста, введите логин еще раз:"
        )
        return
    
    await state.update_data(login=login)
    
    await message.answer(
        f"✅ Логин: <b>{login}</b>\n\n"
        "Теперь введите <b>пароль</b>:",
        parse_mode="HTML"
    )
    await state.set_state(LoginStates.waiting_for_password)

# Обработка пароля и отправка запроса
@dp.message(LoginStates.waiting_for_password)
async def process_password_step(message: types.Message, state: FSMContext):
    password = message.text
    
    # Получаем сохраненный логин
    data = await state.get_data()
    login = data.get('login')
    
    if not login:
        await message.answer("❌ Ошибка: логин не найден. Начните заново: `/login`", parse_mode="Markdown")
        await state.clear()
        return
    
    # Отправляем запрос на API
    await process_login_api(message, login, password, state)

# Функция для отправки запроса на API
async def process_login_api(message: types.Message, login: str, password: str, state: FSMContext = None):
    user_id = message.from_user.id
    
    try:
        async with aiohttp.ClientSession() as session:
            # Отправляем POST запрос на /login с JSON телом
            async with session.post(
                f"{AUTH_URL}/login",
                json={
                    "login": login,
                    "password": password
                }
            ) as resp:
                
                if resp.status == 200:
                    data = await resp.json()
                    token = data["access_token"]
                    
                    # Привязываем telegram_id к пользователю
                    headers = {"Authorization": f"Bearer {token}"}
                    async with session.put(
                        f"{AUTH_URL}/me",
                        headers=headers,
                        json={"telegram_id": user_id}
                    ) as bind_resp:
                        
                        # Сохраняем токен
                        user_tokens[user_id] = token
                        
                        await message.answer(
                            "✅ <b>Успешный вход!</b>\n\n"
                            "Теперь доступны все команды бота.\n"
                            "Используйте `/help` для просмотра команд.",
                            parse_mode="HTML"
                        )
                        
                elif resp.status == 422:
                    error_data = await resp.json()
                    error_detail = error_data.get('detail', [{}])[0]
                    error_msg = error_detail.get('msg', 'Ошибка валидации')
                    
                    await message.answer(f"❌ Ошибка валидации: {error_msg}")
                    
                elif resp.status == 401:
                    await message.answer("❌ Неверный логин или пароль")
                    
                elif resp.status == 404:
                    await message.answer("❌ Пользователь не найден")
                    
                else:
                    error_text = await resp.text()
                    logger.error(f"Login API error {resp.status}: {error_text}")
                    await message.answer(f"❌ Ошибка сервера: неверный логин или пароль")
    
    except aiohttp.ClientError as e:
        logger.error(f"Login network error: {e}")
        await message.answer("❌ Ошибка подключения к серверу")
    except Exception as e:
        logger.error(f"Login error: {e}")
        await message.answer("❌ Произошла ошибка при входе")
    
    # Очищаем состояние
    if state:
        await state.clear()

# # Сохраненная команда для быстрого входа (старый способ)
# @dp.message(F.text.startswith("/login "))
# async def cmd_login_quick(message: types.Message):
#     """Быстрый вход с аргументами"""
#     user_id = message.from_user.id
    
#     if user_id in user_tokens:
#         await message.answer("ℹ️ Вы уже вошли в систему.")
#         return
    
#     args = message.text.split()
#     if len(args) != 3: #         await message.answer(
#             "❌ Формат: `/login логин пароль`\n\n"
#             "Пример: `/login ivan123 mypassword`",
#             parse_mode="Markdown"
#         )
#         return
    
#     _, login, password = args
    
#     await process_login_api(message, login, password)

# Команда /logout
@dp.message(Command("logout"))
async def cmd_logout(message: types.Message):
    user_id = message.from_user.id
    if user_id in user_tokens:
        del user_tokens[user_id]
    await message.answer("✅ Вы вышли из системы")

# Команда /cancel для отмены процесса логина
# Обнови существующую команду /cancel:
@dp.message(Command("cancel"))
async def cmd_cancel_any(message: types.Message, state: FSMContext):
    """Отмена любого активного процесса (логина или регистрации)"""
    current_state = await state.get_state()
    
    if current_state:
        if current_state.startswith("LoginStates"):
            await state.clear()
            await message.answer("❌ Процесс входа отменен")
        elif current_state.startswith("RegisterStates"):
            await state.clear()
            await message.answer("❌ Процесс регистрации отменен")
        else:
            await state.clear()
            await message.answer("❌ Текущая операция отменена")
    else:
        await message.answer("ℹ️ Нет активных операций для отмены")

# ЗАМЕНИ существующую команду /register на эту (или добавь если её нет):

# Команда /register - начало пошаговой регистрации
@dp.message(Command("register"))
async def cmd_register_start(message: types.Message, state: FSMContext):
    """Начало пошаговой регистрации"""
    user_id = message.from_user.id
    
    # Если уже авторизован
    if user_id in user_tokens:
        await message.answer(
            "ℹ️ Вы уже вошли в систему.\n"
            "Используйте /logout чтобы выйти.",
            parse_mode="Markdown"
        )
        return
    
    await message.answer(
        "📝 <b>Регистрация нового пользователя</b>\n\n"
        "Для регистрации нужно ввести:\n"
        "1. <b>Имя пользователя</b> (будет отображаться в системе)\n"
        "2. <b>Логин</b> (для входа в систему)\n"
        "3. <b>Пароль</b> (минимум 6 символов)\n\n"
        "Введите ваше <b>имя пользователя</b>:",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_username)

# Обработка имени пользователя
@dp.message(RegisterStates.waiting_for_username)
async def process_register_username(message: types.Message, state: FSMContext):
    username = message.text.strip()
    
    # Валидация
    if len(username) < 3:
        await message.answer(
            "❌ Имя пользователя должно содержать минимум 3 символа.\n"
            "Пожалуйста, введите имя пользователя еще раз:"
        )
        return
    
    if len(username) > 50:
        await message.answer(
            "❌ Имя пользователя не должно превышать 50 символов.\n"
            "Пожалуйста, введите имя пользователя еще раз:"
        )
        return
    
    await state.update_data(username=username)
    
    await message.answer(
        f"✅ Имя пользователя: <b>{username}</b>\n\n"
        "Теперь введите <b>логин</b> (будет использоваться для входа):",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_login)

# Обработка логина
@dp.message(RegisterStates.waiting_for_login)
async def process_register_login(message: types.Message, state: FSMContext):
    login = message.text.strip()
    
    # Валидация
    if len(login) < 3:
        await message.answer(
            "❌ Логин должен содержать минимум 3 символа.\n"
            "Пожалуйста, введите логин еще раз:"
        )
        return
    
    if len(login) > 30:
        await message.answer(
            "❌ Логин не должен превышать 30 символов.\n"
            "Пожалуйста, введите логин еще раз:"
        )
        return
    
    if ' ' in login:
        await message.answer(
            "❌ Логин не должен содержать пробелов.\n"
            "Пожалуйста, введите логин еще раз:"
        )
        return
    
    await state.update_data(login=login)
    
    await message.answer(
        f"✅ Логин: <b>{login}</b>\n\n"
        "Теперь введите <b>пароль</b> (минимум 6 символов):\n"
        "<i>Сообщение будет видно только вам</i>",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_password)

# Обработка пароля и отправка запроса на API
@dp.message(RegisterStates.waiting_for_password)
async def process_register_password(message: types.Message, state: FSMContext):
    password = message.text
    
    # Валидация пароля
    if len(password) < 6:
        await message.answer(
            "❌ Пароль должен содержать минимум 6 символов.\n"
        )
        return
    
    # Получаем сохраненные данные
    data = await state.get_data()
    username = data.get('username')
    login = data.get('login')
    telegram_id = message.from_user.id
    
    # Отправляем запрос на API
    await process_register_api(message, username, login, password, telegram_id, state)

# Функция для отправки регистрации на API
async def process_register_api(message: types.Message, username: str, login: str, 
                               password: str, telegram_id: int, state: FSMContext = None):
    """Отправляет запрос регистрации на API"""
    
    await message.answer("⏳ Отправляю данные на сервер...")
    
    try:
        async with aiohttp.ClientSession() as session:
            # Отправляем POST запрос на регистрацию
            async with session.post(
                f"{AUTH_URL}/register",
                json={
                    "username": username,
                    "login": login,
                    "password": password
                }
            ) as resp:
                
                logger.info(f"Register API call: URL={AUTH_URL}/register, Status={resp.status}")
                
                if resp.status == 200:
                    # Успешная регистрация
                    data = await resp.json()
                    token = data["access_token"]
                    
                    # Сохраняем токен (пользователь автоматически входит)
                    user_tokens[telegram_id] = token
                    
                    await message.answer(
                        "🎉 <b>Регистрация успешно завершена!</b>\n\n"
                        f"✅ <b>Имя пользователя:</b> {username}\n"
                        f"✅ <b>Логин:</b> {login}\n"
                        f"✅ <b>Telegram ID:</b> {telegram_id}\n\n"
                        "Вы автоматически вошли в систему.\n"
                        "Теперь доступны все команды бота.\n\n"
                        "Используйте `/help` для просмотра доступных команд.",
                        parse_mode="HTML"
                    )
                    
                elif resp.status == 422:
                    # Ошибка валидации
                    error_data = await resp.json()
                    logger.error(f"Register validation error: {error_data}")
                    
                    error_detail = error_data.get('detail', [{}])[0]
                    error_msg = error_detail.get('msg', 'Ошибка валидации')
                    
                    if 'login' in error_msg.lower():
                        await message.answer(
                            "❌ <b>Пользователь с таким логином уже существует.</b>\n\n"
                            "Пожалуйста, начните регистрацию заново с другим логином:\n"
                            "<code>/register</code>",
                            parse_mode="HTML"
                        )
                    else:
                        await message.answer(
                            f"❌ <b>Ошибка валидации:</b> {error_msg}\n\n"
                            "Пожалуйста, начните регистрацию заново:\n"
                            "<code>/register</code>",
                            parse_mode="HTML"
                        )
                    
                elif resp.status == 400:
                    # Пользователь уже существует
                    await message.answer(
                        "❌ <b>Пользователь с таким логином или Telegram ID уже зарегистрирован.</b>\n\n"
                        "Если это вы, используйте команду для входа:\n"
                        "<code>/login логин пароль</code>\n\n"
                        "Или начните регистрацию заново с другими данными:\n"
                        "<code>/register</code>",
                        parse_mode="HTML"
                    )
                    
                else:
                    # Другие ошибки сервера
                    error_text = await resp.text()
                    logger.error(f"Register server error {resp.status}: {error_text}")
                    
                    await message.answer(
                        "❌ <b>Пользователь с таким tg-id уже зарегестрирован</b>\n\n"
                        "Пожалуйста, обратитесь к администратору.",
                        parse_mode="HTML"
                    )
    
    except aiohttp.ClientError as e:
        logger.error(f"Register network error: {e}")
        await message.answer(
            "❌ <b>Ошибка подключения к серверу.</b>\n\n"
            "Не удалось подключиться к серверу регистрации.\n"
            "Проверьте интернет-соединение и попробуйте позже.",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Unexpected error during registration: {e}")
        await message.answer(
            "❌ <b>Непредвиденная ошибка.</b>\n\n"
            "Произошла непредвиденная ошибка при регистрации.\n"
            "Пожалуйста, попробуйте еще раз или обратитесь к администратору.",
            parse_mode="HTML"
        )
    
    # Очищаем состояние FSM
    if state:
        await state.clear()

# БЫСТРАЯ РЕГИСТРАЦИЯ (оставь для обратной совместимости)
@dp.message(F.text.startswith("/register "))
async def cmd_register_quick(message: types.Message):
    """Быстрая регистрация с аргументами (старый формат)"""
    user_id = message.from_user.id
    
    if user_id in user_tokens:
        await message.answer("ℹ️ Вы уже вошли в систему.")
        return
    
    args = message.text.split()
    if len(args) != 4:
        await message.answer(
            "❌ <b>Неверный формат команды.</b>\n\n"
            "Правильный формат:\n"
            "<code>/register имя_пользователя логин пароль</code>\n\n"
            "Или используйте пошаговую регистрацию:\n"
            "<code>/register</code>\n\n"
            "⚠️ <b>Внимание:</b> Пароль будет виден в истории сообщений!",
            parse_mode="HTML"
        )
        return
    
    _, username, login, password = args
    
    # Валидация данных
    if len(username) < 3 or len(login) < 3 or len(password) < 6:
        await message.answer(
            "❌ <b>Требования:</b>\n"
            "• Имя пользователя: минимум 3 символа\n"
            "• Логин: минимум 3 символа\n"
            "• Пароль: минимум 6 символов",
            parse_mode="HTML"
        )
        return
    
    await process_register_api(message, username, login, password, user_id)
# Команда /tasks (оставляем без изменений)
# @dp.message(Command("tasks"))
# async def cmd_tasks(message: types.Message):
#     user_id = message.from_user.id
    
#     if user_id not in user_tokens:
#         await message.answer("❌ Сначала войдите: `/login логин пароль`", parse_mode="Markdown")
#         return
    
#     token = user_tokens[user_id]
    
#     try:
#         async with aiohttp.ClientSession() as session:
#             headers = {"Authorization": f"Bearer {token}"}
#             async with session.get(f"{BACKEND_URL}/tasks", headers=headers) as resp:
#                 if resp.status == 200:
#                     tasks = await resp.json()
                    
#                     if not tasks:
#                         await message.answer("📭 Задач нет")
#                         return
                    
#                     response = "📋 *Ваши задачи:*\n\n"
#                     for task in tasks:
#                         status = "✅" if task.get("is_completed") else "⏳"
#                         response += f"{status} *{task['name']}*\n"
#                         response += f"ID: `{task['id']}`\n"
#                         response += f"Описание: {task.get('description', '')[:50]}...\n\n"
                    
#                     await message.answer(response, parse_mode="Markdown")
#                 else:
#                     await message.answer("❌ Ошибка загрузки задач")
#     except Exception as e:
#         logger.error(f"Tasks error: {e}")
#         await message.answer("❌ Ошибка сервера")