# Deribit Price Tracker

Backend-сервис для сбора индексных цен BTC/USD и ETH/USD с криптобиржи Deribit с периодичностью в одну минуту и предоставления истории через REST API.

## Технологии

- Python 3.12+
- FastAPI
- PostgreSQL, SQLAlchemy, Alembic
- Celery, Redis
- aiohttp
- Docker Compose, pytest

## Архитектура

- `DeribitClient` — получение цен через публичный API Deribit.
- `PriceCollector` — сбор и сохранение цен.
- `PriceRepository` — работа с базой данных.
- Celery Beat и Celery Worker — планирование и выполнение фоновых задач.
- FastAPI — предоставление REST API.

## Запуск

Требуются Docker Engine и Docker Compose.

1. Создайте файл `.env` на основе примера:

   ```bash
   cp .env.example .env
   ```

2. Запустите сервисы:

   ```bash
   docker compose up --build -d
   ```

3. Откройте документацию API: [http://localhost:8000/docs](http://localhost:8000/docs).

Просмотр логов:

```bash
docker compose logs -f api worker beat
```

Остановка сервисов:

```bash
docker compose down
```

Данные PostgreSQL сохраняются в Docker volume. Для удаления данных вместе с томом выполните `docker compose down -v`.

## API

Все эндпоинты используют метод `GET`. Поддерживаемые тикеры: `btc_usd` и `eth_usd`.

| Эндпоинт | Описание |
|---|---|
| `/api/v1/prices?ticker=btc_usd` | Получение всей истории цен |
| `/api/v1/prices/latest?ticker=eth_usd` | Получение последней цены |
| `/api/v1/prices/by-date?ticker=btc_usd&date=2026-10-14` | Получение цен за дату в UTC |
| `/health` | Проверка работоспособности сервиса |

Для эндпоинта `by-date` параметр `date` обязателен и должен иметь формат `YYYY-MM-DD`.

Ответы с историей содержат список `items` и количество записей `count`. Записи о цене включают `id`, `ticker`, `price` и `timestamp` — время в формате UNIX timestamp в секундах.

При отсутствии данных для запрошенной последней цены возвращается `404 Not Found`. Некорректные параметры приводят к `422 Unprocessable Entity`.

## Запуск тестов

Для локального запуска потребуется Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

Тесты API используют SQLite в памяти и не требуют запущенных PostgreSQL или Deribit.

## Примечания

- Миграции базы данных применяются автоматически при запуске API через Docker Compose.
- Celery Beat должен работать в одном экземпляре, чтобы избежать дублирования задач.
- Цены получаются через публичный эндпоинт [Deribit API — get_index_price](https://docs.deribit.com/api-reference/market-data/public-get_index_price).
# test_task
