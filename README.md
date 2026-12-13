# Ресторан «Муховиков»: база данных и веб-приложение

Учебный проект по дисциплине «Базы данных». База данных ресторана в PostgreSQL
(8 таблиц в третьей нормальной форме) и веб-приложение на Python (Flask), в котором
по каждой таблице можно просматривать, добавлять, изменять и удалять записи.

Внешние ключи выбираются из выпадающих списков по названию. Если база данных
отвергает запись (например, гостей больше, чем мест за столом), приложение
показывает сообщение об ошибке и ничего не сохраняет.

## 1. Как подключить базу данных

Нужен установленный PostgreSQL. Параметры подключения:

| Параметр | Значение |
|---|---|
| Хост | `localhost` |
| Порт | `5432` |
| Имя базы | `mukhovikov` |
| Пользователь | `postgres` |
| Пароль | тот, что задан при установке PostgreSQL |

Строка подключения: `postgresql://postgres:ПАРОЛЬ@localhost:5432/mukhovikov`

1. Создайте пустую базу. Через pgAdmin: правая кнопка на «Databases», затем
   Create, Database, имя `mukhovikov`. Или командой:

   ```
   psql -U postgres -c "CREATE DATABASE mukhovikov"
   ```

2. Скопируйте файл `.env.example` в `.env` и впишите свой пароль в `DB_PASSWORD`
   (остальные значения совпадают с таблицей выше):

   ```
   cp .env.example .env        # Git Bash, macOS, Linux
   copy .env.example .env      # Windows PowerShell
   ```

   Приложение читает параметры подключения из файла `.env`.

## 2. Как создать таблицы

Выполните два скрипта из папки `sql` (сначала структура, затем тестовые данные):

```
psql -U postgres -d mukhovikov -f sql/schema.sql
psql -U postgres -d mukhovikov -f sql/seed.sql
```

Если команда `psql` не найдена (Windows), вызовите её по полному пути, например:

```
"/c/Program Files/PostgreSQL/19/bin/psql.exe" -U postgres -d mukhovikov -f sql/schema.sql      # Git Bash
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -U postgres -d mukhovikov -f sql/schema.sql   # PowerShell
```

Другой способ: открыть файлы в pgAdmin (Query Tool, кнопка Open File) и нажать F5.
Скрипты можно запускать повторно, старые данные при этом пересоздаются.

## 3. Как запустить приложение

Нужен Python 3.10 или новее. В папке проекта выполните:

```
python -m venv venv
source venv/Scripts/activate      # Git Bash (Windows)
pip install -r requirements.txt
python app.py
```

Затем откройте в браузере http://127.0.0.1:5000

Другие оболочки: в Windows PowerShell окружение активируется командой
`.\venv\Scripts\Activate.ps1` (если PowerShell не разрешает, выполните один раз
`Set-ExecutionPolicy -Scope Process Bypass`), на macOS и Linux - `source venv/bin/activate`.

## Структура проекта

| Путь | Назначение |
|---|---|
| `app.py` | приложение Flask: страницы, запросы к базе, разбор ошибок |
| `tables.py` | описание таблиц и полей форм (на нём строится весь интерфейс) |
| `templates/` | HTML-шаблоны страниц |
| `static/style.css` | оформление |
| `sql/schema.sql` | создание доменов, таблиц, триггеров и представления |
| `sql/seed.sql` | тестовые данные |
| `requirements.txt` | зависимости Python |
| `.env.example` | образец файла с параметрами подключения |

## Возможные проблемы

- **Страница «Нет связи с базой данных».** Проверьте, что служба PostgreSQL запущена,
  база `mukhovikov` создана, а в `.env` верны пароль и порт.
- **Ошибка `relation ... does not exist`.** Не выполнены скрипты из раздела 2.
- **Ошибка `pip` при установке `psycopg`.** Обновите pip: `python -m pip install --upgrade pip`.