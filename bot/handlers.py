from __future__ import annotations

import logging
from typing import Any

from bot.server_api import ServerAPI
from bot.telegram import (
    TelegramClient,
    access_keyboard,
    device_keyboard,
    revoke_confirm_keyboard,
)

log = logging.getLogger("handlers")


def _quorum_hint(policy: dict[str, Any]) -> str:
    need = policy.get("required_approvals", 1)
    total = policy.get("approver_count") or len(policy.get("approver_telegram_ids") or [])
    return f"Нужно подтверждений: <b>{need}</b> из {total}"


def format_and_send(
    tg: TelegramClient,
    api: ServerAPI,
    kind: str,
    payload: dict[str, Any],
    policy: dict[str, Any],
) -> bool:
    chats = policy.get("notify_chat_ids") or policy.get("approver_telegram_ids") or []
    if not chats:
        log.error("нет chat id для уведомлений — проверьте APPROVER_TELEGRAM_IDS на сервере")
        return False

    hint = _quorum_hint(policy)

    if kind == "access_request":
        text = (
            "🆕 <b>Новая заявка на онлайн-доступ</b>\n"
            f"Код: <code>{payload.get('request_code')}</code>\n"
            f"Устройство: <code>{str(payload.get('device_id', ''))[:12]}…</code>\n"
            f"Метка: {payload.get('device_label') or '—'}\n"
            f"ID: {payload.get('request_id')}\n"
            f"{hint}"
        )
        return tg.broadcast(chats, text, access_keyboard(int(payload["request_id"])))

    if kind == "device_auth":
        known = payload.get("known_devices") or []
        known_list = "\n".join(
            f"• {d.get('device_label') or 'без метки'} "
            f"(<code>{str(d.get('device_id', ''))[:8]}…</code>)"
            for d in known
        ) or "—"
        text = (
            "<b>📱 Вход с нового устройства</b>\n"
            f"Ключ …{payload.get('key_hint')}\n"
            f"Новый ПК: {payload.get('device_label') or '—'} "
            f"(<code>{str(payload.get('device_id', ''))[:12]}…</code>)\n"
            f"Уже авторизованы:\n{known_list}\n\n"
            f"{hint}\n"
            "Разрешить синхронизацию на этом устройстве?"
        )
        return tg.broadcast(chats, text, device_keyboard(int(payload["auth_id"])))

    if kind == "first_device":
        text = (
            "<b>🔑 Первое устройство активировано</b>\n"
            f"{payload.get('teacher_name') or 'Ключ'}\n"
            f"Ключ …{payload.get('key_hint')}\n"
            f"ПК: {payload.get('device_label') or '—'} "
            f"(<code>{str(payload.get('device_id', ''))[:12]}…</code>)"
        )
        return tg.broadcast(chats, text)

    if kind == "extra_device":
        who = payload.get("teacher_name") or "преподаватель"
        text = (
            "💻 <b>Ещё один компьютер препода</b>\n"
            f"{who}\n"
            f"Ключ …{payload.get('key_hint')}\n"
            f"ПК: {payload.get('device_label') or '—'}\n"
            f"Устройств: {payload.get('devices_count')}/{payload.get('max_devices')}\n"
            "Все они в одном кабинете этого препода."
        )
        return tg.broadcast(chats, text)

    if kind == "device_limit":
        text = (
            "<b>⛔ Лимит устройств</b>\n"
            f"Ключ …{payload.get('key_hint')}\n"
            f"Попытка: {payload.get('device_label') or '—'} "
            f"(<code>{str(payload.get('device_id', ''))[:12]}…</code>)\n"
            f"Уже: {payload.get('count')}/{payload.get('max')}"
        )
        return tg.broadcast(chats, text)

    if kind == "sync":
        devices = payload.get("devices") or []
        device_list = "\n".join(
            f"• {d.get('device_label') or 'без метки'} "
            f"(<code>{str(d.get('device_id', ''))[:8]}…</code>)"
            f"{' ← сейчас' if d.get('device_id') == payload.get('device_id') else ''}"
            for d in devices
        )
        text = (
            "🔄 <b>Синхронизация</b>\n"
            f"Ключ …{payload.get('key_hint')}\n"
            f"Ревизия: {payload.get('revision')}\n"
            f"Устройство: <code>{str(payload.get('device_id', ''))[:12]}…</code>\n"
            f"Активные устройства:\n{device_list}"
        )
        return tg.broadcast(chats, text)

    if kind == "teacher_request":
        teacher_id = int(payload.get("teacher_id") or 0)
        groups = ", ".join(payload.get("groups") or []) or "—"
        text = (
            "👨‍🏫 <b>Новый препод на кворум</b>\n"
            f"{payload.get('full_name')}\n"
            f"Логин: <code>{payload.get('login')}</code>\n"
            f"Взводы: {groups}\n"
            f"{hint}"
        )
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Принять", "callback_data": f"tvote:a:{teacher_id}"},
                    {"text": "❌ Отклонить", "callback_data": f"tvote:r:{teacher_id}"},
                ]
            ]
        }
        return tg.broadcast(chats, text, keyboard)

    if kind == "teacher_renamed":
        text = (
            "✏️ <b>Препода переименовали</b>\n"
            f"Было: {payload.get('old_name') or '—'}\n"
            f"Стало: <b>{payload.get('new_name') or '—'}</b>\n"
            f"Логин: <code>{payload.get('login') or '—'}</code>"
        )
        return tg.broadcast(chats, text)

    if kind == "teacher_remove":
        teacher_id = int(payload.get("teacher_id") or 0)
        text = (
            "🗑 <b>Удалить препода из списка — кворум</b>\n"
            f"{payload.get('full_name')}\n"
            f"Логин: <code>{payload.get('login')}</code>\n"
            "После кворума его не будет в списке, ключ отзовут.\n"
            "Один отказ отменяет удаление. Блокировка — отдельно, одним админом.\n"
            f"{hint}"
        )
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Убрать", "callback_data": f"trvote:a:{teacher_id}"},
                    {"text": "❌ Оставить", "callback_data": f"trvote:r:{teacher_id}"},
                ]
            ]
        }
        return tg.broadcast(chats, text, keyboard)

    if kind == "student_change":
        change_id = int(payload.get("change_id") or 0)
        action = payload.get("action")
        if action == "delete":
            what = f"Удалить ученика <b>{payload.get('student_name')}</b>"
        else:
            what = (
                f"Переименовать <b>{payload.get('student_name')}</b>\n"
                f"в <b>{payload.get('new_name')}</b>"
            )
        text = (
            "👥 <b>Изменение ученика — кворум</b>\n"
            f"Препод: {payload.get('teacher_name') or '—'}\n"
            f"Взвод: {payload.get('group_name') or '—'}\n"
            f"{what}\n"
            f"{hint}"
        )
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Принять", "callback_data": f"svote:a:{change_id}"},
                    {"text": "❌ Отклонить", "callback_data": f"svote:r:{change_id}"},
                ]
            ]
        }
        return tg.broadcast(chats, text, keyboard)

    if kind == "sync_proposal":
        proposal_id = int(payload.get("proposal_id") or 0)
        groups = ", ".join(payload.get("groups") or []) or "—"
        text = (
            "🔄 <b>Синхронизация ждёт решения</b>\n"
            f"Препод: {payload.get('teacher_name') or '—'}\n"
            f"Ключ …{payload.get('key_hint')}\n"
            f"ПК: {payload.get('device_label') or '—'}\n"
            f"Взводы в заявке: {groups}\n"
            f"{hint}\n"
            "Один отказ отменяет заявку."
        )
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Принять", "callback_data": f"cab:sok:{proposal_id}"},
                    {"text": "❌ Отклонить", "callback_data": f"cab:sno:{proposal_id}"},
                ]
            ]
        }
        return tg.broadcast(chats, text, keyboard)

    if kind == "sync_accepted":
        text = (
            "✅ <b>Изменения синхронизированы</b>\n"
            f"Ревизия: {payload.get('revision')}\n"
            f"Взводы: {', '.join(payload.get('groups') or []) or '—'}\n"
            f"Лицензия: {payload.get('license_id')}"
        )
        return tg.broadcast(chats, text)

    if kind == "license_revoked":
        text = (
            "<b>🚫 Ключ отозван</b>\n"
            f"Ключ …{payload.get('key_hint')}\n"
            f"ID: <code>{payload.get('license_id')}</code>\n"
            f"Устройств было: {payload.get('devices_count', '—')}\n"
            "Синхронизация по этому ключу больше невозможна."
        )
        return tg.broadcast(chats, text)

    return tg.broadcast(chats, f"<b>Событие</b> <code>{kind}</code>\n<pre>{payload}</pre>")


