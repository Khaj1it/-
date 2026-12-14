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
