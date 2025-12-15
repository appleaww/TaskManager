import streamlit as st
import requests

from config import AUTH_URL

def login(login_str, password):
    try:
        response = requests.post(
            f"{AUTH_URL}/login",
            json={"login": login_str, "password": password}
        )
        if response.status_code == 200:
            data = response.json()
            st.session_state.token = data['access_token']
            st.session_state.user = data
            st.success("Успешный вход!")
            st.rerun()
        else:
            st.error(f"Ошибка входа: {response.json().get('detail', 'Неизвестная ошибка')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")

def register(username, reg_login, reg_password, telegram_id=None):
    try:
        payload = {
            "username": username,
            "login": reg_login,
            "password": reg_password,
            "telegram_id": telegram_id
        }
        response = requests.post(f"{AUTH_URL}/register", json=payload)
        if response.status_code == 200:
            st.success("Регистрация успешна! Теперь войдите.")
        else:
            st.error(f"Ошибка регистрации: {response.json().get('detail', 'Неизвестная ошибка')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")

def handle_auth():
    tab1, tab2 = st.tabs(["Вход", "Регистрация"])

    with tab1:
        st.subheader("Вход")
        login_str = st.text_input("Логин", key="login_input")
        password = st.text_input("Пароль", type="password", key="password_input")
        if st.button("Войти", key="login_button"):
            login(login_str, password)

    with tab2:
        st.subheader("Регистрация")
        username = st.text_input("Имя пользователя", key="reg_username")
        reg_login = st.text_input("Логин (для входа)", key="reg_login")
        reg_password = st.text_input("Пароль", type="password", key="reg_password")
        telegram_id = st.number_input("Telegram ID (опционально)", min_value=0, value=0, key="telegram_id")
        if st.button("Зарегистрироваться", key="register_button"):
            register(username, reg_login, reg_password, telegram_id if telegram_id > 0 else None)