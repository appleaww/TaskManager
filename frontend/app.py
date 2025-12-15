import streamlit as st
import os
import extra_streamlit_components as stx
import time

st.set_page_config(
    page_title="Task Manager",
    layout="wide"
)
st.markdown("""
<style>
    .stApp {
        max-width: none; 
    }

    h1, h2, h3 {
        margin-bottom: 1.5rem !important;
    }

    .stButton button {
        border-radius: 8px;
        padding: 10px 24px;
        font-size: 16px;
        font-weight: 500;
    }

    .stTextInput input, .stTextArea textarea {
        border-radius: 8px;
        border: 1px solid #ddd;
        padding: 12px;
        font-size: 16px;
    }

    .stForm {
        border: 1px solid #e9ecef;
        border-radius: 12px;
        padding: 30px;
        background-color: white;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05);
    }

    .task-card {
        border: 1px solid #e0e0e0;
        border-radius: 10px;
        padding: 15px;
        margin-bottom: 10px;
        background-color: #f9f9f9;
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


init_session()

if not st.session_state.token:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        handle_auth(cookie_manager)
else:
    st.markdown("<h1>Task Manager</h1>", unsafe_allow_html=True)

    with st.sidebar:
        st.title("Навигация")
        page = st.radio(
            "Выберите раздел",
            ["Задачи", "Создать задачу", "Выход"],
            label_visibility="collapsed"
        )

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