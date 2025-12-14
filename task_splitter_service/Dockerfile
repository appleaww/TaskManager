FROM python:3.12-slim
WORKDIR /app
RUN pip install poetry
COPY pyproject.toml poetry.lock ./
# RUN poetry config virtualenvs.create false && poetry install --no-root --no-dev
# RUN poetry install
RUN poetry lock
RUN poetry install
COPY . .
CMD ["poetry","run", "python" ,"main.py"]