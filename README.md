# Система заявок в техническую поддержку

Учебный проект для регистрации обращений, работы операторов и анализа нагрузки на поддержку. Предпоказ запланирован на 18 декабря 2026 года.

В первой версии API доступны проверка работоспособности и документация Swagger. Создание заявок, хранение истории и отчёты находятся в разработке.

## Запуск API

После слияния [PR #2](https://github.com/Khaj1it/support-ticket-system/pull/2) приложение будет доступно в developer. До слияния используйте ветку feat/api-bootstrap.

```sh
git clone https://github.com/Khaj1it/support-ticket-system.git support
cd support
git switch feat/api-bootstrap
```

Для локального запуска нужен Python 3.11 или 3.12. Создайте окружение командой `python -m venv .venv`. В PowerShell активируйте его через `.\.venv\Scripts\Activate.ps1`, в Bash через `source .venv/bin/activate`.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn app.main:app --reload
```

Для запуска через Docker остановите локальный сервер сочетанием Ctrl+C и выполните из корня проекта

```sh
docker build -t support-api .
docker run --rm -p 127.0.0.1:8000:8000 support-api
```

Откройте [Swagger UI](http://127.0.0.1:8000/docs), выберите **GET /health → Try it out → Execute**. Ожидаемый результат — HTTP 200 и `{"status":"ok"}`. Можно также открыть [/health](http://127.0.0.1:8000/health) напрямую. Проверка подтверждает доступность API без обращения к базе данных.

## План интеграции

FastAPI сохранит заявку в PostgreSQL и отправит событие в Kafka. Обработчик запишет событие в таблицу ticket_events. Airflow прочитает историю и загрузит дневную статистику в ClickHouse.

## Команда и ветки первого дня

| Участник | Задача | Ветка | Проверяет |
| --- | --- | --- | --- |
| Юрий | FastAPI и тесты | feat/api-bootstrap | Дима |
| Дима | PostgreSQL, Kafka и Compose | feat/core-compose | Даша |
| Даша | Airflow и ClickHouse | feat/analytics-bootstrap | Юрий |

В столбце «Проверяет» указан рецензент изменений. Ветки уже созданы на GitHub. Выполните `git fetch origin`, затем `git switch имя-ветки`. Новые ветки создавайте от актуальной developer командой `git switch --no-track -c feat/имя-задачи origin/developer` после `git fetch origin`. Открывайте Pull Request из feat/* в developer. После проверки коллегой объединяйте изменения в developer. Для переноса проверенной версии в main открывайте отдельный Pull Request из developer. Храните локальные секреты в .env и используйте вымышленные данные для демонстрации.
