## Стек

- Python 3.12+
- FastAPI
- SQLAlchemy 2
- SQLite по умолчанию
- Jinja2 / HTML
- CSS
- JavaScript

## Локальный запуск

### 1. Создать виртуальное окружение

```bash
python -m venv .venv
```

### 2. Активировать окружение

Windows:

```bash
.venv\Scripts\activate
```

Linux / macOS:

```bash
source .venv/bin/activate
```

### 3. Установить зависимости

```bash
pip install -r requirements.txt
```

### 4. Запустить приложение

```bash
uvicorn app.main:app --reload
```

Приложение будет доступно по адресу:

```text
http://127.0.0.1:8000/employees
```
## Добавить тестовые данные

После установки зависимостей можно выполнить:

```bash
python -m app.seed
```

## Запуск через Docker

```bash
docker build -t employee-registry .
docker run --rm -p 8000:8000 employee-registry
```

После запуска откройте:

```text
http://127.0.0.1:8000/employees
```
