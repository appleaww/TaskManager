import streamlit as st
import requests
from datetime import datetime

from config import BACKEND_URL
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


def display_task_details(task_id):
    task = fetch_task(task_id)
    if task:
        st.subheader(f"Детали задачи: {task['name']}")
        st.subheader(f"Описание задачи: {task['description']}")

        st.subheader("Редактировать задачу")
        new_name = st.text_input("Название", value=task['name'])
        new_desc = st.text_area("Описание", value=task['description'])
        if st.button("Сохранить изменения"):
            update_task(task_id, new_name, new_desc)
            st.success("Задача обновлена!")
            st.rerun()

        st.subheader("Подзадачи")

        if not task.get('subtasks'):
            st.info("У этой задачи пока нет подзадач. Подзадачи создаются автоматически при создании задачи.")
        else:
            for sub in task.get('subtasks', []):
                col1, col2, col3 = st.columns([4, 1, 1])
                with col1:

                    deadline_str = sub['deadline']
                    try:

                        deadline_date = datetime.fromisoformat(deadline_str.replace('Z', '+00:00'))
                        formatted_deadline = deadline_date.strftime("%d.%m.%Y %H:%M")
                    except:
                        formatted_deadline = deadline_str


                    description_short = sub['description'][:200] + "..." if len(sub['description']) > 200 else sub[
                        'description']

                    st.write(f"**{sub['name']}**")
                    st.caption(f"{description_short}")
                    st.caption(f"Дедлайн: {formatted_deadline}")

                with col2:

                    if sub['is_completed']:

                        st.markdown(
                            f"""
                                   <style>
                                       .green-button {{
                                           background-color: #4CAF50 !important;
                                           color: white !important;
                                           border: 1px solid #4CAF50 !important;
                                       }}
                                       .green-button:hover {{
                                           background-color: #45a049 !important;
                                           border: 1px solid #45a049 !important;
                                       }}
                                   </style>
                                   <div style="margin-top: 10px;">
                                       <button class="green-button" style="
                                           width: 100%;
                                           padding: 10px;
                                           border-radius: 8px;
                                           font-size: 16px;
                                           font-weight: 500;
                                           cursor: default;
                                       " disabled>✓ Завершено</button>
                                   </div>
                                   """,
                            unsafe_allow_html=True
                        )
                    else:

                        if st.button("Выполнено", key=f"toggle_sub_{sub['id']}"):
                            toggle_subtask(task_id, sub['id'])
                            st.rerun()
                with col3:
                    if st.button("Удалить", key=f"delete_sub_{sub['id']}"):
                        delete_subtask(task_id, sub['id'])
                        st.rerun()
                st.divider()

        if st.button("Закрыть детали"):
            st.session_state.selected_task = None
            st.rerun()