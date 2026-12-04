# Telegram-бот (отдельный процесс)

Общается с sync-сервисом по `ADMIN_API_TOKEN`.  
Может **запускаться без сервера**: опрашивает API в фоне и подключается, когда сервис появится.

## Запуск

```bash
cd /home/fscoshaty/shooting-bot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# заполните .env: TELEGRAM_BOT_TOKEN, SERVER_URL, ADMIN_API_TOKEN
python run.py
```

`ADMIN_API_TOKEN` должен совпадать с токеном в `shooting_assistant/server/.env`.

Список подтверждающих и кворум задаются **на сервере** (`APPROVERS`, `REQUIRED_APPROVALS`).  
Бот читает их из `/v1/admin/policy` и шлёт сообщения только туда.

Чтобы бот мог писать в личку — каждый подтверждающий должен хотя бы раз нажать `/start` у бота.
