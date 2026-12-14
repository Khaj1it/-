# Проверка Airflow и ClickHouse

Для запуска нужны Docker Compose и базовый файл команды `docker-compose.yml` с сервисом `postgres`. Команды выполняются из корня проекта после получения базового файла. PostgreSQL должен принимать подключения на порту 5432, а пользователь Airflow должен иметь право создавать таблицы в базе `airflow`.

1. В базовом окружении Димы создайте локальный `.env` командой `python3 scripts/init_env.py`, если его ещё нет. Добавьте в него `CLICKHOUSE_USER=analytics`, пароль `CLICKHOUSE_PASSWORD` и ключ `AIRFLOW_SECRET_KEY`. Для каждого секрета отдельно выполните `openssl rand -hex 32`. Airflow использует `POSTGRES_USER` и `POSTGRES_PASSWORD` для подключения к базе `airflow` по адресу `postgres:5432`. Если вы вручную выбрали логин или пароль со специальными символами, задайте `AIRFLOW_DATABASE_URL` с URL-кодированными значениями.
2. Пока сервисы аналитики находятся в отдельном файле, указывайте оба файла в каждой команде.

```sh
docker compose -f docker-compose.yml -f compose.analytics.yml config --quiet
docker compose -f docker-compose.yml -f compose.analytics.yml up -d --wait postgres
docker compose -f docker-compose.yml -f compose.analytics.yml up -d airflow-webserver airflow-scheduler
docker compose -f docker-compose.yml -f compose.analytics.yml ps -a
```

Сервис `airflow-init` применяет миграции и завершается с кодом 0. Дождитесь состояния healthy у ClickHouse, планировщика и веб-сервера. Один раз создайте локального пользователя интерфейса и введите пароль по запросу.

```sh
docker compose -f docker-compose.yml -f compose.analytics.yml exec airflow-webserver airflow users create --username demo --firstname Demo --lastname User --role Admin --email demo@example.org
```

Откройте http://127.0.0.1:8080, войдите как demo, включите DAG `clickhouse_check` и нажмите **Trigger DAG**. Откройте задачу `select_one` этого запуска и вкладку **Log**. Ожидаемый результат — статус success и строка `SELECT 1 returned 1`. DAG обращается к ClickHouse по внутренней сети Compose. При ошибке подключения или неожиданном ответе задача завершится ошибкой.
