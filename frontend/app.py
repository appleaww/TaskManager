import streamlit as st
import os
import extra_streamlit_components as stx
import time

st.markdown("""
    <style>
        :root {
            color-scheme: dark;
        }
    </style>
""", unsafe_allow_html=True)

st.set_page_config(
    page_title="Task Manager",
    layout="wide",
)

hide_streamlit_style = """
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    /* Убрать декор верхней панели */
    [data-testid="stDecoration"] {
        display: none !important;
    }

    /* Убрать кнопку меню */
    [data-testid="collapsedControl"] {
        display: none !important;
    }

    /* Убрать панель инструментов */
    .stToolbar {
        display: none !important;
    }

    /* Убрать контейнер меню */
    .stApp > header {
        display: none !important;
    }

    /* Убрать отступы от скрытых элементов */
    .stApp {
        margin-top: -50px !important;
        padding-top: 0 !important;
    }

    /* Убрать водяной знак Streamlit */
    .stApp::before {
        display: none !important;
    }

    /* Скрыть элементы управления в iframe */
    iframe {
        display: none !important;
    }
    </style>
"""
st.markdown(hide_streamlit_style, unsafe_allow_html=True)

st.markdown("""
<style>
    /* Основные стили */
    .stApp {
        max-width: none;
        background-color: #0e1117 !important;
        color: white !important;
    }

    .main > div {
        background-color: #0e1117 !important;
    }

    h1, h2, h3 {
        margin-bottom: 1.5rem !important;
        color: white !important;
    }

    /* ОБЫЧНЫЕ КНОПКИ*/
    .stButton button {
        border-radius: 8px;
        padding: 8px 16px;
        font-size: 16px;
        font-weight: 500;
        width: 100%;
        background-color: #2196F3 !important;
        color: white !important;
        border: 1px solid #2196F3 !important;
        min-height: 36px !important;
        height: 36px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    .stButton button:hover {
        background-color: #1976D2 !important;
        border: 1px solid #1976D2 !important;
    }

    /* КНОПКИ В ФОРМАХ*/
    button[kind="formSubmit"] {
        background-color: #4CAF50 !important;
        color: white !important;
        border: 1px solid #4CAF50 !important;
    }

    button[kind="formSubmit"]:hover {
        background-color: #45a049 !important;
        border: 1px solid #45a049 !important;
        color: white !important;
    }

    /*КНОПКА "ЗАВЕРШЕНО"*/
    .green-button {
        background-color: #4CAF50 !important;
        color: white !important;
        border: 1px solid #4CAF50 !important;
        cursor: default !important;
        margin: 0 !important;
        padding: 8px 16px !important;
        min-height: 36px !important;
        height: 36px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    .green-button:hover {
        background-color: #45a049 !important;
        border: 1px solid #45a049 !important;
    }

    .stTextInput input, .stTextArea textarea, .stNumberInput input {
        border-radius: 8px;
        border: 1px solid #555 !important;
        padding: 12px;
        font-size: 16px;
        background-color: #1e1e1e !important;
        color: white !important;
        caret-color: white !important;
    }

    .stTextInput label, .stTextArea label, .stNumberInput label {
        color: white !important;
    }

    .stForm {
        border: 1px solid #444;
        border-radius: 12px;
        padding: 40px;
        background-color: #1e1e1e !important;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        max-width: 600px;
        margin: 0 auto;
    }

    .stForm h3 {
        color: white !important;
    }

    .task-card {
        border: 1px solid #444;
        border-radius: 10px;
        padding: 15px;
        margin-bottom: 10px;
        background-color: #1e1e1e;
        color: white;
    }

    .stRadio > div {
        background-color: #1e1e1e;
        padding: 10px;
        border-radius: 8px;
    }

    .stRadio label {
        color: white !important;
    }

    .subtask-button {
        width: 100% !important;
        margin: 5px 0 !important;
    }

    .overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100vw;
        height: 100vh;
        background-color: rgba(0, 0, 0, 0.7);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 1000;
    }

    .modal {
        background-color: #1e1e1e;
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 4px 8px rgba(0, 0, 0, 0.3);
        text-align: center;
        width: 300px;
        border: 1px solid #444;
    }

    .modal p {
        margin-bottom: 10px;
        font-size: 16px;
        color: white;
    }

    /*Меню*/
    [data-testid="stSidebar"] {
        background-color: #1e2a3a !important;
        border-right: 2px solid #2d3b4d !important;
    }

    [data-testid="stSidebar"] h1 {
        color: white !important;
        border-bottom: 1px solid #2d3b4d;
        padding-bottom: 10px;
        margin-bottom: 20px !important;
    }

    [data-testid="stSidebar"] .stRadio {
        background-color: transparent !important;
    }

    [data-testid="stSidebar"] .stRadio > div {
        background-color: transparent !important;
        padding: 0 !important;
    }

    [data-testid="stSidebar"] .stRadio label {
        color: #c0c0c0 !important;
        padding: 10px 15px !important;
        border-radius: 6px !important;
        margin: 5px 0 !important;
        transition: all 0.3s ease !important;
    }

    [data-testid="stSidebar"] .stRadio label:hover {
        background-color: #2d3b4d !important;
        color: white !important;
    }

    [data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:has(input:checked) {
        background-color: #4CAF50 !important;
        color: white !important;
        font-weight: 600 !important;
    }

    [data-testid="stSidebar"] .stRadio label[data-disabled="true"] {
        opacity: 0.5;
        cursor: not-allowed;
    }

    [data-testid="stSidebar"] hr {
        border-color: #2d3b4d !important;
        margin: 20px 0 !important;
    }

    /* Дополнительные стили */
    .stForm button {
        white-space: nowrap !important;
    }

    .main .block-container {
        padding-top: 1rem !important;
        padding-bottom: 1rem !important;
    }

    /* Кнопки в подзадачах - выравнивание */
    div[data-testid="column"] {
        justify-content: center !important;
        display: flex !important;
        flex-direction: column !important;
    }

   
    div[data-testid="column"] button {
        min-height: 36px !important;
        height: 36px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        margin: 2px 0 !important;
    }

    .stButton {
        margin: 0 !important;
    }
</style>
""", unsafe_allow_html=True)

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8001")
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8002")

