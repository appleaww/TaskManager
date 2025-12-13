"""
Streamlit Task Manager Frontend Template

Features:
- Create "big goal"
- Auto-split into subtasks (placeholder, no LLM)
- Mark subtasks as complete
- View progress
- Edit / delete goals and subtasks
- Show achievements

This is a minimal frontend template. No database, no Telegram integration, no OpenAI calls.
"""

import streamlit as st

st.set_page_config(page_title="TaskManager Frontend Template", layout="wide")

st.title("TaskManager — шаблон интерфейса")

st.header("Создать новую цель")
with st.form("create_goal"):
    title = st.text_input("Название цели")
    desc = st.text_area("Описание")
    submitted = st.form_submit_button("Создать цель")
    if submitted and title.strip():
        st.success(f"Цель '{title}' создана (только фронт)!")

st.markdown("---")
st.header("Список целей")
# Placeholder goals for UI demonstration
goals = [
    {"title": "Пример цели 1", "description": "Описание цели 1", "subtasks": ["Шаг 1", "Шаг 2"]},
    {"title": "Пример цели 2", "description": "Описание цели 2", "subtasks": ["Шаг A", "Шаг B"]},
]

for g in goals:
    with st.expander(f"{g['title']}"):
        st.write(g['description'])
        for i, s in enumerate(g['subtasks']):
            st.checkbox(f"{s}", key=f"{g['title']}_{i}")
        col1, col2 = st.columns(2)
        if col1.button("Редактировать", key=f"edit_{g['title']}"):
            st.info("Редактирование цели (только фронт)")
        if col2.button("Удалить", key=f"del_{g['title']}"):
            st.warning("Удаление цели (только фронт)")

st.markdown("---")
st.header("История достижений")
st.write("Здесь будут отображаться достижения (только фронт)")