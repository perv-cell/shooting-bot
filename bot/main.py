from __future__ import annotations

import logging
import threading
import time
from typing import Any, Optional

import httpx

from bot.config import config
from bot.cabinet import handle_callback as cabinet_callback
from bot.cabinet import handle_text as cabinet_text
from bot.cabinet import open_home
from bot.handlers import format_and_send, handle_callback
from bot.server_api import ServerAPI
from bot.telegram import TelegramClient, revoke_ask_keyboard

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("bot")


class PolicyCache:
    def __init__(self) -> None:
        self._policy: dict[str, Any] = {}
        self._lock = threading.Lock()
        self._online = False

    def get(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._policy)

    def set(self, policy: dict[str, Any]) -> None:
        with self._lock:
            self._policy = policy
            self._online = True

    def mark_offline(self) -> None:
        with self._lock:
            self._online = False

    @property
    def online(self) -> bool:
        with self._lock:
            return self._online


def refresh_policy(api: ServerAPI, cache: PolicyCache) -> dict[str, Any]:
    policy = api.policy()
    cache.set(policy)
    return policy


def try_refresh_policy(api: ServerAPI, cache: PolicyCache) -> Optional[dict[str, Any]]:
    try:
        return refresh_policy(api, cache)
    except Exception as exc:
        cache.mark_offline()
        log.warning("Сервер недоступен (%s): %s", config.server_url, exc)
        return None


def outbox_loop(
    tg: TelegramClient, api: ServerAPI, cache: PolicyCache, stop: threading.Event
) -> None:
    was_online = cache.online
    while not stop.is_set():
        try:
            policy = refresh_policy(api, cache)
            if not was_online:
                log.info("Связь с сервером восстановлена: %s", config.server_url)
            was_online = True
            items = api.outbox()
            for item in items:
                ok = format_and_send(
                    tg, api, item["kind"], item.get("payload") or {}, policy
                )
                if ok:
                    api.ack(item["id"])
                else:
                    log.warning("не удалось отправить notify id=%s", item["id"])
                    break
        except Exception as exc:
            if was_online:
                log.warning("Потеряна связь с сервером: %s", exc)
            else:
                log.debug("outbox: сервер ещё недоступен: %s", exc)
            cache.mark_offline()
            was_online = False
        stop.wait(config.poll_interval_sec)


