# Система заявок в техническую поддержку

Сервис на Python для регистрации и обработки обращений. Сейчас доступны проверка API через Swagger и ручной запуск запроса к ClickHouse через Airflow. Создание и чтение заявок через API пока не реализованы.

[Быстрый старт](#быстрый-старт) · [Сервисы](#сервисы) · [Проверка аналитики](#проверка-аналитики) · [Разработка](#разработка)

## Архитектура

```mermaid
flowchart LR
    Client[Swagger UI] -->|GET /health| API[FastAPI]
    API -->|HTTP 200| Client
    subgraph Analytics [Аналитика]
        UI[Airflow Webserver] -->|Запуск DAG| DB[(PostgreSQL · airflow)]
        DB <--> Scheduler[Airflow Scheduler]
        Scheduler -->|LocalExecutor| Task[select_one]
        Task -->|SELECT 1| CH[(ClickHouse)]
        CH -->|1| Task
    end
    Init[kafka-init] -->|Создаёт ticket.events.v1| Kafka[Kafka]
```

### Ключевые компоненты

- **FastAPI** обслуживает `GET /health` и публикует документацию OpenAPI. Для запуска API достаточно Python.
- **PostgreSQL** хранит метаданные Airflow в базе `airflow`. Для приложения выделена отдельная база `support`.
- **Kafka** работает в режиме KRaft. При старте `kafka-init` создаёт тему `ticket.events.v1`, если она отсутствует. API пока не публикует события.
- **Airflow и ClickHouse** позволяют проверить выполнение SQL из задачи планировщика.

### Поток данных

1. Пользователь запускает [clickhouse_check](dags/clickhouse_check.py) в интерфейсе Airflow.
2. Планировщик получает сведения о запуске из PostgreSQL и передаёт задачу `select_one` исполнителю LocalExecutor.
3. Задача отправляет `SELECT 1` по HTTP в ClickHouse. При ответе `1` она завершается успешно. Ошибка соединения или другой результат приводят к ошибке задачи.

## Технологический стек

| Категория | Технологии |
|---|---|
| API | Python 3.11–3.12, FastAPI 0.121.3, Uvicorn 0.38.0 |
| Хранение данных | PostgreSQL 16.11, ClickHouse 24.8.14.39 |
| Брокер сообщений | Apache Kafka, образ Confluent Platform 7.9.11 |
| Оркестрация задач | Apache Airflow 2.10.5, LocalExecutor |
| Тестирование | pytest, HTTPX |
| Контейнеризация | Docker, Docker Compose v2 |

## Быстрый старт

Для первого запроса нужны Git и Python. Команды приведены для PowerShell. Для инфраструктуры понадобится Docker с поддержкой Linux-контейнеров.

### 1. Клонировать репозиторий

```sh
git clone -b develop https://github.com/Khaj1it/support-ticket-system.git
cd support-ticket-system
```

### 2. Запустить API

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

В Linux и macOS используйте `.venv/bin/python` вместо `.\.venv\Scripts\python.exe`.

<details>
<summary>Альтернативный запуск API в Docker</summary>

Оставьте порт 8000 свободным. API собирается отдельно от Compose.

```sh
docker build -t support-api .
docker run --rm -p 127.0.0.1:8000:8000 support-api
```

</details>

### 3. Проверить ответ

В [Swagger UI](http://127.0.0.1:8000/docs) выберите **GET /health → Try it out → Execute** или выполните во втором терминале

```powershell
curl.exe -i http://127.0.0.1:8000/health
```

Ожидаемый ответ — `HTTP 200 OK` с телом

```json
{"status":"ok"}
```

Этот запрос проверяет только процесс API. Для его остановки нажмите Ctrl+C.

### 4. Настроить инфраструктуру

В корне проекта выполните команду для новой установки

```sh
python scripts/init_env.py
```

Генератор создаст `.env` по [шаблону](.env.example), подберёт образ Kafka для вашей архитектуры и сгенерирует секреты. Существующий файл он не перезаписывает.

<details>
<summary>Как дополнить существующий .env</summary>

Сохраните параметры PostgreSQL и прежний `KAFKA_CLUSTER_ID`. Добавьте только отсутствующие переменные. Для `CLICKHOUSE_USER` подойдёт `analytics`. Для каждого из двух секретов `CLICKHOUSE_PASSWORD` и `AIRFLOW_SECRET_KEY` выполните команду отдельно и запишите результат в формате `ИМЯ=значение`.

```sh
python -c "import secrets; print(secrets.token_hex(32))"
```

Не публикуйте содержимое `.env` и полный вывод `docker compose config`.

</details>

На Windows команда `git ls-files --eol infra/postgres/init-airflow.sh` должна показать `w/lf`. При `w/crlf` переключите окончания строк этого файла на LF в IDE до первого запуска.

### 5. Запустить сервисы

```sh
docker compose config --quiet
docker compose up -d
docker compose ps -a
```

Дождитесь статуса `healthy` у PostgreSQL, Kafka, ClickHouse, планировщика и веб-сервера Airflow. Для `airflow-init` и `kafka-init` нормальный результат — `Exited (0)`. Если на существующем томе нет базы `airflow`, см. [инструкцию по инициализации](docs/core.md).

## Сервисы

| Сервис | С компьютера | В сети Compose | Доступ |
|---|---|---|---|
| FastAPI | [Swagger UI](http://127.0.0.1:8000/docs) | Запускается отдельно | Без авторизации |
| PostgreSQL | `127.0.0.1:5432` | `postgres:5432` | `POSTGRES_USER`, `POSTGRES_PASSWORD` |
| Kafka | `localhost:29092` | `kafka:9092` | Без авторизации |
| Airflow | [Веб-интерфейс](http://127.0.0.1:8080) | `airflow-webserver:8080` | Локальный пользователь |
| ClickHouse | Порт не опубликован | `clickhouse:8123` | `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD` |

Для подключения в **DataGrip** выберите источник PostgreSQL, укажите хост `127.0.0.1`, порт из `POSTGRES_PORT`, базу `support` и учётные данные из `.env`. Внешний порт Kafka задаёт `KAFKA_EXTERNAL_PORT`.

## Проверка аналитики

При первом запуске создайте пользователя Airflow и задайте пароль по запросу.

```sh
docker compose exec airflow-webserver airflow users create --username demo --firstname Demo --lastname User --role Admin --email demo@example.org
```

1. Войдите в [Airflow](http://127.0.0.1:8080) как `demo`.
2. Включите `clickhouse_check` и нажмите **Trigger DAG**.
3. Откройте **select_one → Log**. Дождитесь статуса `success` и строки `SELECT 1 returned 1`.

[Подробная инструкция по Airflow и ClickHouse](docs/analytics.md)

### Остановка и сохранение данных

`docker compose down` остановит инфраструктуру и сохранит именованные тома PostgreSQL, Kafka, ClickHouse и журналов Airflow. Для повторного запуска выполните `docker compose up -d` из той же папки с прежним `.env`. Флаг `-v` при остановке удаляет тома с данными.

## Структура проекта

```text
support-ticket-system/
├── app/main.py                     # Приложение FastAPI
├── dags/clickhouse_check.py        # Проверка ClickHouse
├── docs/                           # Руководства по сервисам
├── infra/postgres/init-airflow.sh  # Создание базы метаданных
├── scripts/init_env.py             # Генерация локальной конфигурации
├── tests/                          # Тесты API
├── Dockerfile                      # Образ API
├── docker-compose.yml              # Инфраструктура
├── requirements.txt                # Зависимости приложения
└── requirements-dev.txt            # Зависимости для разработки и тестов
```

## Разработка

### Запуск тестов

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

[Тест API](tests/test_health.py) проверяет код и тело ответа без запуска сервера. В текущей версии проверки выполняются локально, workflow GitHub Actions пока нет.

### Работа с Git

Создавайте `feature/*` от актуальной `develop`. В PR укажите связанную задачу и результаты проверок. После ревью изменения попадают в `develop`, а проверенная версия — в `main` отдельным PR. Используйте [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/).
