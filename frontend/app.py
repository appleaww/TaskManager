import streamlit as st
import os

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8001")
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8002")

from auth_module import handle_auth
from tasks_module import display_tasks, create_task_page

if 'token' not in st.session_state:
    st.session_state.token = None
if 'user' not in st.session_state:
    st.session_state.user = None
if 'selected_task' not in st.session_state:
    st.session_state.selected_task = None

st.title("Task Manager App")

if not st.session_state.token:
    handle_auth()
else:
    st.sidebar.title("Навигация")
    page = st.sidebar.radio("Выберите раздел", ["Задачи", "Создать задачу", "Выход"])

    if page == "Выход":
        st.session_state.token = None
        st.session_state.user = None
        st.session_state.selected_task = None
        st.rerun()
    elif page == "Задачи":
        display_tasks()
    elif page == "Создать задачу":
        create_task_page()