def telegram_loop(
    tg: TelegramClient, api: ServerAPI, cache: PolicyCache, stop: threading.Event
) -> None:
    offset = 0
    while not stop.is_set():
        try:
            updates = tg.get_updates(offset=offset, timeout=25)
            for upd in updates:
                offset = max(offset, int(upd["update_id"]) + 1)
                policy = cache.get()
                if not policy:
                    policy = try_refresh_policy(api, cache) or {}

                if "callback_query" in upd:
                    if not policy:
                        cq = upd["callback_query"]
                        tg.answer_callback(
                            cq.get("id"),
                            "Сервер синхронизации недоступен. Попробуйте позже.",
                        )
                        continue
                    if not cabinet_callback(tg, api, upd["callback_query"], policy):
                        handle_callback(tg, api, upd["callback_query"], policy)
                elif "message" in upd:
                    msg = upd["message"]
                    chat_id = int((msg.get("chat") or {}).get("id"))
                    user_id = int((msg.get("from") or {}).get("id") or 0)
                    name = (
                        (msg.get("from") or {}).get("username")
                        or (msg.get("from") or {}).get("first_name")
                        or ""
                    )
                    text = (msg.get("text") or "").strip()
                    parts = text.split(maxsplit=2)
                    cmd = parts[0].split("@")[0] if parts else ""
                    approvers = set(policy.get("approver_telegram_ids") or [])
                    if text and not text.startswith("/") and policy and cabinet_text(tg, api, user_id, chat_id, text):
                        continue

                    if cmd == "/start":
                        uname = str((msg.get("from") or {}).get("username") or "")
                        if not config.is_allowed(user_id, uname):
                            tg.send_to(
                                chat_id,
                                "Сервис для вас недоступен.",
                            )
                            continue

                        display = f"@{uname}" if uname else name or str(user_id)
                        greeting = (
                            f"<b>Добро пожаловать</b>, {display}!\n"
                            "Кабинет открывается кнопками ниже.\n"
                            "Служебное: /whoami · /register"
                        )

                        if not policy:
                            tg.send_to(
                                chat_id,
                                greeting
                                + "\n\n⚠️ Sync-сервер пока недоступен — "
                                "подключится автоматически, когда запустится.",
                            )
                            continue

                        try:
                            claim = api.claim_approver(user_id, uname, str(name))
                            if claim.get("ok", True) and claim.get("status_code") != 403:
                                policy = refresh_policy(api, cache)
                                need = policy.get("required_approvals", 1)
                                tg.send_to(chat_id, greeting + f"\nНужно голосов «да»: <b>{need}</b>")
                                open_home(tg, chat_id, display)
                            else:
                                tg.send_to(
                                    chat_id,
                                    greeting
                                    + "\n\nНе удалось активировать доступ на сервере — "
                                    "проверьте APPROVERS в server/.env.",
                                )
                        except Exception:
                            tg.send_to(
                                chat_id,
                                greeting
                                + "\n\n⚠️ Сейчас нет связи с sync-сервером.",
                            )
                        continue

                    if not policy and cmd in {
                        "/register",
                        "/add_approver",
                        "/whoami",
                        "/keys",
                    }:
                        tg.send_to(
                            chat_id,
                            "<b>Бот запущен</b>, но sync-сервер сейчас недоступен.\n"
                            f"<code>{config.server_url}</code>\n"
                            "Запустите сервер — бот подключится сам.\n"
                            f"Ваш id: <code>{user_id}</code>",
                        )
                        continue
                    elif cmd == "/whoami":
                        uname = str((msg.get("from") or {}).get("username") or "")
                        allowed = config.is_allowed(user_id, uname)
                        role = "подтверждающий" if allowed else "доступ закрыт"
                        tg.send_to(
                            chat_id,
                            f"Ваш Telegram id: <code>{user_id}</code>\n"
                            f"username: <code>@{uname or 'нет'}</code>\n"
                            f"Статус: {role}",
                        )
                    elif cmd == "/register":
                        if len(parts) < 2:
                            tg.send_to(chat_id, "Формат: <code>/register КОД</code>")
                        else:
                            result = api.register_approver(user_id, parts[1], str(name))
                            if (
                                not result.get("ok", True)
                                or result.get("status_code") == 403
                            ):
                                tg.send_to(chat_id, "Неверный код регистрации.")
                            else:
                                refresh_policy(api, cache)
                                tg.send_to(
                                    chat_id,
                                    f"<b>Готово</b>\n{result.get('message')}\n"
                                    f"id: <code>{user_id}</code>\n"
                                    "Теперь вам будут приходить заявки на подтверждение.",
                                )
                    elif cmd == "/add_approver":
                        if user_id not in approvers:
                            tg.send_to(chat_id, "Только для подтверждающих.")
                        elif len(parts) < 2 or not parts[1].isdigit():
                            tg.send_to(
                                chat_id,
                                "Формат: <code>/add_approver 123456789</code>\n"
                                "Человек узнаёт id командой /whoami у бота.",
                            )
                        else:
                            result = api.add_approver(int(parts[1]), user_id)
                            if result.get("status_code") == 403:
                                tg.send_to(chat_id, "Нет прав.")
                            else:
                                refresh_policy(api, cache)
                                tg.send_to(
                                    chat_id,
                                    f"Добавлен: <code>{parts[1]}</code>\n"
                                    f"Всего: {len(result.get('approver_telegram_ids') or [])}",
                                )
                    elif cmd == "/keys":
                        if user_id not in approvers:
                            tg.send_to(chat_id, "Только для подтверждающих.")
                            continue
                        try:
                            data = api.list_licenses("active")
                        except Exception as exc:
                            tg.send_to(chat_id, f"Не удалось получить список ключей:\n{exc}")
                            continue
                        items = data.get("items") or []
                        if not items:
                            tg.send_to(chat_id, "Активных ключей нет.")
                            continue
                        tg.send_to(
                            chat_id,
                            "<b>Активные ключи</b>\n"
                            "Выдача — по кворуму, <b>отзыв — одним</b> подтверждающим.",
                        )
                        for item in items:
                            lid = int(item.get("license_id") or 0)
                            text = (
                                f"🔑 …{item.get('key_hint') or '????'}\n"
                                f"ID: <code>{lid}</code>\n"
                                f"Устройств: {item.get('devices_count', 0)}\n"
                                f"Создан: {item.get('created_at') or '—'}"
                            )
                            tg.send_to(chat_id, text, reply_markup=revoke_ask_keyboard(lid))
        except (httpx.ConnectError, httpx.TimeoutException, OSError) as exc:
            log.warning("Нет связи с Telegram API, повтор через 5с: %s", exc)
            time.sleep(5)
        except Exception:
            log.exception("telegram poll error")
            time.sleep(3)


def main() -> None:
    if not config.telegram_bot_token:
        raise SystemExit("Заполните TELEGRAM_BOT_TOKEN в .env")
    if not config.admin_api_token:
        raise SystemExit("Заполните ADMIN_API_TOKEN в .env")

    tg = TelegramClient()
    api = ServerAPI()
    cache = PolicyCache()

    if not tg.ping():
        log.warning(
            "api.telegram.org недоступен с этой сети. "
            "Добавьте в .env прокси, например: "
            "TELEGRAM_PROXY=socks5://127.0.0.1:1080"
        )

    policy = try_refresh_policy(api, cache)
    if policy:
        log.info(
            "Сервер доступен: %s · approvers=%s · required=%s · setup_needed=%s",
            config.server_url,
            policy.get("approver_telegram_ids"),
            policy.get("required_approvals"),
            policy.get("setup_needed"),
        )
    else:
        log.warning(
            "Сервер пока недоступен (%s). Бот запущен и будет подключаться сам.",
            config.server_url,
        )

    stop = threading.Event()
    t1 = threading.Thread(target=outbox_loop, args=(tg, api, cache, stop), daemon=True)
    t2 = threading.Thread(target=telegram_loop, args=(tg, api, cache, stop), daemon=True)
    t1.start()
    t2.start()

    log.info("Бот запущен. SERVER=%s", config.server_url)

    if policy:
        chats = policy.get("notify_chat_ids") or policy.get("approver_telegram_ids") or []
        if chats:
            tg.broadcast(
                chats,
                "<b>Бот запущен</b>\n"
                f"Подтверждающие: {policy.get('approver_telegram_ids')}\n"
                f"Кворум: {policy.get('required_approvals')}",
            )
        elif policy.get("setup_needed"):
            log.warning(
                "Подтверждающих ещё нет. Напишите боту в Telegram: /register <ADMIN_SETUP_CODE>"
            )

    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        stop.set()
        log.info("Остановка…")


if __name__ == "__main__":
    main()
