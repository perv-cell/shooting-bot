from __future__ import annotations

import logging
from typing import Any, Optional

import httpx

from bot.config import config

log = logging.getLogger("tg")


def _make_client(timeout: float) -> httpx.Client:
    """Клиент Telegram API; при блокировке — TELEGRAM_PROXY из .env."""
    kwargs: dict[str, Any] = {"timeout": timeout}
    if config.telegram_proxy:
        kwargs["proxy"] = config.telegram_proxy
    return httpx.Client(**kwargs)


class TelegramClient:
    def __init__(self) -> None:
        self.token = config.telegram_bot_token
        self.base = f"https://api.telegram.org/bot{self.token}"
        if config.telegram_proxy:
            log.info("Telegram через прокси: %s", config.telegram_proxy.split("@")[-1])

    def send_to(
        self, chat_id: int, text: str, reply_markup: Optional[dict] = None
    ) -> bool:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        with _make_client(20) as client:
            resp = client.post(f"{self.base}/sendMessage", json=payload)
            if resp.status_code >= 400:
                log.error(
                    "sendMessage chat=%s failed: %s %s",
                    chat_id,
                    resp.status_code,
                    resp.text,
                )
                return False
            return True

    def broadcast(
        self, chat_ids: list[int], text: str, reply_markup: Optional[dict] = None
    ) -> bool:
        ok_any = False
        for chat_id in chat_ids:
            if self.send_to(chat_id, text, reply_markup):
                ok_any = True
        return ok_any

    def edit_message(
        self, chat_id: int, message_id: int, text: str, reply_markup: Optional[dict] = None
    ) -> bool:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        with _make_client(20) as client:
            resp = client.post(f"{self.base}/editMessageText", json=payload)
            if resp.status_code >= 400 and "message is not modified" not in resp.text:
                log.warning("editMessage %s: %s", resp.status_code, resp.text[:200])
                return False
            return True

    def answer_callback(self, callback_id: str, text: str, alert: bool = False) -> None:
        with _make_client(15) as client:
            client.post(
                f"{self.base}/answerCallbackQuery",
                json={"callback_query_id": callback_id, "text": text, "show_alert": alert},
            )

    def get_updates(self, offset: int, timeout: int = 25) -> list[dict]:
        with _make_client(timeout + 10) as client:
            resp = client.get(
                f"{self.base}/getUpdates",
                params={
                    "offset": offset,
                    "timeout": timeout,
                    "allowed_updates": '["callback_query","message"]',
                },
            )
            resp.raise_for_status()
            return resp.json().get("result") or []

    def ping(self) -> bool:
        """Проверка доступа к api.telegram.org (getMe)."""
        try:
            with _make_client(10) as client:
                resp = client.get(f"{self.base}/getMe")
                return resp.status_code == 200
        except Exception as exc:
            log.warning("Telegram API недоступен: %s", exc)
            return False


def access_keyboard(request_id: int) -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "✅ Добавить", "callback_data": f"approve:{request_id}"},
                {"text": "❌ Исключить", "callback_data": f"reject:{request_id}"},
            ]
        ]
    }


def device_keyboard(auth_id: int) -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "✅ Разрешить устройство", "callback_data": f"devok:{auth_id}"},
                {"text": "❌ Запретить", "callback_data": f"devno:{auth_id}"},
            ]
        ]
    }


def revoke_ask_keyboard(license_id: int) -> dict:
    return {
        "inline_keyboard": [
            [{"text": "🚫 Отозвать ключ", "callback_data": f"revask:{license_id}"}]
        ]
    }


def revoke_confirm_keyboard(license_id: int) -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "⚠️ Да, отозвать", "callback_data": f"revoke:{license_id}"},
                {"text": "↩️ Отмена", "callback_data": f"revno:{license_id}"},
            ]
        ]
    }
