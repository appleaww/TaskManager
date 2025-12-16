import streamlit as st
import requests
import time

from config import AUTH_URL


def login(login_str, password, cookie_manager):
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

            st.success("Успешный вход! Восстанавливаем сессию...")
            time.sleep(1)
            st.rerun()
        else:
            st.error(f"Ошибка входа: {response.json().get('detail', 'Неизвестная ошибка')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")


def register(username, reg_login, reg_password, telegram_id=None, cookie_manager=None):
    try:
        payload = {
            "username": username,
            "login": reg_login,
            "password": reg_password,
            "telegram_id": telegram_id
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

            st.success("Регистрация успешна! Вы автоматически вошли в систему.")
            time.sleep(1)
            st.rerun()
        else:
            st.error(f"Ошибка регистрации: {response.json().get('detail', 'Неизвестная ошибка')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")


def handle_auth(cookie_manager):
    tab1, tab2 = st.tabs(["Вход", "Регистрация"])

    with tab1:
        st.markdown("<h3 style='text-align: center;'>Вход в систему</h3>", unsafe_allow_html=True)

        login_str = st.text_input("Логин", key="login_input")
        password = st.text_input("Пароль", type="password", key="password_input")

        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("Войти", key="login_button", use_container_width=True):
                if login_str and password:
                    login(login_str, password, cookie_manager)
                else:
                    st.error("Пожалуйста, заполните все поля")

    with tab2:
        st.markdown("<h3 style='text-align: center;'>Регистрация</h3>", unsafe_allow_html=True)

        username = st.text_input("Имя пользователя", key="reg_username")
        reg_login = st.text_input("Логин (для входа)", key="reg_login")
        reg_password = st.text_input("Пароль", type="password", key="reg_password")
        telegram_id = st.number_input("Telegram ID (опционально)", min_value=0, value=0, key="telegram_id")

        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("Зарегистрироваться", key="register_button", use_container_width=True):
                if username and reg_login and reg_password:
                    register(username, reg_login, reg_password, telegram_id if telegram_id > 0 else None,
                             cookie_manager)
                else:
                    st.error("Пожалуйста, заполните обязательные поля")