# 03. Архитектура и стек

Все утверждения о библиотеках сверены с актуальной документацией через Context7 и с PyPI (октябрь 2026). Ссылки на источники — в конце документа.

## 1. Стек

| Компонент | Выбор | Версия (pin) | Почему |
|---|---|---|---|
| Язык | Python | **3.12** | aiogram 3.31 поддерживает `>=3.10,<3.15`; 3.12 — стабильная середина. Прототип собирался под 3.11 и 3.13 — фиксируем одну |
| Фреймворк бота | aiogram | `>=3.31,<4` | Последняя версия 3.31.0. В прототипе 3.13.1 — сильно устарела (нет новых полей Bot API, тестовых утилит `feed_raw_update` в документации и т. д.) |
| ORM | SQLAlchemy (async) | `>=2.0,<2.1` | Рекомендован ТЗ; асинхронный режим с aiosqlite |
| Драйвер БД | aiosqlite | последняя | async-драйвер SQLite для SQLAlchemy (`sqlite+aiosqlite:///...`) |
| Миграции | Alembic | `>=1.13` | Шаблон `-t async`, batch-режим для SQLite |
| Планировщик | APScheduler | `>=3.11,<4` | Стабильная 3.11.3; ветка 4.x — только альфы (4.0.0a6), в прод не берём |
| Конфиг | pydantic-settings | `>=2` | Типизированная загрузка `.env`, валидация при старте |
| Часовые пояса | `zoneinfo` + `tzdata` | — | `tzdata` нужен на Windows (у части команды Windows) |
| Прокси (dev) | aiohttp-socks | — | Требуется для `AiohttpSession(proxy=...)` |
| .ics (Could) | icalendar | `>=6` | RFC 5545, поддержка RRULE и VALARM |
| Тесты | pytest, pytest-asyncio | — | + встроенный в aiogram `Dispatcher.feed_raw_update` |
| Линтер/формат | ruff | — | один инструмент вместо flake8+black+isort |
| Зависимости | uv (или pip + requirements.txt) | — | lock-файл, воспроизводимая установка |

### Что сознательно не берём

| Кандидат | Почему нет |
|---|---|
| PostgreSQL, Redis | Избыточно для 23 пользователей; SQLite — один файл, бэкап копированием. Шаблоны вроде `wakaree/aiogram_bot_template` используют их, но там цель — масштабируемость |
| Dishka (DI-контейнер) | Хорош в больших проектах; нам хватит встроенного DI aiogram (`dp["..."]`, middleware) |
| aiogram-dialog | Отличная библиотека «GUI-окон» с готовой пагинацией (`ScrollingGroup` + `Select`), но отдельная парадигма со своей кривой обучения. Для 3 разделов проще свой хелпер пагинации. Оставляем как запасной вариант — см. ADR-004 |
| APScheduler 4.x | Только альфа-версии |
| Webhook + FastAPI | Long polling не требует домена, HTTPS и открытых портов |

## 2. Слои

```
Telegram ──► handlers (роутеры aiogram) ─┐
                                         ├─► services (бизнес-логика, правила, алгоритмы A1–A4)
APScheduler ──► jobs (тики планировщика) ─┘            │
                                                        ▼
                                              repositories (SQLAlchemy)
                                                        │
                                                        ▼
                                                     SQLite
```

Правила:

1. **handlers** только разбирают апдейт, проверяют ввод на уровне формата, вызывают сервис и рисуют ответ (текст из `texts`, клавиатура из `keyboards`). Никакого SQL.
2. **services** не знают про aiogram (кроме, при необходимости, интерфейса отправки сообщений). Здесь A1–A4, правила флагов FR-18, расчёт «что напомнить».
3. **repositories** — единственное место с запросами к БД.
4. **jobs** планировщика — тонкие обёртки: «вызвать сервис → отправить результат → отметить отправку».

Идея взята из признанных шаблонов (подробнее — [06-research.md](06-research.md)): в `wakaree/aiogram_bot_template` цепочка handler → flow → interactor → presenter → renderer, и только renderer вызывает Bot API. Мы берём облегчённую версию из трёх слоёв — для проекта такого размера это оптимум между порядком и количеством кода.

