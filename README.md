# Реестр пациентов

Приложение для ведения реестра пациентов, учёта случаев заболеваний, обследований и формирования статистической отчётности.

Проект состоит из серверной части на Django и настольного приложения на PySide6. Для хранения данных используется PostgreSQL.

## 1. Используемые технологии

- Python 3.11 или новее
- Django
- Django REST Framework
- PostgreSQL 17
- PySide6
- Git

## 2. Системные требования

Для запуска проекта необходимы:

- Windows 10 или Windows 11;
- Python 3.11 или новее;
- PostgreSQL 17;
- Git (при скачивании через Git).

## 3. Скачивание проекта

1. Откройте репозиторий: https://github.com/Maksim10H/HospitalProject
2. Нажмите кнопку **Code**.
3. Выберите **Download ZIP**.
4. Распакуйте архив, например, в папку `C:\HospitalProject`.

Также можно скачать проект через Git:

```powershell
git clone https://github.com/Maksim10H/HospitalProject.git
```

## 4. Создание виртуального окружения

Откройте PowerShell в папке проекта и выполните:

```powershell
python -m venv venv
```

Активируйте виртуальное окружение:

```powershell
.\venv\Scripts\Activate.ps1
```

Если Windows запрещает выполнение скриптов, выполните:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

После этого повторите активацию.

## 5. Установка зависимостей

В активированном виртуальном окружении выполните:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 6. Настройка PostgreSQL

Создайте пользователя и базу данных PostgreSQL.

Откройте PostgreSQL через SQL Shell (psql) и выполните:

```sql
CREATE USER hospital_app WITH PASSWORD 'ВАШ_ПАРОЛЬ';
```

Затем:

```sql
CREATE DATABASE hospital_registry OWNER hospital_app;
```

Вместо `ВАШ_ПАРОЛЬ` укажите собственный надёжный пароль.

Если пользователь или база уже существуют, повторно создавать их не нужно.

## 7. Настройка переменных окружения

В корневой папке проекта находится файл `.env.example`.

Создайте его копию:

```powershell
Copy-Item .env.example .env
```

Откройте `.env`:

```powershell
notepad .env
```

Укажите собственные значения:

- `DJANGO_SECRET_KEY` — новый секретный ключ Django;
- `DJANGO_DEBUG=True` — режим локальной разработки;
- `DB_NAME=hospital_registry`;
- `DB_USER=hospital_app`;
- `DB_PASSWORD` — пароль пользователя PostgreSQL;
- `DB_HOST=127.0.0.1`;
- `DB_PORT=5432`.

Сохраните файл.

**Важно:** файл `.env` содержит секретные данные и не должен публиковаться в GitHub. Для этого он добавлен в `.gitignore`.

## 8. Подготовка базы данных

В корневой папке проекта выполните:

```powershell
python backend\manage.py migrate
```

Команда создаст необходимые таблицы и применит миграции.

## 9. Создание администратора

Выполните:

```powershell
python backend\manage.py createsuperuser
```

Введите имя пользователя и придумайте надёжный пароль.

Эта учётная запись используется для административного доступа.

## 10. Запуск серверной части

Запустите Django:

```powershell
python backend\manage.py runserver
```

Сервер будет доступен по адресу:

http://127.0.0.1:8000/

Административная панель:

http://127.0.0.1:8000/admin/

Не закрывайте окно PowerShell, пока работает приложение.

## 11. Запуск настольного приложения

Откройте второе окно PowerShell.

Перейдите в папку проекта:

```powershell
cd C:\HospitalProject
```

Активируйте виртуальное окружение:

```powershell
.\venv\Scripts\Activate.ps1
```

Запустите приложение:

```powershell
python desktop\main.py
```

Настольное приложение использует серверную часть проекта, поэтому перед его запуском необходимо запустить Django.

## 12. Структура проекта

```text
HospitalProject/
│
├── backend/
│   ├── analytics/
│   ├── audit/
│   ├── config/
│   ├── diseases/
│   ├── examinations/
│   ├── patients/
│   └── manage.py
│
├── desktop/
│   └── main.py
│
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## 13. Безопасность

- Не публикуйте файл `.env`.
- Не размещайте пароли и секретные ключи в исходном коде.
- Не используйте режим DEBUG на публичном сервере.
- Не загружайте реальные персональные и медицинские данные пациентов в публичный репозиторий.
- Создавайте резервные копии базы данных и храните их в защищённом месте.

**Примечание:** скачивание проекта с GitHub не включает базу данных и содержащиеся в ней записи. Для переноса данных необходимо отдельно подготовить и безопасно передать резервную копию PostgreSQL.