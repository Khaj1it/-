# Схема PostgreSQL

Схема приложения находится только в базе `support`. База `airflow` для метаданных Airflow не затрагивается. Поля `ticket_events` соответствуют `PLAN.md`: `event_id`, `ticket_id`, `event_type`, `category`, `status`, `occurred_at`, `created_at`. `ticket_id` здесь без FK, поэтому история остаётся после удаления заявки. Время хранится как `timestamptz`; приложение передаёт время в UTC.

Установить зависимости: `python -m pip install -r requirements-dev.txt`. Для локального Compose запустить PostgreSQL: `docker compose up -d --wait postgres`. Настройки подключения берутся из `DATABASE_URL` (например, `postgresql+psycopg://user:password@127.0.0.1:5432/support`) или из `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`; база по умолчанию — `support`. Секреты в Git не добавлять.

```sh
python -m alembic upgrade head
python -m scripts.seed_users --allow-support
```

Повторное выполнение обеих команд допустимо. Для CI и интеграционных тестов создайте **отдельную пустую** базу, например `support_test`, и задайте `TEST_DATABASE_URL`. Команда миграции для CI: `DATABASE_URL="$TEST_DATABASE_URL" python -m alembic upgrade head`; затем `python -m pytest -q`. Тест сам повторно запускает `upgrade head` и проверяет создание/чтение, отказ при неизвестном заявителе, повторяемость загрузки пользователей и сохранение события после удаления заявки. Тест отклоняет URL баз `support`, `airflow` и `postgres`.

Функции для API: `create_ticket(session, *, requester_id: int, title: str, description: str, category: str) -> Ticket` и `get_ticket(session, ticket_id: int) -> Ticket | None` из `app.db.tickets`. Они используют переданный `sqlalchemy.orm.Session`; транзакцией управляет вызывающий код. Неизвестный ID или пользователь без роли `requester` приводит к `UnknownRequesterError`. Поля новой заявки: `id`, `requester_id`, `assignee_id=None`, `title`, `description`, `category`, `status='NEW'`, `created_at`, `resolved_at=None`.