Ключевое следствие: бизнес-логику (A1–A4, FR-18/19) можно тестировать чистыми юнит-тестами без Telegram.

## 3. Структура проекта

```
DeadlineTyan/
├── docs/                      # эта документация
├── bot/
│   ├── __main__.py            # точка входа: python -m bot
│   ├── config.py              # pydantic-settings
│   ├── texts.py               # ВСЕ тексты бота (тон «Тян»)
│   ├── logging_setup.py
│   ├── db/
│   │   ├── base.py            # engine, session factory, PRAGMA foreign_keys
│   │   ├── models.py          # 6 таблиц
│   │   └── repositories/      # users.py, disciplines.py, lessons.py, deadlines.py, settings.py, reminder_log.py
│   ├── services/
│   │   ├── normalize.py       # нормализация строк (A1/A3)
│   │   ├── validation.py      # правила 3.3: время, дата, ссылка, длины
│   │   ├── disciplines.py
│   │   ├── lessons.py         # A2
│   │   ├── deadlines.py       # A3, A4, флаги FR-18
│   │   ├── reminders.py       # что напомнить (FR-18, FR-19)
│   │   └── clock.py           # «сейчас» в TZ — подменяется в тестах
│   ├── handlers/
│   │   ├── start.py           # FR-01, FR-03
│   │   ├── disciplines.py     # FR-04..07
│   │   ├── schedule.py        # FR-08..12
│   │   ├── deadlines.py       # FR-13..17
│   │   ├── group.py           # FR-20 /set_topic
│   │   └── fallback.py        # «нажми кнопку», чужие типы сообщений
│   ├── keyboards/
│   │   ├── callbacks.py       # фабрики CallbackData
│   │   ├── pagination.py      # FR-22
│   │   └── builders.py
│   ├── middlewares/
│   │   ├── db.py              # сессия БД в каждый хендлер
│   │   └── user.py            # загрузка users (+ is_admin) при каждом апдейте
│   ├── filters/
│   │   └── admin.py           # IsAdmin
│   ├── states.py              # StatesGroup диалогов
│   └── scheduler/
│       ├── setup.py           # AsyncIOScheduler, job_defaults
│       └── jobs.py            # daily_deadlines, lesson_tick, backup
├── migrations/                # Alembic
├── tests/
├── deploy/
│   ├── deadline-tyan.service  # systemd
│   └── backup.sh
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
```

## 4. Конфигурация

```python
# bot/config.py
from datetime import time
from typing import Literal
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: SecretStr
    mode: Literal["dev", "prod"] = "prod"
    proxy_url: str | None = None          # используется только при mode=dev

    db_path: str = "data/bot.db"
    timezone: str = "Europe/Moscow"    # не TZ: эта переменная системная
    deadline_check_time: time = time(9, 0)
    lesson_remind_minutes: int = 15
    urgency_high_days: int = 1
    urgency_medium_days: int = 7

    initial_admin_ids: list[int] = []     # выставить is_admin при первом запуске
    log_dir: str = "logs"
```

Проверено (Context7, pydantic-settings): `SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")`; `extra="ignore"` — чтобы лишние переменные не роняли старт.

Правило: **в prod `proxy_url` игнорируется**, даже если задан (защита от требования «прокси не должен попадать в prod»), и об этом пишется предупреждение в лог.

### Прокси в dev

Проверено (Context7, aiogram `AiohttpSession`): требуется пакет `aiohttp-socks`; поддерживаются `http` (tunneling), `socks4(a)`, `socks5`.

```python
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

session = AiohttpSession(proxy=settings.proxy_url) if settings.mode == "dev" and settings.proxy_url else None
bot = Bot(
    token=settings.bot_token.get_secret_value(),
    session=session,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
```

`parse_mode` задаётся **один раз** в `DefaultBotProperties` (в прототипе он дублируется в каждом `answer`).

## 5. База данных

