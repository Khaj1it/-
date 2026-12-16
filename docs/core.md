# PostgreSQL и Kafka: локальное окружение

Нужны запущенный Docker Desktop, Docker Compose и Python 3 для генерации `.env`.
Команды выполняются из корня репозитория.

## Первый запуск

```bash
python3 scripts/init_env.py
docker compose config --quiet
docker compose up -d postgres kafka kafka-init
docker compose ps -a
```

Скрипт создаёт `.env` со случайным локальным паролем и новым ID кластера Kafka.
Существующий `.env` он не перезаписывает. Файл исключён из Git.
По архитектуре компьютера выбирается образ Kafka: `confluentinc/cp-kafka:7.9.11.arm64`
для Apple Silicon/ARM64 или `confluentinc/cp-kafka:7.9.11` для Intel/AMD64.
Используется PostgreSQL `postgres:16.11-alpine`.

При ручной настройке скопируйте `.env.example` в `.env`, замените пароль и
сгенерируйте ID командой `docker run --rm confluentinc/cp-kafka:7.9.11.arm64 kafka-storage random-uuid`.
На Intel/AMD используйте образ без суффикса `.arm64` и в этой команде, и в `.env`.
Не меняйте `KAFKA_CLUSTER_ID` при повторном запуске существующего тома Kafka.

`postgres` и `kafka` должны перейти в `healthy`. Сервис `kafka-init` ожидает
готовности Kafka, создаёт тему и завершается с кодом `0`: `Exited (0)` — успех.
Первая загрузка образов может занять несколько минут.

## Проверка баз данных

```bash
docker compose exec postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d support -tAc "SELECT 1"'
docker compose exec postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d airflow -tAc "SELECT 1"'
```

Каждая команда должна вернуть `1`. Официальный образ создаёт `support`
через `POSTGRES_DB`, а `infra/postgres/init-airflow.sh` создаёт отдельную
базу `airflow` для метаданных Airflow. Скрипты `/docker-entrypoint-initdb.d`
выполняются только при инициализации нового тома PostgreSQL.

## Проверка Kafka

```bash
docker compose exec kafka kafka-topics --bootstrap-server kafka:9092 --list
docker compose exec kafka kafka-topics --bootstrap-server kafka:9092 --describe --topic ticket.events.v1
```

Должна существовать тема `ticket.events.v1` с одной партицией и фактором
репликации `1`. Используется один узел Kafka в KRaft с ролями broker и
controller, без ZooKeeper. Это окружение для локальной учебной разработки.

Повторяемость создания темы проверяется так:

```bash
docker compose run --rm kafka-init
docker compose exec kafka kafka-topics --bootstrap-server kafka:9092 --describe --topic ticket.events.v1
```

Повторная инициализация должна завершиться успешно благодаря `--if-not-exists`.
Автоматическое создание произвольных тем отключено.

## Подключение API и аналитики

| Параметр | Значение |
|---|---|
| PostgreSQL в сети Compose | `postgres:5432` |
| База приложения | `support` |
| База метаданных Airflow | `airflow` |
| Пользователь и пароль PostgreSQL | `POSTGRES_USER`, `POSTGRES_PASSWORD` из `.env` |
| PostgreSQL с компьютера | `localhost:5432`, порт меняется через `POSTGRES_PORT` |
| Kafka в сети Compose | `kafka:9092` |
| Kafka с компьютера | `localhost:29092`, порт меняется через `KAFKA_EXTERNAL_PORT` |
| Тема событий | `ticket.events.v1` |

Даше для интеграции нужны PostgreSQL 16.11, база `airflow`, адрес
`postgres:5432` и имена `POSTGRES_USER`, `POSTGRES_PASSWORD`. Секретное
значение пароля не публикуйте в Issue или PR. Каждый разработчик генерирует
свой `.env`. Пароль состоит из hex-символов и подходит для строки подключения.
Airflow и ClickHouse подключаются отдельным PR после слияния этой части.

Kafka объявляет внутренний адрес `kafka:9092` для контейнеров и внешний
`localhost:29092` для приложений на компьютере. Порты опубликованы только
на `127.0.0.1`. Порт контроллера `9093` наружу не публикуется.

## План таблиц приложения

Это план для последующих миграций; сегодня создаются только базы данных.

