import aiohttp
from aiogram import types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.core import dp, user_tokens, AUTH_URL, BACKEND_URL, logger

class LoginStates(StatesGroup):
    waiting_for_login = State()
    waiting_for_password = State()

class RegisterStates(StatesGroup):
    waiting_for_username = State()
    waiting_for_login = State()
    waiting_for_password = State()


async def process_login_api(message: types.Message, login: str, password: str, state: FSMContext = None):
    user_id = message.from_user.id
    
    try:
        async with aiohttp.ClientSession() as session:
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
                    
                    # сохранили токен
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
    
    
    if state:
        await state.clear()


@dp.message(Command("login"))
async def cmd_login_start(message: types.Message, state: FSMContext):
    """Начало процесса входа"""
    user_id = message.from_user.id
    
    #  уже авторизован
    if user_id in user_tokens:
        await message.answer(
            "ℹ️ Вы уже вошли в систему.\n"
            "Используйте `/logout` чтобы выйти.",
            parse_mode="Markdown"
        )
        return
    
    args = message.text.split()
    
    if len(args) == 3:
        _, login, password = args
        await process_login_api(message, login, password)
        return
    
    await message.answer(
        "🔐 <b>Вход в систему</b>\n\n"
        "Введите ваш <b>логин</b>:\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(LoginStates.waiting_for_login)

@dp.message(LoginStates.waiting_for_login)
async def process_login_step(message: types.Message, state: FSMContext):
    # Проверяем, не является ли сообщение командой /cancel
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("❌ Процесс входа отменен")
        return
    
    login = message.text.strip()
    
    if not login or len(login) < 3:
        await message.answer(
            "❌ Логин должен содержать минимум 3 символа.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    await state.update_data(login=login)
    
    await message.answer(
        f"✅ Логин: <b>{login}</b>\n\n"
        "Теперь введите <b>пароль</b>:\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(LoginStates.waiting_for_password)

# Обработка пароля и отправка запроса
@dp.message(LoginStates.waiting_for_password)
async def process_password_step(message: types.Message, state: FSMContext):
    # Проверяем, не является ли сообщение командой /cancel
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("❌ Процесс входа отменен")
        return
    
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

# Команда /cancel для отмены процесса логина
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

# Функция для отправки регистрации на API
async def process_register_api(message: types.Message, username: str, login: str, 
                               password: str, telegram_id: int, state: FSMContext = None):
    """Отправляет запрос регистрации на API"""
    
    await message.answer("⏳ Отправляю данные на сервер...")
    
    try:
        async with aiohttp.ClientSession() as session:
            # POST запрос на регистрацию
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
                    # норм регистрация
                    data = await resp.json()
                    token = data["access_token"]
                    
                    # сохр. токен (пользователь автоматически входит)
                    user_tokens[telegram_id] = token
                    
                    await message.answer(
                        "🎉 <b>Регистрация успешно завершена!</b>\n\n"
                        f"✅ <b>Имя пользователя:</b> {username}\n"
                        f"✅ <b>Логин:</b> {login}\n"
                        "Вы автоматически вошли в систему.\n"
                        "Теперь доступны все команды бота.\n\n"
                        "Используйте `/help` для просмотра доступных команд.",
                        parse_mode="HTML"
                    )
                    
                elif resp.status == 422:
                    # ошибка валидации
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
                    # уже существует чел
                    await message.answer(
                        "❌ <b>Пользователь с таким логином или Telegram ID уже зарегистрирован.</b>\n\n"
                        "Если это вы, используйте команду для входа:\n"
                        "<code>/login логин пароль</code>\n\n"
                        "Или начните регистрацию заново с другими данными:\n"
                        "<code>/register</code>",
                        parse_mode="HTML"
                    )
                    
                else:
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
            "Проверьте интернет-соединение и попробуйте позже."
        )
    except Exception as e:
        logger.error(f"Unexpected error during registration: {e}")
        await message.answer(
            "❌ <b>Непредвиденная ошибка.</b>\n\n"
            "Произошла непредвиденная ошибка при регистрации.\n"
            "Пожалуйста, попробуйте еще раз или обратитесь к администратору."
        )
    
    if state:
        await state.clear()

@dp.message(Command("register"))
async def cmd_register_start(message: types.Message, state: FSMContext):
    """Начало пошаговой регистрации"""
    user_id = message.from_user.id
    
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
        "1. <b>Имя пользователя</b> \n"
        "2. <b>Логин</b>\n"
        "3. <b>Пароль</b> (минимум 6 символов)\n\n"
        "Введите ваше <b>имя пользователя</b>:\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_username)

@dp.message(RegisterStates.waiting_for_username)
async def process_register_username(message: types.Message, state: FSMContext):
    # Проверяем, не является ли сообщение командой /cancel
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("❌ Процесс регистрации отменен")
        return
    
    username = message.text.strip()
    
    # Валидация
    if len(username) < 3:
        await message.answer(
            "❌ Имя пользователя должно содержать минимум 3 символа.\n"
            "Пожалуйста, введите имя пользователя еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    if len(username) > 50:
        await message.answer(
            "❌ Имя пользователя не должно превышать 50 символов.\n"
            "Пожалуйста, введите имя пользователя еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    await state.update_data(username=username)
    
    await message.answer(
        f"✅ Имя пользователя: <b>{username}</b>\n\n"
        "Теперь введите <b>логин</b> (будет использоваться для входа):\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_login)

# Обработка логина
@dp.message(RegisterStates.waiting_for_login)
async def process_register_login(message: types.Message, state: FSMContext):
    # Проверяем, не является ли сообщение командой /cancel
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("❌ Процесс регистрации отменен")
        return
    
    login = message.text.strip()
    
    # Валидация
    if len(login) < 3:
        await message.answer(
            "❌ Логин должен содержать минимум 3 символа.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    if len(login) > 30:
        await message.answer(
            "❌ Логин не должен превышать 30 символов.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    if ' ' in login:
        await message.answer(
            "❌ Логин не должен содержать пробелов.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    await state.update_data(login=login)
    
    await message.answer(
        f"✅ Логин: <b>{login}</b>\n\n"
        "Теперь введите <b>пароль</b> (минимум 6 символов):\n"
        "<i>Сообщение будет видно только вам</i>\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_password)

# Обработка пароля и отправка запроса на API
@dp.message(RegisterStates.waiting_for_password)
async def process_register_password(message: types.Message, state: FSMContext):
    # Проверяем, не является ли сообщение командой /cancel
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("❌ Процесс регистрации отменен")
        return
    
    password = message.text
    
    # Валидация пароля
    if len(password) < 6:
        await message.answer(
            "❌ Пароль должен содержать минимум 6 символов.\n"
            "Пожалуйста, введите пароль еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    # Получаем сохраненные данные
    data = await state.get_data()
    username = data.get('username')
    login = data.get('login')
    telegram_id = message.from_user.id
    
    # Отправляем запрос на API
    await process_register_api(message, username, login, password, telegram_id, state)

# Команда /logout
@dp.message(Command("logout"))
async def cmd_logout(message: types.Message):
    user_id = message.from_user.id
    if user_id in user_tokens:
        del user_tokens[user_id]
    await message.answer("✅ Вы вышли из системы")