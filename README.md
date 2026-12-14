# Система заявок в техническую поддержку

Сервис предназначен для регистрации и обработки обращений. Сейчас можно проверить доступность API и запустить в Airflow запрос к ClickHouse. Маршрутов создания и чтения заявок пока нет.

## Архитектура

```mermaid
flowchart LR
    Client[Браузер или curl] -->|GET /health| API[FastAPI]
    API -->|JSON| Client
    User[Оператор] -->|Ручной запуск| UI[Airflow Webserver]
    UI -->|Метаданные| PG[PostgreSQL airflow]
    Scheduler[Airflow Scheduler] <-->|Метаданные| PG
    Scheduler -->|LocalExecutor| Task[select_one]
    Task -->|HTTP SELECT 1| CH[ClickHouse]
    CH -->|Результат 1| Task
    Init[kafka-init] -->|Создание ticket.events.v1| K[Kafka]
```

API запускается отдельно. Для обращения к `/health` не нужны Docker, база данных или Kafka. В Compose база `support` и тема `ticket.events.v1` подготовлены для дальнейшей интеграции.

## Первый запрос

Нужны Git и Python 3.11 или 3.12. Команды ниже рассчитаны на PowerShell. Клонируйте проект один раз.

```powershell
git clone -b develop https://github.com/Khaj1it/support-ticket-system.git
cd support-ticket-system
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

В Bash активируйте окружение командой `source .venv/bin/activate`. Если PowerShell запрещает активацию, вместо `python` после создания окружения используйте `.\.venv\Scripts\python.exe`.

Во втором терминале выполните запрос или откройте [Swagger UI](http://127.0.0.1:8000/docs) и выберите **GET /health → Try it out → Execute**.

```powershell
curl.exe -i http://127.0.0.1:8000/health
```

Ожидается HTTP 200 с телом

```json
{"status":"ok"}
```

Ответ подтверждает доступность процесса API. Для остановки нажмите Ctrl+C.

## API в Docker

Понадобится Docker Engine с Linux-контейнерами. Освободите порт 8000 и из корня проекта выполните

```sh
docker build -t support-api .
docker run --rm -p 127.0.0.1:8000:8000 support-api
```

Повторите запрос выше. Ctrl+C остановит контейнер, а `--rm` удалит его после остановки.

## Инфраструктура

Нужен Docker Compose v2. На Windows проверьте `git ls-files --eol infra/postgres/init-airflow.sh`. В рабочей копии должно быть `w/lf`. Если видите `w/crlf`, сохраните скрипт с окончаниями LF перед первым запуском.

**Новая установка.** Выполните `python scripts/init_env.py`. Скрипт создаст `.env` по [шаблону](.env.example), выберет образ Kafka и сгенерирует секреты. Не публикуйте этот файл.

**Существующий .env.** Генератор оставляет его без изменений. Добавьте только отсутствующие строки. Для `CLICKHOUSE_USER` подойдёт `analytics`. Для `CLICKHOUSE_PASSWORD` и `AIRFLOW_SECRET_KEY` отдельно выполните `python -c "import secrets; print(secrets.token_hex(32))"` и запишите каждый результат в формате `ИМЯ=значение`. Сохраните текущие настройки PostgreSQL и `KAFKA_CLUSTER_ID`.

```sh
docker compose config --quiet
docker compose up -d
docker compose ps -a
```

Дождитесь `healthy` у PostgreSQL, Kafka, ClickHouse, планировщика и веб-сервера. Для `airflow-init` и `kafka-init` ожидается `Exited (0)`. База `airflow` создаётся при первом запуске на новом томе. Для существующего тома без этой базы см. [диагностику PostgreSQL и Kafka](docs/core.md).

| Сервис | Назначение | Адрес и доступ |
|---|---|---|
| FastAPI | Проверка API | [Swagger](http://127.0.0.1:8000/docs), без авторизации |
| PostgreSQL | Базы support и airflow | В сети Compose `postgres:5432`, с компьютера `127.0.0.1:5432`. Логин и пароль из `POSTGRES_USER` и `POSTGRES_PASSWORD` |
| Kafka | Тема ticket.events.v1 | `kafka:9092` внутри сети, `localhost:29092` с компьютера, без авторизации |
| ClickHouse | Выполнение SQL | Только внутри сети, `http://clickhouse:8123`, переменные `CLICKHOUSE_USER` и `CLICKHOUSE_PASSWORD` |
| Airflow | Запуск DAG и журналы задач | [Веб-интерфейс](http://127.0.0.1:8080), пользователя создайте командой ниже |

В таблице указаны порты по умолчанию. Внешние порты PostgreSQL и Kafka задаются через `POSTGRES_PORT` и `KAFKA_EXTERNAL_PORT`.

### Проверка Airflow и ClickHouse

Один раз создайте пользователя, задав пароль по запросу.

```sh
docker compose exec airflow-webserver airflow users create --username demo --firstname Demo --lastname User --role Admin --email demo@example.org
```

Войдите как `demo`, включите [clickhouse_check](dags/clickhouse_check.py) и нажмите **Trigger DAG**. Откройте задачу **select_one → Log**. Успешный запуск имеет статус `success` и строку `SELECT 1 returned 1`. Проверка не записывает данные. Подробнее в [руководстве по аналитике](docs/analytics.md).

### Остановка

`docker compose down` останавливает сервисы и сохраняет именованные тома PostgreSQL, Kafka, ClickHouse и журналов Airflow. Для повторного запуска используйте `docker compose up -d` из той же папки с тем же `.env`. Флаг `-v` удаляет тома и их данные.

## Тесты и разработка

В активированном окружении из корня проекта выполните

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Тест [GET /health](tests/test_health.py) выполняется внутри процесса без запуска сервера. В этой версии нет workflow GitHub Actions, проверки запускаются локально.

Создавайте `feature/*` от актуальной `develop`. В Pull Request выбирайте базой `develop`, указывайте задачу и результаты проверок. После ревью объединяйте изменения в `develop`, а проверенную версию переносите в `main` отдельным PR. Коммиты оформляйте по [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/).
