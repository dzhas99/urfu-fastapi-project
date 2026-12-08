# ToDo и сокращение ссылок

Два приложения FastAPI с SQLite. У каждого сервиса свой Dockerfile и свой том для базы данных.

## Запуск локально

Python 3.11+. Из корня проекта:

```bash
python -m pip install -r requirements-dev.txt
python -m uvicorn todo_app.main:app --port 8000
```

В другом терминале:

```bash
python -m uvicorn shorturl_app.main:app --port 8001
```

Swagger: http://localhost:8000/docs и http://localhost:8001/docs.

## Запуск в Docker

```bash
docker volume create todo_data
docker volume create shorturl_data
docker build -t todo-service:local todo_app/
docker build -t shorturl-service:local shorturl_app/
docker run -d --name urfu-todo -p 8000:80 -v todo_data:/app/data todo-service:local
docker run -d --name urfu-shorturl -p 8001:80 -v shorturl_data:/app/data shorturl-service:local
```

## Проверка

В Swagger выполнить `POST /items` с телом `{"title":"Прочитать лекцию"}` и проверить `GET /items`. По полученному ID проверить GET, PUT и DELETE. Для ShortURL отправить `POST /shorten` с телом `{"url":"https://example.com/"}`; проверить `GET /stats/{short_id}` и переход по короткой ссылке.

Создать запись в каждом сервисе, перезапустить контейнеры и проверить, что записи остались:

```bash
docker restart urfu-todo urfu-shorturl
```

Файлы SQLite находятся в `/app/data`. Если удалить и заново создать контейнер с тем же томом, данные также должны сохраниться.

Автоматические тесты:

```bash
python -m pytest -q
```
