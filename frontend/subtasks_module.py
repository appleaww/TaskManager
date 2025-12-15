import streamlit as st
import requests
from datetime import datetime

from config import BACKEND_URL
from tasks_module import update_task
from utils import get_headers

def fetch_task(task_id):
    try:
        response = requests.get(f"{BACKEND_URL}/tasks/{task_id}", headers=get_headers())
        if response.status_code == 200:
            return response.json()
        else:
            st.error("Ошибка загрузки задачи")
            return None
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")
        return None

def create_subtask(task_id, name, description, deadline):
    try:
        payload = {"name": name, "description": description, "deadline": deadline.isoformat()}
        response = requests.post(f"{BACKEND_URL}/tasks/{task_id}/subtasks", json=payload, headers=get_headers())
        if response.status_code == 200:
            st.success("Подзадача создана!")
            return response.json()
        else:
            st.error(f"Ошибка создания подзадачи: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")

def toggle_subtask(task_id, subtask_id):
    try:
        response = requests.post(f"{BACKEND_URL}/tasks/{task_id}/subtasks/{subtask_id}/toggle", headers=get_headers())
        if response.status_code == 200:
            st.success("Статус подзадачи изменен!")
            return response.json()
        else:
            st.error(f"Ошибка: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")

def delete_subtask(task_id, subtask_id):
    try:
        response = requests.delete(f"{BACKEND_URL}/tasks/{task_id}/subtasks/{subtask_id}", headers=get_headers())
        if response.status_code == 204:
            st.success("Подзадача удалена!")
        else:
            st.error(f"Ошибка удаления подзадачи: {response.json().get('detail')}")
    except Exception as e:
        st.error(f"Ошибка соединения: {str(e)}")

def display_task_details(task_id):
    task = fetch_task(task_id)
    if task:
        st.subheader(f"Детали задачи: {task['name']}")
        st.write(task['description'])
        st.checkbox("Завершена", value=task['is_completed'], disabled=True)

        st.subheader("Редактировать задачу")
        new_name = st.text_input("Название", value=task['name'])
        new_desc = st.text_area("Описание", value=task['description'])
        if st.button("Сохранить изменения"):
            update_task(task_id, new_name, new_desc)
            st.success("Задача обновлена!")
            st.rerun()

        st.subheader("Подзадачи")
        for sub in task.get('subtasks', []):
            col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
            with col1:
                st.write(f"{sub['name']} - {sub['description']} (Deadline: {sub['deadline']})")
            with col2:
                if st.button("Выполнено", key=f"toggle_sub_{sub['id']}"):
                    toggle_subtask(task_id, sub['id'])
            with col3:
                if st.button("Редактировать", key=f"edit_sub_{sub['id']}"):
                    st.write("Редактирование подзадачи: (добавьте форму здесь)")
            with col4:
                if st.button("Удалить", key=f"delete_sub_{sub['id']}"):
                    delete_subtask(task_id, sub['id'])
                    st.rerun()

        st.subheader("Создать подзадачу")
        sub_name = st.text_input("Название подзадачи")
        sub_desc = st.text_area("Описание подзадачи")
        sub_deadline = st.date_input("Deadline")
        if st.button("Добавить подзадачу"):
            create_subtask(task_id, sub_name, sub_desc, datetime.combine(sub_deadline, datetime.min.time()))

        if st.button("Закрыть детали"):
            st.session_state.selected_task = None
            st.rerun()