# Проверка Airflow и ClickHouse

Все команды выполняются из корня проекта. Для новой установки запустите `python3 scripts/init_env.py`. Он создаст локальный `.env` со случайными паролями и ключом Airflow. Если у вас уже есть `.env` от предыдущей версии, добавьте `CLICKHOUSE_USER=analytics`, `CLICKHOUSE_PASSWORD` и `AIRFLOW_SECRET_KEY`. Для двух секретов отдельно выполните `openssl rand -hex 32`.

Airflow подключается к базе `airflow` на `postgres:5432` через `POSTGRES_USER` и `POSTGRES_PASSWORD`. При ручной настройке логина или пароля со специальными символами можно задать полную строку подключения в `AIRFLOW_DATABASE_URL` с URL-кодированными значениями.

```sh
docker compose config --quiet
docker compose up -d --wait postgres
docker compose up -d airflow-webserver airflow-scheduler
docker compose ps -a
```

Сервис `airflow-init` применяет миграции и завершается с кодом 0. Дождитесь состояния healthy у ClickHouse, планировщика и веб-сервера. Один раз создайте локального пользователя интерфейса и введите пароль по запросу.

```sh
docker compose exec airflow-webserver airflow users create --username demo --firstname Demo --lastname User --role Admin --email demo@example.org
```

Откройте http://127.0.0.1:8080, войдите как demo, включите DAG `clickhouse_check` и нажмите **Trigger DAG**. Откройте задачу `select_one` этого запуска и вкладку **Log**. Ожидаемый результат — статус success и строка `SELECT 1 returned 1`. DAG обращается к ClickHouse по внутренней сети Compose. При ошибке подключения или неожиданном ответе задача завершится ошибкой.

## Витрина daily_support

Из корня проекта запустите ClickHouse и примените SQL. Таблица создаётся в базе по умолчанию. Строка хранит показатели за день UTC для одной категории. Время решения хранится в секундах.

```sh
docker compose up -d --wait clickhouse
docker compose exec -T clickhouse sh -c 'clickhouse-client --user "$CLICKHOUSE_USER" --password "$CLICKHOUSE_PASSWORD" --multiquery' < analytics/create_daily_support.sql
docker compose exec -T clickhouse sh -c 'clickhouse-client --user "$CLICKHOUSE_USER" --password "$CLICKHOUSE_PASSWORD" --multiquery' < analytics/check_daily_support.sql
```

Первую SQL-команду можно выполнить повторно. При проверке создаются временные таблицы, которые ClickHouse удаляет в конце соединения. Три заявки созданы в один день (две network, одна access), две решены в тот же день за 30 и 60 минут. Результат проверки: 3 создания, 2 решения, среднее 45 минут и код проверки 0. В рабочую витрину проверка не вставляет строки.
