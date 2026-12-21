# Проект № 3. Генерация SQL по естественному языку через LLM

Сивогривов Денис, МА 26 ПМ.

[Отчёт](REPORT.md) · [PDF](REPORT.pdf) · [Скриншоты](screenshots/)

 Учебная база продаж (1200 синтетических заказов). Реальная локальная LLM Qwen2.5 через Ollama, отдельный baseline на правилах, SQLGlot, PostgreSQL, Redis, Kafka и FastAPI. Никакой платный API не требуется. LLM не имеет доступа к БД: получает только схему и найденные фрагменты справочника; выполняется только серверный SQL из разрешённого каталога. Не предназначено для произвольных SQL-запросов.

## Запуск Windows / Docker Desktop

1. Остановить другие учебные проекты, если не хватает RAM (из их папок `docker compose stop`). Открыть PowerShell **в папке данного проекта**, где находится compose.yaml. Убедиться, что Docker Engine запущен и на диске Docker достаточно места.
2. `docker compose up --build -d`
3. `docker compose ps` (kafka-init — одноразовый контейнер, должен завершиться успешно).
4. Скачать веса модели в том Ollama (около 986 МБ, кроме самого образа): `docker compose exec ollama ollama pull qwen2.5:1.5b`. Проверить `docker compose exec ollama ollama list`. Ollama работает на CPU, GPU не обязателен. Если изменили LLM_MODEL, загрузить соответствующую модель. Модель не включена в ZIP.
5. Проверить инфраструктуру без LLM: `docker compose exec api python -m app.demo --engine baseline` — ожидаются 3 DONE и 1 REJECTED при успешном запуске.
6. Проверить реальную модель: `docker compose exec api python -m app.demo --engine llm`. Результаты могут отличаться, отклонение неудачного SQL является штатным поведением. Никакой скрытой подмены LLM правилами нет.
7. Открыть http://localhost:8002/dashboard, выбрать LLM, ввести вопрос, нажать «Выполнить запрос». Примеры: «Выручка по регионам», «Сколько заказов всего?», «Средний чек по категориям», «Выручка в январе». Swagger: http://localhost:8002/docs; health: http://localhost:8002/health.
8. Оценить реальную LLM на 24 вопросах: `docker compose exec -T api python -m app.evaluate --remote llm | Tee-Object -FilePath artifacts/llm_evaluation.log` (PowerShell). Оценка может быть медленной на CPU; итоговый JSON содержит execution_correct и exact_correct. Для baseline аналогично `--remote baseline`. Повторные запросы могут использовать кэш; для измерения холодного времени очистить только кэш тестового стенда либо сменить версию ключа; результаты и данные не удалять.
9. Запуск тестов в контейнере с установленным SQLGlot: `docker compose exec api python -m pytest -q`. Это локальные тесты, не замена сквозному тесту. Просмотр логов: `docker compose logs --tail=80 api worker ollama`. При ошибке загрузки модели проверить сеть и свободное место. Если LLM не отвечает, запустить baseline отдельно, проверить Ollama, не считать baseline результатом LLM.
10. Остановка: `docker compose stop`; запуск: `docker compose up -d`. Не использовать `down -v`, если нужны данные.

API key по умолчанию `demo-key`, только для локального стенда. В Swagger для защищённых методов указывается заголовок `x-api-key`. Пример POST `/queries`: `{"question":"Выручка по регионам","engine":"llm"}`. Ответ 202 содержит id и status; GET `/queries/{id}` возвращает состояние и результат; GET `/history` — последние 30 запросов. `/health` — liveness, не проверяет все сервисы. Порт 8002 проброшен только на loopback. У PostgreSQL отдельные роли reader и app, демонстрационные пароли в SQL/Compose необходимо заменить перед любым развёртыванием вне личного ПК.

## Как устроено

Kafka: `sql.requests.v1`, `sql.results.v1`, `sql.dlq.v1`, ключ — UUID, consumer group `sql-workers-v1`. В БД запись запроса создаётся до публикации; если Kafka недоступна, повторить POST с тем же request_id. После фиксации результата и подтверждения публикации worker подтверждает offset. Доставка at-least-once, повторные события возможны. Redis кэширует только разрешённый SQL (TTL 1 ч). PostgreSQL хранит sales и jobs; история интерфейса ограничена 30 записями. SQL-запрос ограничен одним SELECT, каталожным шаблоном, 100 строками (топ-5 — 5), statement_timeout 3 с. Проект не является универсальной SQL-песочницей. Подробности приведены в [отчёте](REPORT.md).

