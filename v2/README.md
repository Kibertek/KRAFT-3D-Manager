# KRAFT 3D Manager v2

Новая веб-версия KRAFT 3D Manager.

## Стек

- Frontend: React, Vite, TypeScript
- Backend: Python, FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy 2
- Migrations: Alembic

## Принципы

- v2 разрабатывается отдельно от старого PySide6-приложения.
- Старый SQLite не подключается и исторические данные не импортируются.
- Пользовательские данные и загруженные файлы не хранятся в Git.
- Бизнес-логика разделяется по модулям A–D.
- Складские движения и финансовые операции сохраняют историю.
- Миграции БД выполняются отдельно от запуска приложения.
- Локальная разработка не подключается к рабочей базе без явного изменения DATABASE_URL.

## Структура

```
v2/
  backend/   FastAPI API, SQLAlchemy, Alembic
  frontend/  React UI
```

## Backend: локальный запуск

Из каталога `v2/backend`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

В `.env` укажи локальный PostgreSQL в `DATABASE_URL`. Не используй пароль рабочей базы и не коммить файл `.env`.

Запуск API:

```bash
uvicorn app.main:app --reload
```

Проверки:

```bash
pytest
ruff check .
```

## Авторизация

- Публичная регистрация отключена.
- Первый администратор создаётся через `POST /api/v1/auth/bootstrap-admin` только при пустой таблице пользователей и с bootstrap-токеном.
- Вход: `POST /api/v1/auth/login`, получение текущего пользователя: `GET /api/v1/auth/me`.
- Администратор создаёт пользователей через `POST /api/v1/auth/users` и назначает одну из системных ролей.
- Пароли хешируются Argon2; access-токены подписываются JWT.

Перед первым запуском создай собственные секреты в локальном `.env` (не коммить их):

```bash
openssl rand -hex 32
```

Используй полученное значение для `JWT_SECRET_KEY` и отдельное случайное значение не короче 24 символов для `BOOTSTRAP_ADMIN_TOKEN`. Значения `CHANGE_ME...` специально блокируют bootstrap и вход.

## Модуль A: первая схема

Первая миграция создаёт пользователей и RBAC, клиентов, категории и товары, внешние идентификаторы товаров, реестр файлов, привязки файлов к товарам, настройки и неизменяемый журнал аудита. Миграция находится в `backend/migrations/versions/0001_module_a.py`.

## Миграции

Миграции выполняются вручную из `v2/backend` после проверки целевой базы:

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

Не запускай миграции на рабочей базе без отдельного согласования и предварительной проверки.
