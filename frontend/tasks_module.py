import streamlit as st
import requests
import time
from datetime import datetime

from config import BACKEND_URL
from utils import get_headers


def fetch_tasks():
    try:
        response = requests.get(f"{BACKEND_URL}/tasks", headers=get_headers())
        if response.status_code == 200:
            tasks = response.json()
            for task in tasks:
                try:
                    subtasks_response = requests.get(
                        f"{BACKEND_URL}/tasks/{task['id']}/subtasks",
                        headers=get_headers()
                    )
                    if subtasks_response.status_code == 200:
                        task['subtasks'] = subtasks_response.json()
                    else:
                        task['subtasks'] = []
                except:
                    task['subtasks'] = []
            return tasks
        else:
            st.error("Ошибка загрузки задач")
            return []
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")
        return []


def toggle_task(task_id):
    try:
        response = requests.post(f"{BACKEND_URL}/tasks/{task_id}/toggle", headers=get_headers())
        if response.status_code == 200:
            st.success("Статус задачи изменен!")
            if 'selected_task' in st.session_state and st.session_state.selected_task == task_id:
                st.session_state.selected_task = None
            return True
        else:
            st.error(f"Ошибка: {response.json().get('detail')}")
            return False
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")
        return False


def delete_task(task_id):
    try:
        response = requests.delete(f"{BACKEND_URL}/tasks/{task_id}", headers=get_headers())
        if response.status_code == 204:
            st.success("Задача удалена!")
        else:
            st.error(f"Ошибка удаления задачи: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")


def display_tasks():
    st.subheader("Ваши задачи")
    tasks = fetch_tasks()

    if not tasks:
        st.info("У вас пока нет задач. Создайте первую задачу!")
        return

    active_tasks = [task for task in tasks if not task['is_completed']]

    if not active_tasks:
        st.info("У вас нет активных задач. Все задачи завершены!")
        if st.button("Показать завершенные задачи"):
            completed_tasks = [task for task in tasks if task['is_completed']]
            if completed_tasks:
                st.subheader("Завершенные задачи")
                for task in completed_tasks:
                    st.info(f"✓ {task['name']} - {task['description'][:100]}")
    else:
        for task in active_tasks:
            with st.container():
                col1, col2, col3 = st.columns([4, 1, 1])

                with col1:
                    if task['description']:
                        st.caption(f"{task['description'][:100]}{'...' if len(task['description']) > 100 else ''}")
                    subtasks_count = len(task.get('subtasks', []))
                    if subtasks_count > 0:
                        completed_subtasks = sum(
                            1 for stask in task.get('subtasks', []) if stask.get('is_completed', False))
                        st.caption(f"Статистика подзадачи: {completed_subtasks}/{subtasks_count} выполнено")

                with col2:
                    button_text = "Показать подзадачи" if st.session_state.selected_task != task[
                        'id'] else "Закрыть подзадачи"
                    if st.button(button_text,
                                 key=f"show_{task['id']}",
                                 help="Показать подзадачи и информацию про них"):
                        if st.session_state.selected_task == task['id']:
                            st.session_state.selected_task = None
                        else:
                            st.session_state.selected_task = task['id']
                        st.rerun()

                with col3:
                    if st.button("Завершить задачу",
                                 key=f"toggle_{task['id']}",
                                 help="Завершить задачу (она переместится в архив)"):
                        toggle_task(task['id'])
                        st.rerun()

                st.divider()

    if st.session_state.selected_task:
        selected_task_data = next((t for t in tasks if t['id'] == st.session_state.selected_task), None)
        if selected_task_data:
            from subtasks_module import display_task_details
            display_task_details(st.session_state.selected_task)

def create_task_page():
    st.markdown("<h2 style='text-align: center;'>Создать новую задачу</h2>", unsafe_allow_html=True)

    with st.container():
        col1, col2, col3 = st.columns([1, 2, 1])

        with col2:
            with st.form("create_task_form", clear_on_submit=True):
                name = st.text_input("Название задачи")
                description = st.text_area("Описание задачи", height=150)

                col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])
                with col_btn2:
                    submit = st.form_submit_button("Создать задачу", use_container_width=True)

                if submit:
                    if not name or not description:
                        st.error("Пожалуйста, заполните все поля")
                    else:
                        st.session_state.task_creation_data = (name, description)
                        st.session_state.creating_task = True
                        st.rerun()