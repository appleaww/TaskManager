import aiohttp
from aiogram import types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.core import dp, user_tokens, AUTH_URL, BACKEND_URL, logger
import logging
from datetime import datetime

log_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

file_handler = logging.FileHandler('bot.log', encoding='utf-8')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(log_formatter)


console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(log_formatter)


logger.addHandler(file_handler)
logger.addHandler(console_handler)
logger.setLevel(logging.INFO)

class LoginStates(StatesGroup):
    waiting_for_login = State()
    waiting_for_password = State()

class RegisterStates(StatesGroup):
    waiting_for_username = State()
    waiting_for_login = State()
    waiting_for_password = State()


async def process_login_api(message: types.Message, login: str, password: str, state: FSMContext = None):
    user_id = message.from_user.id
    
    logger.info(f"Пользователь {user_id} начал процесс входа с логином: {login}")
    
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
                    
                
                    user_tokens[user_id] = token
                    
                    logger.info(f"Успешный вход пользователя {user_id} с логином: {login}")
                    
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
                    
                    logger.error(f"Ошибка валидации при входе пользователя {user_id}: {error_msg}")
                    
                    await message.answer(f"❌ Ошибка валидации: {error_msg}")
                    
                elif resp.status == 401:
                    logger.warning(f"Неверный логин или пароль для пользователя {user_id}, логин: {login}")
                    await message.answer("❌ Неверный логин или пароль")
                    
                elif resp.status == 404:
                    logger.warning(f"Пользователь не найден: {login} (ID: {user_id})")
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
    
    logger.info(f"Команда /login от пользователя {user_id}")
    
  
    if user_id in user_tokens:
        logger.info(f"Пользователь {user_id} уже авторизован")
        await message.answer(
            "ℹ️ Вы уже вошли в систему.\n"
            "Используйте `/logout` чтобы выйти.",
            parse_mode="Markdown"
        )
        return
    
    args = message.text.split()
    
    
    await message.answer(
        "🔐 <b>Вход в систему</b>\n\n"
        "Введите ваш <b>логин</b>:\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(LoginStates.waiting_for_login)

@dp.message(LoginStates.waiting_for_login)
async def process_login_step(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    
    if message.text.strip() == "/cancel":
        logger.info(f"Пользователь {user_id} отменил процесс входа на этапе логина")
        await state.clear()
        await message.answer("❌ Процесс входа отменен")
        return
    
    login = message.text.strip()
    
    if not login or len(login) < 3:
        logger.warning(f"Пользователь {user_id} ввел слишком короткий логин: {login}")
        await message.answer(
            "❌ Логин должен содержать минимум 3 символа.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    await state.update_data(login=login)
    
    logger.info(f"Пользователь {user_id} ввел логин: {login}")
    
    await message.answer(
        f"✅ Логин: <b>{login}</b>\n\n"
        "Теперь введите <b>пароль</b>:\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(LoginStates.waiting_for_password)


@dp.message(LoginStates.waiting_for_password)
async def process_password_step(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    if message.text.strip() == "/cancel":
        logger.info(f"Пользователь {user_id} отменил процесс входа на этапе пароля")
        await state.clear()
        await message.answer("❌ Процесс входа отменен")
        return
    
    password = message.text
    
    data = await state.get_data()
    login = data.get('login')
    
    if not login:
        logger.error(f"Логин не найден в состоянии для пользователя {user_id}")
        await message.answer("❌ Ошибка: логин не найден. Начните заново: `/login`", parse_mode="Markdown")
        await state.clear()
        return
    
    logger.info(f"Пользователь {user_id} ввел пароль для логина: {login}")
    
    await process_login_api(message, login, password, state)


@dp.message(Command("cancel"))
async def cmd_cancel_any(message: types.Message, state: FSMContext):
    """Отмена любого активного процесса (логина или регистрации)"""
    user_id = message.from_user.id
    current_state = await state.get_state()
    
    logger.info(f"Команда /cancel от пользователя {user_id}, текущее состояние: {current_state}")
    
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


async def process_register_api(message: types.Message, username: str, login: str, 
                               password: str, telegram_id: int, state: FSMContext = None):
    """Отправляет запрос регистрации на API"""
    
    logger.info(f"Начало регистрации пользователя {telegram_id} с логином: {login}, именем: {username}")
    
    await message.answer("⏳ Отправляю данные на сервер...")
    
    try:
        async with aiohttp.ClientSession() as session:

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

                    data = await resp.json()
                    token = data["access_token"]
                    
                    user_tokens[telegram_id] = token
                    
                    logger.info(f"Успешная регистрация пользователя {telegram_id}: логин={login}, имя={username}")
                    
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
                   
                    error_data = await resp.json()
                    logger.error(f"Register validation error: {error_data}")
                    
                    error_detail = error_data.get('detail', [{}])[0]
                    error_msg = error_detail.get('msg', 'Ошибка валидации')
                    
                    if 'login' in error_msg.lower():
                        logger.warning(f"Попытка регистрации с существующим логином: {login} (пользователь {telegram_id})")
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
                
                    logger.warning(f"Пользователь с таким логином уже зарегистрирован: {telegram_id}, логин={login}")
                    await message.answer(
                        "❌ <b>Пользователь с таким логином уже зарегистрирован.</b>\n\n"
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
    
    logger.info(f"Команда /register от пользователя {user_id}")
    
    if user_id in user_tokens:
        logger.info(f"Пользователь {user_id} уже авторизован, пытается зарегистрироваться")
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
    user_id = message.from_user.id

    if message.text.strip() == "/cancel":
        logger.info(f"Пользователь {user_id} отменил регистрацию на этапе имени пользователя")
        await state.clear()
        await message.answer("❌ Процесс регистрации отменен")
        return
    
    username = message.text.strip()
    
    if len(username) < 3:
        logger.warning(f"Пользователь {user_id} ввел слишком короткое имя: {username}")
        await message.answer(
            "❌ Имя пользователя должно содержать минимум 3 символа.\n"
            "Пожалуйста, введите имя пользователя еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    if len(username) > 50:
        logger.warning(f"Пользователь {user_id} ввел слишком длинное имя: {username}")
        await message.answer(
            "❌ Имя пользователя не должно превышать 50 символов.\n"
            "Пожалуйста, введите имя пользователя еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    await state.update_data(username=username)
    
    logger.info(f"Пользователь {user_id} ввел имя пользователя: {username}")
    
    await message.answer(
        f"✅ Имя пользователя: <b>{username}</b>\n\n"
        "Теперь введите <b>логин</b> (будет использоваться для входа):\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_login)


@dp.message(RegisterStates.waiting_for_login)
async def process_register_login(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    if message.text.strip() == "/cancel":
        logger.info(f"Пользователь {user_id} отменил регистрацию на этапе логина")
        await state.clear()
        await message.answer("❌ Процесс регистрации отменен")
        return
    
    login = message.text.strip()
    
    if len(login) < 3:
        logger.warning(f"Пользователь {user_id} ввел слишком короткий логин: {login}")
        await message.answer(
            "❌ Логин должен содержать минимум 3 символа.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    if len(login) > 30:
        logger.warning(f"Пользователь {user_id} ввел слишком длинный логин: {login}")
        await message.answer(
            "❌ Логин не должен превышать 30 символов.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    if ' ' in login:
        logger.warning(f"Пользователь {user_id} ввел логин с пробелами: {login}")
        await message.answer(
            "❌ Логин не должен содержать пробелов.\n"
            "Пожалуйста, введите логин еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    await state.update_data(login=login)
    
    logger.info(f"Пользователь {user_id} ввел логин: {login}")
    
    await message.answer(
        f"✅ Логин: <b>{login}</b>\n\n"
        "Теперь введите <b>пароль</b> (минимум 6 символов):\n"
        "<i>Сообщение будет видно только вам</i>\n"
        "❌ <i>Для отмены введите /cancel</i>",
        parse_mode="HTML"
    )
    await state.set_state(RegisterStates.waiting_for_password)


@dp.message(RegisterStates.waiting_for_password)
async def process_register_password(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    if message.text.strip() == "/cancel":
        logger.info(f"Пользователь {user_id} отменил регистрацию на этапе пароля")
        await state.clear()
        await message.answer("❌ Процесс регистрации отменен")
        return
    
    password = message.text
    
    if len(password) < 6:
        logger.warning(f"Пользователь {user_id} ввел слишком короткий пароль")
        await message.answer(
            "❌ Пароль должен содержать минимум 6 символов.\n"
            "Пожалуйста, введите пароль еще раз:\n"
            "❌ <i>Для отмены введите /cancel</i>",
            parse_mode="HTML"
        )
        return
    
    data = await state.get_data()
    username = data.get('username')
    login = data.get('login')
    telegram_id = message.from_user.id
    
    logger.info(f"Пользователь {user_id} ввел пароль для регистрации. Данные: имя={username}, логин={login}")
    
    await process_register_api(message, username, login, password, telegram_id, state)


@dp.message(Command("logout"))
async def cmd_logout(message: types.Message):
    user_id = message.from_user.id
    logger.info(f"Команда /logout от пользователя {user_id}")
    
    if user_id in user_tokens:
        logger.info(f"Пользователь {user_id} вышел из системы")
        del user_tokens[user_id]
    await message.answer("✅ Вы вышли из системы")