### 5.1. Внешние ключи в SQLite

Проверено (Context7, SQLAlchemy 2.0, SQLite dialect): в SQLite FK **по умолчанию не работают**; `PRAGMA foreign_keys=ON` нужно выполнять на **каждом** соединении через событие `connect`. Для aiosqlite слушатель вешается на `engine.sync_engine`.

```python
from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

engine = create_async_engine(f"sqlite+aiosqlite:///{settings.db_path}")

@event.listens_for(engine.sync_engine, "connect")
def _sqlite_pragmas(dbapi_connection, _record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")   # чтение не блокирует запись, безопасный онлайн-бэкап
    cursor.close()

session_factory = async_sessionmaker(engine, expire_on_commit=False)
```

> Документация SQLAlchemy показывает вариант с временным `autocommit=True` для драйвера sqlite3 и отдельно отмечает, что aiosqlite этот атрибут пока не выставляет. Поэтому **обязателен тест**: попытка удалить дисциплину с парами должна падать с `IntegrityError` (см. план, этап 1).

### 5.2. Миграции

Проверено (Context7, Alembic):

- инициализация: `alembic init -t async migrations`;
- SQLite не умеет большинство `ALTER TABLE`, поэтому в `env.py` — `context.configure(..., render_as_batch=True)`. Режим безопасен и для других СУБД.

### 5.3. Время

- `weekday` 1–7 (Пн = 1) совпадает с Python `date.isoweekday()`. **Внимание:** в APScheduler `day_of_week` 0–6 (Пн = 0) — в cron-триггерах не путать.
- `due_at`, `created_at`, `sent_at` — хранятся в **UTC** (naive), переводятся в TZ конфигурации на входе/выходе. ADR-007.
- Все «сейчас» берутся из `services/clock.py` — так время подменяется в тестах.
- «Разница в календарных днях» (A4, FR-18) = `(due_local.date() - now_local.date()).days`, а не `timedelta // 1 day`.

### 5.4. Модели

