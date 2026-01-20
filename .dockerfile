FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl \
 && rm -rf /var/lib/apt/lists/*

# Устанавливаем рабочую директорию
WORKDIR /app

# Копируем requirements.txt
COPY requirements.txt .

RUN python -m pip install --upgrade pip && \
    pip install -r requirements.txt 

# Копируем код приложения
COPY app/ ./app

# Запускаем модуль (теперь app.main будет найден, так как мы в /app)
CMD ["python", "-m", "app.main"]