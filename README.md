# Tasks & Projects Microservice

RESTful-микросервис для управления проектами и задачами, реализованный на **Python (FastAPI + SQLAlchemy)** с использованием реляционной СУБД **PostgreSQL**, контейнеризации **Docker** и оркестрации **Docker Compose** (с multi-stage сборкой).

## Стек технологий

- **Язык и фреймворк:** Python 3.12, FastAPI, Uvicorn
- **ORM и валидация:** SQLAlchemy 2.0, Pydantic v2
- **СУБД:** PostgreSQL 16 (`postgres:16-alpine`)
- **Контейнеризация:** Docker (multi-stage `Dockerfile`), Docker Compose
- **Тестирование:** Pytest, Postman

## Структура базы данных

Используются две связанные таблицы (отношение `1:N` с внешним ключом и каскадным удалением):

- **`projects`**: `id`, `name` (unique), `description`, `created_at`, `updated_at`
- **`tasks`**: `id`, `title`, `description`, `status` (`todo` | `in_progress` | `done`), `priority` (`low` | `medium` | `high`), `project_id` (`FK -> projects.id`, `ON DELETE CASCADE`), `created_at`, `updated_at`

## Эндпоинты и веб-интерфейс

### Веб-интерфейс и системные маршруты
- `GET /` — полноценный веб-интерфейс **TaskFlow** для управления проектами, задачами, фильтрами и просмотра журнала HTTP-запросов
- `GET /api/info` — JSON-информация о сервисе
- `GET /health` — проверка доступности API и подключения к PostgreSQL
- `GET /docs` — интерактивная документация Swagger UI

### Проекты (`/projects`)
- `POST /projects` — создать проект (`201 Created`, `409 Conflict` при дублировании имени)
- `GET /projects` — получить список проектов с количеством задач (`limit`, `offset`)
- `GET /projects/{project_id}` — получить проект со списком его задач (`404 Not Found` если не найден)
- `PATCH /projects/{project_id}` — частично обновить проект
- `DELETE /projects/{project_id}` — удалить проект и связанные с ним задачи

### Задачи (`/tasks`)
- `POST /tasks` — создать задачу в проекте (`201 Created`, `404 Not Found` если проект не существует)
- `GET /tasks` — получить список задач с фильтрацией (`?project_id=`, `?status=`, `?priority=`, `?limit=`, `?offset=`)
- `GET /tasks/{task_id}` — получить задачу по ID
- `PATCH /tasks/{task_id}` — частично обновить задачу
- `PUT /tasks/{task_id}` — полностью заменить данные задачи
- `DELETE /tasks/{task_id}` — удалить задачу

## Обработка ошибок

При некорректных запросах сервис не падает и возвращает структурированный JSON с соответствующим HTTP-статусом:
- `400 Bad Request` — синтаксически неверный JSON
- `404 Not Found` — проект, задача или маршрут не найдены
- `405 Method Not Allowed` — неподдерживаемый HTTP-метод
- `409 Conflict` — нарушение уникальности имени проекта или ограничений БД
- `422 Unprocessable Entity` — ошибки валидации полей (пустые строки, неверные типы, неизвестные поля, недопустимые значения enum)

Пример ответа при ошибке валидации:
```json
{
  "error": "validation_error",
  "message": "Request validation failed",
  "details": [
    {
      "field": "body.name",
      "message": "String should have at least 1 character",
      "type": "string_too_short"
    }
  ]
}
```

## Запуск через Docker Compose

### 1. Клонирование репозитория
```bash
git clone https://github.com/Viktor-Solovyev/tasks-microservice.git
cd tasks-microservice
```

### 2. Настройка переменных окружения (опционально)
По умолчанию в `docker-compose.yml` уже заданы рабочие значения. При желании можно скопировать `.env.example` в `.env`:
```bash
cp .env.example .env
```

### 3. Сборка и запуск контейнеров
```bash
docker compose up -d --build
```

Проверка статуса контейнеров:
```bash
docker compose ps
```

Проверка health-эндпоинта:
```bash
curl http://localhost:8000/health
```

Остановка сервисов:
```bash
docker compose down
```
*(Для полного удаления тома с данными БД: `docker compose down -v`)*

## Multi-stage Dockerfile

В `Dockerfile` используются 2 стадии:
1. **`builder`** — устанавливает системные инструменты сборки (`build-essential`) и все зависимости Python в изолированное окружение `/opt/venv`.
2. **`runtime`** — берёт чистый образ `python:3.12-slim`, копирует только `/opt/venv` и код из `app/`, создаёт непривилегированного пользователя `appuser` и запускает `uvicorn`.

## Локальный запуск тестов (Pytest)

```bash
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -v
```

## Проверка в Postman

Готовая коллекция находится в файле [`postman/tasks-microservice.postman_collection.json`](postman/tasks-microservice.postman_collection.json).

1. Импортируйте файл в Postman (`Import` -> выберите JSON-файл).
2. В настройках переменных коллекции проверьте `baseUrl` (по умолчанию `http://89.169.153.96:8000`, при локальном запуске замените на `http://localhost:8000`).
3. Запустите коллекцию целиком через **Run collection** или выполняйте запросы по очереди — включая папку **4. Error Handling (Negative Cases)**.