def handle_callback(
    tg: TelegramClient, api: ServerAPI, callback: dict, policy: dict[str, Any]
) -> None:
    data = callback.get("data") or ""
    cq_id = callback.get("id")
    from_user = callback.get("from") or {}
    user_id = int(from_user.get("id") or 0)
    uname = str(from_user.get("username") or "").lower()
    approvers = set(policy.get("approver_telegram_ids") or [])
    allowed_names = {n.lower() for n in (policy.get("approver_usernames") or [])}

    if user_id not in approvers and uname not in allowed_names:
        tg.answer_callback(cq_id, "У вас нет права подтверждать")
        return

    # если в конфиге был @username — подтянем id в БД перед голосом
    if user_id not in approvers and uname in allowed_names:
        api.claim_approver(user_id, uname, str(from_user.get("first_name") or uname))

    if data.startswith("approve:"):
        request_id = int(data.split(":", 1)[1])
        result = api.vote_access(request_id, user_id, "approve")
        _reply_access_vote(tg, cq_id, result, policy)
        return

    if data.startswith("reject:"):
        request_id = int(data.split(":", 1)[1])
        result = api.vote_access(request_id, user_id, "reject")
        _reply_access_vote(tg, cq_id, result, policy)
        return

    if data.startswith("devok:"):
        auth_id = int(data.split(":", 1)[1])
        result = api.vote_device(auth_id, user_id, "approve")
        _reply_device_vote(tg, cq_id, result, policy)
        return

    if data.startswith("devno:"):
        auth_id = int(data.split(":", 1)[1])
        result = api.vote_device(auth_id, user_id, "reject")
        _reply_device_vote(tg, cq_id, result, policy)
        return

    if data.startswith("revask:"):
        license_id = int(data.split(":", 1)[1])
        tg.answer_callback(cq_id, "Подтвердите отзыв")
        message = callback.get("message") or {}
        chat_id = int((message.get("chat") or {}).get("id") or 0)
        if chat_id:
            tg.send_to(
                chat_id,
                f"🚫 <b>Отозвать ключ #{license_id}?</b>\n"
                "Достаточно <b>одного</b> подтверждающего (кворум не нужен).\n"
                "После отзыва онлайн-синхронизация по ключу остановится.",
                reply_markup=revoke_confirm_keyboard(license_id),
            )
        return

    if data.startswith("revoke:"):
        license_id = int(data.split(":", 1)[1])
        result = api.revoke_license(license_id, user_id)
        _reply_revoke(tg, cq_id, result, policy)
        return

    if data.startswith("revno:"):
        tg.answer_callback(cq_id, "Отзыв отменён")
        return

    log.info("unknown callback: %s", data)


