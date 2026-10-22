# 05. Инфраструктура и эксплуатация

## Что нужно, чтобы всё работало

| Что | Где взять | Кто | Стоимость |
|---|---|---|---|
| Боевой бот `@deadline_tyan_bot` | @BotFather | староста/команда | бесплатно |
| Тестовый бот (второй токен) | @BotFather | разработчик | бесплатно |
| Тестовая группа-форум | Telegram | разработчик | бесплатно |
| VPS за границей (NL/DE/KZ) | любой хостер | команда | ~300–600 ₽/мес ($3–6) |
| Приватный репозиторий | GitHub/GitLab (позже; сейчас — локальный git) | разработчик | бесплатно |
| `telegram_id` двух админов | @userinfobot или лог бота | староста | — |
| Прокси для dev (только РФ) | свой | разработчик | — |

Домен, HTTPS, Docker, PostgreSQL, Redis — **не нужны**.

## Сервер

**Минимум:** 1 vCPU, 512 МБ–1 ГБ RAM, 10 ГБ диска, Ubuntu 24.04 LTS. Нагрузка — единицы запросов в минуту.

### Первичная настройка

```bash
# от root, один раз
adduser --disabled-password bot
apt update && apt install -y python3.12 python3.12-venv git sqlite3 ufw
ufw allow OpenSSH && ufw enable
timedatectl set-ntp true          # точное время — условие ±1 минуты для FR-19
```

- Вход только по SSH-ключу (`PasswordAuthentication no` в `sshd_config`).
- Бот работает от пользователя `bot`, не от root.
- Часовой пояс сервера не важен: бот работает в TZ из `.env`.

### Размещение

```
/home/bot/deadline-tyan/      # git clone
  .venv/
  .env                         # prod, права 600
  data/bot.db
  data/backups/
  logs/
```

### Установка/обновление

```bash
cd ~/deadline-tyan
git pull
.venv/bin/pip install -r requirements.txt     # или: uv sync --frozen
.venv/bin/alembic upgrade head
sudo systemctl restart deadline-tyan
```

### systemd

`deploy/deadline-tyan.service`:

```ini
[Unit]
Description=Deadline-Tyan Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=bot
WorkingDirectory=/home/bot/deadline-tyan
EnvironmentFile=/home/bot/deadline-tyan/.env
ExecStart=/home/bot/deadline-tyan/.venv/bin/python -m bot
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo cp deploy/deadline-tyan.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now deadline-tyan
journalctl -u deadline-tyan -f         # живые логи
```

`Restart=always` закрывает требование «при падении бот автоматически перезапускается». Отсутствие дублей после рестарта обеспечивают флаги в БД, а не systemd.

## Переменные окружения

`.env.example`:

```dotenv
BOT_TOKEN=123456:ABC...
MODE=prod                     # dev | prod
PROXY_URL=                    # только для dev: socks5://user:pass@host:port

DB_PATH=data/bot.db
TIMEZONE=Europe/Moscow
DEADLINE_CHECK_TIME=09:00
LESSON_REMIND_MINUTES=15
URGENCY_HIGH_DAYS=1
URGENCY_MEDIUM_DAYS=7

INITIAL_ADMIN_IDS=[111111111,222222222]
LOG_DIR=logs
```

`.env` — в `.gitignore`, права `chmod 600`. Токен не пересылается в чатах; если утёк — `/revoke` в @BotFather.

## Бэкапы

Требование — раз в сутки. Копия на том же диске не спасает от потери сервера, поэтому два уровня:

1. **Локально:** в 04:00 задача планировщика (или cron) делает онлайн-копию:
   ```bash
   sqlite3 data/bot.db ".backup 'data/backups/bot-$(date +%F).db'"
   find data/backups -name 'bot-*.db' -mtime +14 -delete
   ```
   `.backup` безопасен при работающем боте (в отличие от `cp`).
2. **Вне сервера:** бот отправляет свежий файл бэкапа админу в личку (`send_document`). База — десятки килобайт, данные не секретные. Если это неприемлемо — `rclone` в облако.

**Восстановление:** остановить сервис → заменить `data/bot.db` копией → `alembic upgrade head` → запустить.

## Мониторинг

- Логи: `logs/bot.log` (ротация) + `journalctl`.
- Опционально: бесплатный healthchecks.io — минутный тик пингует URL; нет пинга 5 минут → письмо/Telegram «бот лежит».
- Опционально: при старте бот пишет админу «Я проснулась 🌸» — сразу видно незапланированные рестарты.

## Настройка Telegram

### BotFather

1. `/newbot` → имя «Дедлайн-Тян», username `deadline_tyan_bot`.
2. `/setdescription`, `/setabouttext`, `/setuserpic` — в стиле бота.
3. `/setcommands`: `start - Открыть меню`. Админскую `set_topic` в общий список не добавлять (или через `BotCommandScopeChatAdministrators`).
4. Повторить для тестового бота.

### Группа

1. Включить «Темы» (форум) в настройках группы, создать топик, например «📌 Дедлайны».
2. Добавить бота в группу.
3. **Рекомендуется сделать бота администратором** с минимальными правами (писать и закреплять сообщения). Это:
   - гарантирует получение команды `/set_topic` (боты-админы получают все сообщения, режим приватности на них не действует);
   - позволяет в будущем проверять членство через `getChatMember` (Telegram гарантирует работу метода для других пользователей, только если бот — админ) и закреплять сообщения.
4. Если бота не делать админом — команду вводить строго как `/set_topic@deadline_tyan_bot`: в режиме приватности бот получает только команды, явно адресованные ему.
5. В нужном топике админ выполняет `/set_topic@deadline_tyan_bot` → бот отвечает пробным сообщением.

### Выдача прав администратора

- При развёртывании: `INITIAL_ADMIN_IDS` в `.env` — при старте бот создаёт/повышает этих пользователей.
- Потом — напрямую в БД:
  ```bash
  sqlite3 data/bot.db "UPDATE users SET is_admin=1 WHERE telegram_id=123456789;"
  ```
  Действует сразу, без перезапуска (FR-02).

## Локальная разработка

```bash
git clone … && cd DeadlineTyan
uv sync                       # или python -m venv .venv && pip install -r requirements.txt
cp .env.example .env          # MODE=dev, тестовый токен, PROXY_URL при необходимости
alembic upgrade head
python -m bot
pytest
```

- Только тестовый бот и тестовая группа — чтобы не спамить настоящую.
- Папка `venv` в репозиторий не попадает (в прототипе она лежала внутри проекта, причём собранная под Windows).
- Windows: пакет `tzdata` обязателен, иначе `ZoneInfo("Europe/Moscow")` не найдётся.
