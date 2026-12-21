# Проект № 2 — Детекция нарушений техники безопасности на производстве

Студент: Сивогривов Д.Е. • Группа: МА 26 ПМ • 2026

Учебный прототип. **Не является сертифицированной системой промышленной безопасности.** По умолчанию работает с синтетическим видео и собственной компактной YOLO-подобной моделью. Реальная модель Ultralytics подключается отдельно; веса для реальных СИЗ не включены. Не используйте результаты для автоматического наказания работников или управления оборудованием.

## Запуск Windows / Docker Desktop

В PowerShell в папке, содержащей `compose.yaml`:

```powershell
docker compose up --build -d
docker compose ps
docker compose exec api python -m app.demo
```

Порт API снаружи **8001**, поэтому он не конфликтует с первым проектом. Grafana: 3000, MinIO console: 9001. Внутренние порты БД и Kafka не опубликованы. При нехватке RAM остановите первый проект командой `docker compose stop` в его папке. Сборка CPU PyTorch требует доступа к интернету и нескольких ГБ на D:.

- Swagger: http://localhost:8001/docs
- Проверка: http://localhost:8001/health
- Аналитика: http://localhost:8001/dashboard
- Grafana: http://localhost:3000/d/safety — вход `admin`, пароль `demo_admin`.
- MinIO: http://localhost:9001 — `demoaccess` / `demo_password`, bucket `evidence` после прогона.

Все пароли в compose — публичные учебные значения, не реальные секреты. Только локальный стенд; для сетевого доступа нужны авторизация, TLS, отдельные секреты и политика доступа. Не публикуйте реальную запись людей в GitHub.

Демо: исходное MP4 40 кадров, 5 FPS; параметр `--fps 2` выбирает каждый второй кадр (2,5 FPS фактически), 20 сообщений. При повторе данные накапливаются. Скрипт ожидает обработку всех отправленных кадров. Запуск на Docker в среде разработки не выполнен, локальный прогон выполнен.

## Ручная обработка файла

```powershell
docker compose exec api python -m app.demo --source artifacts/demo.mp4 --fps 2 --camera demo
```

Для собственного видео поместите файл в `artifacts/input.mp4`, пересоберите `docker compose up --build -d` и укажите `--source artifacts/input.mp4`. Для RTSP доступен OpenCV VideoCapture (адрес вместо файла, сеть должна быть доступна контейнеру); переподключение к камере не реализовано, `--max-frames` ограничивает число кадров, чтение может блокироваться на неисправном RTSP. Для USB на Windows требуется отдельно настроить проброс устройства либо запустить ingestion на хосте. Не используйте синтетические веса на реальных видео как достоверную систему контроля.

## Подключение настоящей модели YOLO

Нужен собственный совместимый checkpoint Ultralytics (классы ровно `person`, `helmet`, `vest`, могут быть дополнительные). Общая COCO-модель не распознаёт каски и жилеты. Поместите доверенный `best.pt` в `artifacts/`, затем в PowerShell:

```powershell
$env:INSTALL_ULTRALYTICS='1'
$env:DETECTOR='ultralytics'
$env:YOLO_WEIGHTS='artifacts/best.pt'
docker compose up --build -d
```

Адаптер реализован, но не испытан с реальными весами. Не загружайте недоверенные `.pt` и проверьте лицензию модели/данных перед использованием. Для возврата к демо удалите три переменные окружения и выполните `docker compose up --build -d`.

## API

`GET /health` — liveness (не проверка всех зависимостей); `POST /frames?camera=demo&frame_id=<UUID>` — тело JPEG (до 600 КБ), ответ 202 `{frame_id,status}`; `GET /incidents?limit=100` — обработанные кадры с инцидентами; `GET /analytics` — счётчики; `GET /evidence/{frame_id}` — JPEG; `GET /dashboard` — HTML. Ошибки 413/422/404/503. Пример PowerShell (JPEG в текущем каталоге):

```powershell
curl.exe -X POST "http://localhost:8001/frames?camera=demo" -H "Content-Type: image/jpeg" --data-binary "@frame.jpg"
Invoke-RestMethod http://localhost:8001/analytics
```

## Kafka и хранение

`safety.frames` → `safety.detections` → PostgreSQL + MinIO; `safety.dlq` для ошибок. Один partition на topic, ключ camera, ручной commit после сохранения или успешной отправки в DLQ. Группы `safety-detect`, `safety-incident`. TTL Kafka 24 ч; raw JPEG передаётся base64. PostgreSQL хранит кадры и инциденты, MinIO — размеченные кадры (включая кадры без нарушения). Политика учебного стенда: 30 дней; ручная очистка, не автоматический TTL:

```powershell
docker compose exec api python -m app.retention --days 30
docker compose exec api python -m app.retention --days 30 --apply
```

Второй вызов удаляет данные без возможности восстановления. Включайте только по согласованной политике. Проверка DLQ: `docker compose logs detect incident`; для просмотра сообщений `docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic safety.dlq --from-beginning --timeout-ms 3000`.

## Локальные тесты (без Kafka/БД)

```powershell
docker compose exec api python -m pytest -q
```

Либо установите Python 3.11, CPU PyTorch и requirements.txt; `$env:MODE='local'`, `python -m uvicorn app.api:app --port 8001`. В local используется MemoryRepository, данные исчезают при остановке. Для переобучения `python -m app.train`. Тесты, лог реального локального прогона, метрики, веса и видео находятся в `artifacts/`.

## Результаты демонстрации

[Отчёт в Markdown](REPORT.md) · [Отчёт PDF](REPORT.pdf) · [Снимки экрана](screenshots/)

При обработке 20 кадров зарегистрировано 15 событий, по 5 для каждого типа нарушения. В хранилище MinIO сохранено 20 объектов. Снимки запуска, Swagger, аналитической панели, Grafana и MinIO приведены в разделе 8 отчёта.

Для остановки используйте `docker compose stop`, для повторного запуска — `docker compose up -d`.