def _reply_access_vote(
    tg: TelegramClient, cq_id: str, result: dict[str, Any], policy: dict[str, Any]
) -> None:
    if not result.get("ok", True) and result.get("status_code") == 403:
        tg.answer_callback(cq_id, "Нет прав")
        return
    if result.get("status_code") in {404, 409}:
        tg.answer_callback(cq_id, "Уже обработано / не найдено")
        return

    chats = policy.get("notify_chat_ids") or policy.get("approver_telegram_ids") or []
    if not result.get("finalized"):
        tg.answer_callback(cq_id, result.get("message", "Голос учтён"))
        tg.broadcast(
            chats,
            f"<b>⏳ Голос по заявке</b>\n{result.get('message')}\n"
            f"За: {result.get('approve_count')}/{result.get('required_approvals')}",
        )
        return

    if result.get("status") == "approved" and result.get("access_key"):
        tg.answer_callback(cq_id, "Кворум набран — одобрено")
        tg.broadcast(
            chats,
            "<b>✅ Доступ выдан</b>\n"
            f"Код: <code>{result.get('request_code')}</code>\n"
            f"Ключ:\n<code>{result.get('access_key')}</code>\n"
            f"Голоса: {result.get('approve_count')}/{result.get('required_approvals')}",
        )
        return

    tg.answer_callback(cq_id, result.get("message", "Готово"))
    tg.broadcast(chats, f"<b>Результат заявки:</b> {result.get('status')}\n{result.get('message')}")


def _reply_device_vote(
    tg: TelegramClient, cq_id: str, result: dict[str, Any], policy: dict[str, Any]
) -> None:
    if result.get("status_code") == 403:
        tg.answer_callback(cq_id, "Нет прав")
        return
    if result.get("status_code") in {404, 409}:
        tg.answer_callback(cq_id, "Уже обработано / не найдено")
        return

    chats = policy.get("notify_chat_ids") or policy.get("approver_telegram_ids") or []
    label = result.get("device_label") or "—"
    did = str(result.get("device_id", ""))[:12]

    if not result.get("finalized"):
        tg.answer_callback(cq_id, result.get("message", "Голос учтён"))
        tg.broadcast(
            chats,
            f"<b>⏳ Голос по устройству</b> {label} (<code>{did}…</code>)\n"
            f"{result.get('message')}",
        )
        return

    tg.answer_callback(cq_id, result.get("message", "Готово"))
    mark = "✅" if result.get("status") == "approved" else "❌"
    tg.broadcast(
        chats,
        f"<b>{mark} Устройство: {result.get('status')}</b>\n"
        f"ПК: {label} (<code>{did}…</code>)\n"
        f"{result.get('message')}",
    )


def _reply_revoke(
    tg: TelegramClient, cq_id: str, result: dict[str, Any], policy: dict[str, Any]
) -> None:
    if result.get("status_code") == 403:
        tg.answer_callback(cq_id, "Нет прав")
        return
    if result.get("status_code") in {404, 409}:
        tg.answer_callback(cq_id, "Не найдено / уже отозвано")
        return

    chats = policy.get("notify_chat_ids") or policy.get("approver_telegram_ids") or []
    hint = result.get("key_hint") or "????"
    lid = result.get("license_id")
    if result.get("already_revoked"):
        tg.answer_callback(cq_id, "Уже отозван")
        tg.broadcast(chats, f"Ключ …{hint} (#{lid}) уже был отозван ранее.")
        return

    tg.answer_callback(cq_id, "Ключ отозван")
    tg.broadcast(
        chats,
        "<b>🚫 Ключ отозван одним подтверждающим</b>\n"
        f"Ключ …{hint}\n"
        f"ID: <code>{lid}</code>\n"
        f"Устройств: {result.get('devices_count', '—')}\n"
        f"{result.get('message') or ''}",
    )
