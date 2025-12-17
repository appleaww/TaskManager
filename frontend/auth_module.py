import streamlit as st
import requests

from config import AUTH_URL


def parse_auth_error(response):
    try:
        error_data = response.json()
        detail = error_data.get('detail', 'Неизвестная ошибка')

        if response.status_code == 401:
            return "Неверный логин или пароль"
        elif response.status_code == 404:
            return "Пользователь не найден"
        elif response.status_code == 500:
            return "Неверный логин или пароль"

        if isinstance(detail, str):
            detail_lower = detail.lower()
            if any(phrase in detail_lower for phrase in ['not found', 'не найден', 'user not found']):
                return "Пользователь с таким логином не найден"
            elif any(phrase in detail_lower for phrase in ['incorrect password', 'неверный пароль', 'wrong password']):
                return "Неверный пароль"
            elif 'server error' in detail_lower or 'ошибка сервера' in detail_lower:
                return "Неверный логин или пароль"
            else:
                return detail

        return "Ошибка аутентификации"

    except:
        return "Ошибка сервера. Попробуйте позже"


def login_callback(cookie_manager):
    if 'login_input' not in st.session_state or 'password_input' not in st.session_state:
        st.session_state.login_error = "Пожалуйста, заполните все поля"
        return

    login_str = st.session_state.login_input
    password = st.session_state.password_input

    if not login_str or not password:
        st.session_state.login_error = "Пожалуйста, заполните все поля"
        return

    try:
        response = requests.post(
            f"{AUTH_URL}/login",
            json={"login": login_str, "password": password},
            timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            st.session_state.token = data['access_token']
            verify_response = requests.post(
                f"{AUTH_URL}/verify",
                json={"token": data['access_token']},
                timeout=5
            )

            if verify_response.status_code == 200:
                verify_data = verify_response.json()
                st.session_state.user = {
                    "user_id": verify_data.get("user_id"),
                    "username": verify_data.get("username"),
                    "login": verify_data.get("login")
                }
            else:
                st.session_state.user = {"username": "User", "login": login_str}
            cookie_manager.set('token', data['access_token'], key='auth_token_cookie')
        else:
            error_message = parse_auth_error(response)
            st.session_state.login_error = error_message

    except Exception as e:
        st.session_state.login_error = f"Ошибка соединения: {str(e)}"
def register_callback(cookie_manager):
    if 'reg_username' not in st.session_state or 'reg_login' not in st.session_state or 'reg_password' not in st.session_state:
        st.session_state.register_error = "Пожалуйста, заполните обязательные поля"
        return

    username = st.session_state.reg_username
    reg_login = st.session_state.reg_login
    reg_password = st.session_state.reg_password

    if not username or not reg_login or not reg_password:
        st.session_state.register_error = "Пожалуйста, заполните обязательные поля"
        return

    try:
        payload = {
            "username": username,
            "login": reg_login,
            "password": reg_password,
        }
        response = requests.post(f"{AUTH_URL}/register", json=payload, timeout=10)
        if response.status_code == 200:
            data = response.json()

            st.session_state.token = data['access_token']
            st.session_state.user = {
                "username": username,
                "login": reg_login
            }

            if cookie_manager:
                cookie_manager.set('token', data['access_token'], key='auth_token_cookie')
        else:
            error_data = response.json()
            detail = error_data.get('detail', 'Неизвестная ошибка')

            if isinstance(detail, list):
                error_messages = []
                for error in detail:
                    field = error.get('loc', [])[-1] if isinstance(error.get('loc'), list) and len(
                        error.get('loc', [])) > 0 else 'поле'
                    msg = error.get('msg', '')
                    field_names = {
                        'username': 'username',
                        'login': 'login',
                        'password': 'password'
                    }

                    field_name = field_names.get(field, field)
                    if 'String should have at least' in msg:
                        min_length = error.get('ctx', {}).get('min_length', 0)
                        error_messages.append(f"{field_name} должен содержать не менее {min_length} символов")
                    elif 'value is not a valid' in msg:
                        error_messages.append(f"{field_name} имеет недопустимый формат")
                    elif 'already exists' in msg.lower():
                        error_messages.append(f"Пользователь с таким {field_name} уже существует")
                    else:
                        error_messages.append(f"{field_name}: {msg}")

                error_text = ", ".join(error_messages)
                st.session_state.register_error = f"Ошибка регистрации: {error_text}"
            elif isinstance(detail, str):
                st.session_state.register_error = f"Ошибка регистрации: {detail}"
            else:
                st.session_state.register_error = f"Ошибка регистрации: Неизвестная ошибка"

    except Exception as e:
        st.session_state.register_error = f"Ошибка соединения: {str(e)}"
def handle_auth(cookie_manager):
    tab1, tab2 = st.tabs(["Вход", "Регистрация"])

    with tab1:
        st.markdown("<h3 style='text-align: center;'>Вход в систему</h3>", unsafe_allow_html=True)
        with st.form("login_form"):
            st.text_input("Login", key="login_input")
            st.text_input("Password", type="password", key="password_input")
            st.markdown("<div style='text-align: center;'>", unsafe_allow_html=True)
            st.form_submit_button("Войти", on_click=login_callback, args=(cookie_manager,), type="primary")
            st.markdown("</div>", unsafe_allow_html=True)
        if 'login_error' in st.session_state:
            st.error(st.session_state.login_error)
            del st.session_state.login_error

    with tab2:
        st.markdown("<h3 style='text-align: center;'>Регистрация</h3>", unsafe_allow_html=True)
        with st.form("register_form"):
            st.text_input("Username", key="reg_username")
            st.text_input("Login", key="reg_login")
            st.text_input("Password", type="password", key="reg_password")
            st.markdown("<div style='text-align: center;'>", unsafe_allow_html=True)
            st.form_submit_button("Зарегистрироваться", on_click=register_callback, args=(cookie_manager,), type="primary")
            st.markdown("</div>", unsafe_allow_html=True)
        if 'register_error' in st.session_state:
            st.error(st.session_state.register_error)
            del st.session_state.register_error