from auth_module import handle_auth
from tasks_module import display_tasks, create_task_page


@st.fragment
def get_cookie_manager():
    return stx.CookieManager(key='task_manager_cookie_manager')


cookie_manager = get_cookie_manager()


def init_session():
    if 'token' not in st.session_state:
        cookie_token = cookie_manager.get('token')
        if cookie_token:
            st.session_state.token = cookie_token
            try:
                import requests
                response = requests.post(
                    f"{AUTH_URL}/verify",
                    json={"token": cookie_token},
                    timeout=5
                )
                if response.status_code == 200 and response.json().get("valid"):
                    st.session_state.user = {
                        "user_id": response.json().get("user_id"),
                        "username": response.json().get("username"),
                        "login": response.json().get("login")
                    }
                else:
                    cookie_manager.delete('token')
                    st.session_state.token = None
                    st.session_state.user = None
            except:
                pass
        else:
            st.session_state.token = None

    if 'user' not in st.session_state:
        st.session_state.user = None

    if 'selected_task' not in st.session_state:
        st.session_state.selected_task = None

    if 'session_initialized' not in st.session_state:
        st.session_state.session_initialized = True

    if 'creating_task' not in st.session_state:
        st.session_state.creating_task = False

    if 'task_creation_data' not in st.session_state:
        st.session_state.task_creation_data = None


init_session()

if not st.session_state.token:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        handle_auth(cookie_manager)
else:
    st.markdown("<h1 style='text-align: center;'>Task Manager</h1>", unsafe_allow_html=True)

    with st.sidebar:
        st.title("Навигация")
        page = st.radio(
            "Выберите раздел",
            ["Задачи", "Создать задачу", "Выход"],
            label_visibility="collapsed",
            disabled=st.session_state.creating_task
        )

    if st.session_state.creating_task:
        st.markdown(
            '<div class="overlay"><div class="modal"><p>Creating task...</p><div class="stSpinner"></div></div></div>',
            unsafe_allow_html=True)

        if st.session_state.task_creation_data:
            name, description = st.session_state.task_creation_data
            try:
                import requests
                from utils import get_headers

                payload = {"name": name, "description": description}
                response = requests.post(
                    f"{BACKEND_URL}/tasks",
                    json=payload,
                    headers=get_headers(),
                    timeout=30
                )

                st.session_state.creating_task = False
                st.session_state.task_creation_data = None

                if response.status_code in (200, 201):
                    st.success("Задача успешно создана!")
                else:
                    error_detail = response.json().get('detail', 'Неизвестная ошибка')
                    st.error(f"Ошибка создания задачи: {error_detail}")
            except requests.exceptions.Timeout:
                st.warning("Задача создается, это может занять некоторое время...")
                st.info("Обновите страницу через несколько секунд")
            except Exception as e:
                st.error(f"Ошибка соединения: {str(e)}")
            finally:
                st.session_state.creating_task = False
                st.session_state.task_creation_data = None
                st.rerun()

    if page == "Выход":
        st.session_state.token = None
        st.session_state.user = None
        st.session_state.selected_task = None
        cookie_manager.delete('token')
        st.success("Вы вышли из системы!")
        time.sleep(1)
        st.rerun()
    elif page == "Задачи":
        display_tasks()
    elif page == "Создать задачу":
        create_task_page()