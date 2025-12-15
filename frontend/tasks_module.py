import streamlit as st
import requests
from datetime import datetime

from config import BACKEND_URL
from utils import get_headers

def fetch_tasks():
    try:
        response = requests.get(f"{BACKEND_URL}/tasks", headers=get_headers())
        if response.status_code == 200:
            return response.json()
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
    for task in tasks:
        col1, col2, col3, col4, col5 = st.columns([3, 1, 1, 1, 1])
        with col1:
            st.write(f"{task['name']} - {task['description']}")
        with col2:
            if st.button("Детали", key=f"details_{task['id']}"):
                st.session_state.selected_task = task['id']
                st.rerun()
        with col3:
            if st.button("Разделить", key=f"split_{task['id']}"):
                split_task(task['id'])
        with col4:
            if st.button("Переключить", key=f"toggle_{task['id']}"):
                toggle_task(task['id'])
        with col5:
            if st.button("Удалить", key=f"delete_{task['id']}"):
                delete_task(task['id'])
                st.rerun()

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