Таблицы и ограничения — ровно по [02-requirements.md §3](02-requirements.md#3-данные). Дополнительно:

- `CHECK (weekday BETWEEN 1 AND 7)`, `CHECK (end_time > start_time)`, `CHECK (format IN ('offline','online'))`;
- `CHECK ((format='offline' AND room IS NOT NULL) OR (format='online' AND link IS NOT NULL))` — правило «аудитория или ссылка» на уровне БД;
- индексы: `deadlines(due_at)`, `deadlines(discipline_id)`, `lessons(weekday, start_time)`.

## 6. Диалоги и навигация

### 6.1. CallbackData

Проверено (Context7, aiogram `CallbackData`): `pack()` сам бросает `ValueError`, если результат длиннее **64 байт** (`MAX_CALLBACK_LENGTH = 64`); разделитель по умолчанию `:`; поддерживаются `str`, `int`, `bool`, `Enum`/`IntEnum` и др.

```python
from enum import Enum
from aiogram.filters.callback_data import CallbackData

class Section(str, Enum):
    disc = "d"; lesson = "l"; deadline = "dl"

class Nav(CallbackData, prefix="nav"):          # экраны и пагинация
    section: Section
    page: int = 0

class Item(CallbackData, prefix="it"):          # открыть карточку
    section: Section
    id: int

class Act(CallbackData, prefix="act"):          # админские действия
    section: Section
    action: str      # add / edit / del / del_yes / field
    id: int = 0
    field: str = ""
```

Хендлеры фильтруются `Item.filter(F.section == Section.deadline)`. В callback — только id, никаких названий (FR-22).

### 6.2. Права

- **Middleware `user.py`** на каждый апдейт загружает/создаёт пользователя и кладёт `user` в данные хендлера → `is_admin` всегда свежий (FR-02).
- **Фильтр `IsAdmin`** на всех админских роутерах (callback и message) → подменённый callback отклоняется **до** логики, с текстом «Не трогай мои кнопочки!».
- Скрытие кнопок — только UX, не защита.

### 6.3. FSM

- Классический `StatesGroup` на каждый диалог (`AddDeadline`, `EditField`, …).
- **Один универсальный сценарий редактирования** (FR-06): `EditField` хранит в FSM-data `section`, `id`, `field`; валидатор и сохранение выбираются по таблице полей. Три сущности × N полей не превращаются в 15 копий кода.
- Хранилище FSM: `MemoryStorage`. Проверено (Context7): данные теряются при перезапуске — документация не рекомендует его для прода. Для нас последствие — админ, начавший диалог в момент рестарта, начнёт его заново; это приемлемо. Если станет мешать — своя `SQLiteStorage` поверх `BaseStorage` (несколько методов: `set_state/get_state/set_data/get_data`). ADR-005.
- `Dispatcher(events_isolation=SimpleEventIsolation())` — из официального примера Scenes: защищает от гонок при быстрых повторных нажатиях одного пользователя.
- Альтернатива — встроенные в aiogram **Scenes** (`Scene`, `SceneRegistry`, `wizard.back/exit`). Подходят для мастеров, но для единообразия и прозрачности берём классический FSM. ADR-004.

### 6.4. Пагинация (FR-22)

Хелпер `paginate(items, page, per_page=6)` → кнопки записей + ряд `« 2/5 »` + «Назад». Номер страницы — в `Nav.page`.

### 6.5. Ответы на нажатия

- Каждый callback завершается `call.answer()` (иначе у пользователя «часики»).
- Навигация — через `edit_text` (одно «живое» сообщение-меню вместо ленты); исключение `TelegramBadRequest: message is not modified` — глушится.

## 7. Планировщик

Проверено (Context7, APScheduler 3.x): `add_job(..., misfire_grace_time, coalesce, max_instances, replace_existing)`, `CronTrigger(..., timezone=...)`, `job_defaults` передаются в конструктор/`configure`. Пропущенные запуски обрабатываются через `misfire_grace_time` и `coalesce`. Cron-триггер работает по «настенному» времени — в зонах с переходом на летнее время возможны пропуски/дубли (для `Europe/Moscow` перехода нет с 2014 г., но гарантии корректности мы держим в БД, а не в планировщике).

**Главный принцип: планировщик — только «тикалка», а не источник правды.** Хранилище задач — в памяти (по умолчанию). Что отправлено, а что нет, знают только флаги `reminded_*` и журнал `lesson_reminder_log`. Поэтому любые перезапуски, дубли тиков и пропуски безопасны: каждая задача идемпотентна.

```python
scheduler = AsyncIOScheduler(
    timezone=settings.timezone,
    job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 60},
)
scheduler.add_job(daily_deadlines, "cron", hour=9, minute=0, id="deadlines", replace_existing=True)
scheduler.add_job(lesson_tick, "cron", second=0, id="lessons", replace_existing=True)   # каждую минуту в :00
scheduler.add_job(backup_db, "cron", hour=4, minute=0, id="backup", replace_existing=True)
```

### 7.1. FR-18 — дедлайны

```
daily_deadlines():
    target = get_notify_target();  if not target: log("топик не настроен"); return
    for dl in deadlines where due_at > now:
        d = days_between(today, dl.due_at.date())
        if d <= 1 and not dl.reminded_1d:
            send(«завтра/сегодня»); set reminded_1d = reminded_3d = true   # «за 3 дня» уже неактуально
        elif d <= 3 and not dl.reminded_3d:
            send(«через d дня»);    set reminded_3d = true
        # ошибка send → log, флаг не ставим → повтор на следующем запуске
```

- При старте: если `now_local.time() >= deadline_check_time` → вызвать `daily_deadlines()` сразу (догоняющая проверка).
- Условие `d <= 3` вместо `d == 3` — предложение ADR-008 (защита от простоя). Если заказчик против — меняется одна строка.
- Флаг ставится **после** успешной отправки, в отдельной транзакции на каждый дедлайн.

### 7.2. FR-19 — пары

```
lesson_tick():
    now = clock.now()
    for lesson in lessons where weekday == now.isoweekday():
        start = combine(today, lesson.start_time)
        if 0 < (start - now) <= remind_minutes and not log.exists(lesson.id, today):
            if log.try_insert(lesson.id, today):     # UNIQUE — «захват» напоминания
                ok = send(…)
                if not ok: log.delete(lesson.id, today)   # дать шанс следующему тику
```

- Порядок «захватить запись → отправить → при ошибке освободить» исключает дубли при любых гонках. ADR-009.
- Тик в `second=0` каждую минуту + условие «≤ 15 минут» дают точность ±1 минута.
- Пара, добавленная за 10 минут до начала, получит напоминание на ближайшем тике.

### 7.3. FR-20 — топик

- Команда в группе: `/set_topic@deadline_tyan_bot` (см. ADR-012 про режим приватности).
- `message.message_thread_id` + `message.is_topic_message` → если это сообщение в топике, сохраняем `thread_id`; иначе — только `chat_id`.
- После сохранения бот сразу шлёт пробное сообщение в цель. Ошибка (`TelegramForbiddenError` / `TelegramBadRequest`) → сообщение админу в личку + лог.
- Отправка уведомлений: `bot.send_message(chat_id, text, message_thread_id=thread_id or None)`.

## 8. Логирование и ошибки

- `logging` с `RotatingFileHandler` (`logs/bot.log`, 5 × 5 МБ) + вывод в stdout (попадёт в journald).
- Глобальный `@dp.errors()` — логирует исключение с id апдейта и отвечает пользователю нейтральным «Что-то пошло не так, попробуй ещё раз».
- События, которые пишутся всегда: старт/стоп, каждая отправка напоминания (успех/ошибка), каждое изменение данных админом (кто, что, id).

## 9. Тестирование

Проверено (Context7, aiogram «Testing»): `Dispatcher.feed_raw_update(bot=Bot("42:TEST"), update={...}, **deps)` прогоняет апдейт через фильтры, роутеры, middleware и DI **без сети**; зависимости передаются именованными аргументами.

| Уровень | Что | Как |
|---|---|---|
| Юнит | A1–A4, валидаторы, правило флагов FR-18, окно FR-19, разбиение недели > 4096 | чистый pytest, подмена `clock` |
| Репозитории | FK/UNIQUE/CHECK, RESTRICT, CASCADE | SQLite in-memory/tmp + миграции |
| Роутинг | права (подменённый callback), FSM-переходы, «нажми кнопку» | `feed_raw_update`, мок отправки |
| Планировщик | рестарт не дублирует, ошибка отправки не ставит флаг | вызов job-функций с подменённым временем и фейковым sender |
| Ручной | весь сценарий в тестовой группе | чек-лист в [04-development-plan.md](04-development-plan.md#чек-лист-приёмки) |

## Источники

- aiogram docs (Context7 `/websites/aiogram_dev_en`): CallbackData, AiohttpSession proxy, Middlewares, FSM Storages, Scenes, Testing, sendMessage.
- PyPI: aiogram 3.31.0, `requires_python >=3.10,<3.15`; APScheduler 3.11.3 (стабильная), 4.0.0a6 (альфа).
- APScheduler 3.x (Context7 `/websites/apscheduler_readthedocs_io_en_3_x`): add_job, CronTrigger, missed jobs & coalescing, DST.
- SQLAlchemy 2.0 (Context7 `/websites/sqlalchemy_en_20`): SQLite foreign key support, aiosqlite.
- Alembic (Context7 `/websites/alembic_sqlalchemy_en`): async template, batch mode.
- pydantic-settings (Context7 `/pydantic/pydantic-settings`): dotenv support.
- icalendar (Context7 `/websites/icalendar_readthedocs_io_en_stable`): RRULE, VALARM.
- aiogram-dialog (Context7 `/tishka17/aiogram_dialog`): ScrollingGroup + Select.
- Telegram: [Bot API](https://core.telegram.org/bots/api), [Bot Features — Privacy mode](https://core.telegram.org/bots/features#privacy-mode), [Changelog](https://core.telegram.org/bots/api-changelog).
