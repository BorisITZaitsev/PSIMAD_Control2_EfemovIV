FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
EXPOSE 8000
# В контейнере нет дисплея -> headless-режим (бот имитирует пользователей)
CMD ["python", "-u", "src/main.py", "--headless"]
