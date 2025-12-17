import streamlit as st
import requests

from config import AUTH_URL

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
            st.session_state.login_error = f"Ошибка входа: {response.json().get('detail', 'Неизвестная ошибка')}"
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
            st.session_state.register_error = f"Ошибка регистрации: {response.json().get('detail', 'Неизвестная ошибка')}"
    except Exception as e:
        st.session_state.register_error = f"Ошибка соединения: {str(e)}"


def handle_auth(cookie_manager):
    tab1, tab2 = st.tabs(["Вход", "Регистрация"])

    with tab1:
        st.markdown("<h3 style='text-align: center;'>Вход в систему</h3>", unsafe_allow_html=True)
        with st.form("login_form"):
            st.text_input("Логин", key="login_input")
            st.text_input("Пароль", type="password", key="password_input")
            st.markdown("<div style='text-align: center;'>", unsafe_allow_html=True)
            st.form_submit_button("Войти", on_click=login_callback, args=(cookie_manager,), type="primary")
            st.markdown("</div>", unsafe_allow_html=True)
        if 'login_error' in st.session_state:
            st.error(st.session_state.login_error)
            del st.session_state.login_error

    with tab2:
        st.markdown("<h3 style='text-align: center;'>Регистрация</h3>", unsafe_allow_html=True)
        with st.form("register_form"):
            st.text_input("Имя пользователя", key="reg_username")
            st.text_input("Логин (для входа)", key="reg_login")
            st.text_input("Пароль", type="password", key="reg_password")
            st.markdown("<div style='text-align: center;'>", unsafe_allow_html=True)
            st.form_submit_button("Зарегистрироваться", on_click=register_callback, args=(cookie_manager,), type="primary")
            st.markdown("</div>", unsafe_allow_html=True)
        if 'register_error' in st.session_state:
            st.error(st.session_state.register_error)
            del st.session_state.register_error