```mermaid
erDiagram
    users ||--o{ tickets : creates
    users o|--o{ tickets : assigned
    users ||--o{ comments : writes
    tickets ||--o{ comments : contains
    tickets ||--o{ ticket_events : has
```

`users` хранит участников, `tickets` — заявки, `comments` — комментарии,
`ticket_events` — события из Kafka с уникальным `event_id` для защиты от
повторной обработки. Для удалённых заявок события остаются: способ хранения
ссылки на удалённую заявку уточняется при реализации миграций.

## Остановка и сохранение данных

```bash
docker compose down
docker compose up -d postgres kafka kafka-init
```

Тома `postgres_data` и `kafka_data` сохраняются после `down`. После повторного
запуска повторите проверки обеих баз и темы. Для проверки сохранности записей
позже будут добавлены интеграционные сценарии с тестовыми данными.
`docker compose down -v` удаляет тома вместе с данными; для обычной остановки
не используйте `-v`.

## Обработчик событий заявок

Обработчик читает `ticket.events.v1` из `kafka:9092` и пишет в базу `support`.
Перед его запуском примените миграции. Команда `run` выполняет их в том же
образе и с теми же настройками PostgreSQL, что и обработчик. Она не касается
базы метаданных Airflow.

```bash
docker compose up -d --wait postgres kafka kafka-init
docker compose build ticket-consumer
docker compose run --rm --no-deps ticket-consumer python -m alembic upgrade head
docker compose up -d ticket-consumer
docker compose logs -f ticket-consumer
```

Для локального запуска Python вне Compose задайте `KAFKA_BOOTSTRAP_SERVERS`
равным `localhost:29092` и настройки PostgreSQL из раздела выше. Запустите
`python -m alembic upgrade head`, затем `python -m app.consumer`.

Проверка повторов и восстановления (на тестовой установке) использует два
разных `event_id`. Первое событие посылается дважды, затем идут неверный JSON
и второе корректное событие:

```bash
docker compose exec -T kafka kafka-console-producer --bootstrap-server kafka:9092 --topic ticket.events.v1 --property parse.key=true --property key.separator=: <<'EOF'
42:{"event_id":"94f60527-711f-47ab-b7c7-663c9e5e47be","ticket_id":42,"event_type":"ticket.created","category":"network","status":"NEW","occurred_at":"2026-12-16T03:00:00Z","created_at":"2026-12-16T03:00:00Z"}
42:{"event_id":"94f60527-711f-47ab-b7c7-663c9e5e47be","ticket_id":42,"event_type":"ticket.created","category":"network","status":"NEW","occurred_at":"2026-12-16T03:00:00Z","created_at":"2026-12-16T03:00:00Z"}
42:{
43:{"event_id":"20f30fe0-19f5-4b7e-b145-6303bad55731","ticket_id":43,"event_type":"ticket.created","category":"access","status":"NEW","occurred_at":"2026-12-16T03:01:00Z","created_at":"2026-12-16T03:01:00Z"}
EOF
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d support -c "SELECT event_id, ticket_id FROM ticket_events WHERE ticket_id IN (42,43) ORDER BY ticket_id"'
docker compose restart ticket-consumer
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d support -c "SELECT event_id, ticket_id FROM ticket_events WHERE ticket_id IN (42,43) ORDER BY ticket_id"'
```

Ожидаются ровно две строки до и после перезапуска. В логах обработчика должно
быть предупреждение о неверном JSON. При сбое БД обработчик повторяет запись
того же сообщения; offset подтверждается только после commit транзакции.

## Диагностика

```bash
docker compose ps -a
docker compose logs --tail=80 postgres kafka kafka-init
```

Если занят порт 5432, укажите свободный `POSTGRES_PORT` в `.env`; адрес
внутри Compose останется `postgres:5432`. Аналогично можно сменить
`KAFKA_EXTERNAL_PORT`. Если база `airflow` не появилась в ранее созданном
томе, после проверки подключения выполните скрипт вручную без удаления данных:

```bash
docker compose exec postgres bash /docker-entrypoint-initdb.d/10-init-airflow.sh
```

Не публикуйте полный вывод `docker compose config`: он содержит пароль.
Для проверки структуры используйте `docker compose config --quiet`.

## Документация образов

- [Инициализация PostgreSQL](https://hub.docker.com/_/postgres).
- [Настройки Kafka KRaft](https://docs.confluent.io/platform/7.9/installation/docker/config-reference.html).
