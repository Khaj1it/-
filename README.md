# Система заявок в техническую поддержку

Сервис для регистрации обращений, отслеживания статуса заявок и анализа нагрузки на поддержку.

Сейчас доступен каркас API на FastAPI. Проверить работу сервера можно через `GET /health`, а список маршрутов — в Swagger UI. Создание заявок, хранение данных и аналитика пока в разработке.

## Быстрый старт

Для локального запуска нужен Python 3.11 или 3.12. Для запуска в контейнере достаточно Docker. База данных и брокер сообщений для проверки API не требуются.

Склонируйте проект один раз из родительской папки. Если репозиторий уже есть, откройте его корень и переключитесь на `develop`.

```sh
git clone -b develop https://github.com/Khaj1it/support-ticket-system.git
cd support-ticket-system
```

### Локальный запуск

Создайте виртуальное окружение в корне проекта.

```sh
python -m venv .venv
```

Активируйте его в PowerShell командой `.\.venv\Scripts\Activate.ps1` или в Bash командой `source .venv/bin/activate`. Установите зависимости и запустите сервер.

```sh
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

### Запуск в Docker

Если локальный сервер уже занимает порт 8000, остановите его сочетанием Ctrl+C.

```sh
docker build -t support-api .
docker run --rm -p 127.0.0.1:8000:8000 support-api
```

## Проверка API

Откройте [Swagger UI](http://127.0.0.1:8000/docs), выберите **GET /health** и нажмите **Try it out → Execute**. Можно также открыть [адрес проверки](http://127.0.0.1:8000/health) в браузере.

При успешном запросе сервер вернёт HTTP 200 и следующий JSON.

```json
{"status":"ok"}
```

Этот маршрут проверяет только доступность приложения. Схема API доступна в [OpenAPI](http://127.0.0.1:8000/openapi.json).

## Тесты

В активированном окружении с зависимостями из `requirements-dev.txt` выполните команду

```sh
python -m pytest -q
```

Тест отправляет запрос внутри процесса и проверяет код ответа и содержимое JSON. Запускать Uvicorn отдельно не нужно.

## План интеграции

Запуск PostgreSQL и Kafka, настройки подключения и команды проверки описаны
в [docs/core.md](docs/core.md).

FastAPI будет сохранять заявки в PostgreSQL и публиковать события в Kafka. Обработчик запишет события в таблицу `ticket_events`. Airflow пересчитает дневную статистику по категориям и загрузит её в ClickHouse.

## Работа с репозиторием

- `main` хранит проверенные версии проекта.
- `develop` объединяет изменения команды. Здесь ведём общий корневой `README.md`.
- `feature/*` создаём от актуальной `develop` для отдельных задач.

Пример создания новой ветки для схем заявок

```sh
git fetch origin
git switch --no-track -c feature/ticket-schemas origin/develop
git push -u origin HEAD
```

Для уже созданной ветки после `git fetch origin` достаточно выполнить `git switch feature/имя-ветки`.

Оформляйте сообщения по [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/). В первой строке укажите тип изменения, при необходимости область и краткое описание.

```text
feat(api): add ticket creation endpoint
fix(db): prevent duplicate ticket events
test(api): cover invalid status transitions
docs(readme): document local setup
```

Открывайте Pull Request из `feature/*` в `develop`. Укажите связанную задачу, команды проверки и фактический результат. После ревью коллегой объедините изменения. Проверенную версию переносите из `develop` в `main` отдельным Pull Request.

Храните секреты в локальном `.env`. Для демонстрации используйте вымышленные данные.

## Проверка аналитики

Airflow запускает ручной DAG `clickhouse_check`, который выполняет `SELECT 1` в ClickHouse. Для запуска нужны работающий PostgreSQL и отдельная база `airflow`. Порядок запуска и проверки описан в [docs/analytics.md](docs/analytics.md).
