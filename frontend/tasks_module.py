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
            return response.json()
        else:
            st.error(f"Ошибка: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")

def delete_task(task_id):
    try:
        response = requests.delete(f"{BACKEND_URL}/tasks/{task_id}", headers=get_headers())
        if response.status_code == 204:
            st.success("Задача удалена!")
        else:
            st.error(f"Ошибка удаления задачи: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")

def split_task(task_id):
    try:
        response = requests.post(f"{BACKEND_URL}/tasks/{task_id}/split", headers=get_headers())
        if response.status_code == 200:
            st.success("Задача разделена на подзадачи!")
            return response.json()
        else:
            st.error(f"Ошибка разделения: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")


def display_tasks():
    st.subheader("Ваши задачи")
    tasks = fetch_tasks()

    if not tasks:
        st.info("У вас пока нет задач. Создайте первую задачу!")
        return

    for task in tasks:
        with st.container():
            col1, col2, col3, col4 = st.columns([4, 1, 1, 1])

            with col1:
                if task['description']:
                    st.caption(f"{task['description'][:100]}{'...' if len(task['description']) > 100 else ''}")
                subtasks_count = len(task.get('subtasks', []))
                if subtasks_count > 0:
                    completed_subtasks = sum(
                        1 for stask in task.get('subtasks', []) if stask.get('is_completed', False))
                    st.caption(f"Статистика подзадачи: {completed_subtasks}/{subtasks_count} выполнено")

            with col2:
                if st.button("Показать подзадачи" if st.session_state.selected_task != task['id'] else " ",
                             key=f"show_{task['id']}",
                             help="Показать подзадачи и информацию про них"):
                    if st.session_state.selected_task == task['id']:
                        st.session_state.selected_task = None
                    else:
                        st.session_state.selected_task = task['id']
                    st.rerun()

            with col3:
                toggle_label = "Завершить задачу" if not task['is_completed'] else "Назад"
                toggle_tooltip = "Завершить" if not task['is_completed'] else "Возобновить"
                if st.button(toggle_label, key=f"toggle_{task['id']}", help=toggle_tooltip):
                    toggle_task(task['id'])
                    st.rerun()

            with col4:
                if st.button("Удалить задачу", key=f"delete_{task['id']}", help="Удалить"):
                    delete_task(task['id'])
                    st.rerun()
            st.divider()
    if st.session_state.selected_task:
        from subtasks_module import display_task_details
        display_task_details(st.session_state.selected_task)
def create_task_page():
    st.subheader("Создать новую задачу")
    name = st.text_input("Название")
    description = st.text_area("Описание")
    if st.button("Создать"):
        try:
            payload = {"name": name, "description": description}
            response = requests.post(f"{BACKEND_URL}/tasks", json=payload, headers=get_headers())
            if response.status_code == 200:
                st.success("Задача создана!")
                st.rerun()
            else:
                st.error(f"Ошибка создания задачи: {response.json().get('detail')}")
        except Exception as e:
            st.error(f"Ошибка соединения: {str(e)}")

def update_task(task_id: int, name: str, description: str):
    try:
        payload = {"name": name, "description": description}
        response = requests.put(f"{BACKEND_URL}/tasks/{task_id}", json=payload, headers=get_headers())
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Ошибка обновления задачи: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")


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
                        with st.spinner("Создание задачи..."):
                            try:
                                payload = {"name": name, "description": description}
                                response = requests.post(
                                    f"{BACKEND_URL}/tasks",
                                    json=payload,
                                    headers=get_headers(),
                                    timeout=30
                                )

                                if response.status_code == 200 or response.status_code == 201:
                                    st.success("Задача успешно создана!")
                                    time.sleep(2)
                                    st.rerun()
                                else:
                                    error_detail = response.json().get('detail', 'Неизвестная ошибка')
                                    st.error(f"Ошибка создания задачи: {error_detail}")
                            except requests.exceptions.Timeout:
                                st.warning("Задача создается, это может занять некоторое время...")
                                st.info("Обновите страницу через несколько секунд")
                            except Exception as e:
                                st.error(f"Ошибка соединения: {str(e)}")