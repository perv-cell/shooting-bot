"""Личный кабинет подтверждающего: кнопки, без slash-настроек."""

from __future__ import annotations

from typing import Any

from bot.server_api import ServerAPI
from bot.telegram import TelegramClient

_wizard: dict[int, dict[str, Any]] = {}


def home_keyboard() -> dict:
    return {
        "inline_keyboard": [
            [{"text": "👨‍🏫 Преподы", "callback_data": "cab:teachers"}],
            [{"text": "🤝 Общие группы", "callback_data": "cab:staff"}],
            [{"text": "➕ Добавить препода", "callback_data": "cab:add"}],
            [{"text": "🔄 Синхронизации", "callback_data": "cab:sync"}],
            [{"text": "🔑 Ключи", "callback_data": "cab:keys"}],
            [{"text": "🔃 Обновить", "callback_data": "cab:home"}],
        ]
    }


def home_text(name: str) -> str:
    who = name or "админ"
    return (
        f"🏠 <b>Кабинет</b> · {who}\n\n"
        "Выдача и удаление препода — кворум. Удалённый пропадает из списка.\n"
        "Правки учеников и синхронизация состава — тоже кворум.\n"
        "Блокировка, отзыв ключа и откат — одним подтверждающим.\n"
        "У каждого препода свой ключ и несколько компьютеров.\n"
        "Общая группа даёт преподам видеть взводы друг друга."
    )


def open_home(tg: TelegramClient, chat_id: int, name: str) -> None:
    tg.send_to(chat_id, home_text(name), home_keyboard())


def _show(tg: TelegramClient, chat_id: int, message_id: int | None, text: str, keyboard: dict) -> None:
    if message_id:
        if tg.edit_message(chat_id, message_id, text, keyboard):
            return
    tg.send_to(chat_id, text, keyboard)


def _back() -> list[dict]:
    return [{"text": "🏠 В кабинет", "callback_data": "cab:home"}]


def _find_teacher(api: ServerAPI, teacher_id: int) -> dict | None:
    data = api.list_teachers()
    return next((t for t in (data.get("items") or []) if int(t["teacher_id"]) == teacher_id), None)


_STATUS = {
    "active": "✅ активен",
    "pending": "🕐 ждёт кворум",
    "blocked": "🚫 заблокирован",
}


def render_teachers(api: ServerAPI) -> tuple[str, dict]:
    data = api.list_teachers()
    items = data.get("items") or []
    if not items:
        text = "👨‍🏫 <b>Преподы</b>\nПока никого нет."
        return text, {"inline_keyboard": [_back()]}
    lines = ["👨‍🏫 <b>Преподы</b>"]
    rows = []
    for item in items[:20]:
        groups = ", ".join(item.get("groups") or []) or "взводы не заданы"
        status = _STATUS.get(str(item.get("status") or ""), item.get("status"))
        lines.append(
            f"\n<b>{item.get('full_name')}</b> · {status}\n"
            f"👥 {groups}"
        )
        tid = int(item["teacher_id"])
        rows.append([{"text": f"👨‍🏫 {item.get('full_name') or tid}", "callback_data": f"cab:t:{tid}"}])
    rows.append(_back())
    return "\n".join(lines), {"inline_keyboard": rows}


def render_teacher(api: ServerAPI, teacher_id: int, user_id: int = 0) -> tuple[str, dict]:
    item = _find_teacher(api, teacher_id)
    if not item:
        return "Препод не найден.", {"inline_keyboard": [_back(), [{"text": "📋 К списку", "callback_data": "cab:teachers"}]]}
    groups = ", ".join(item.get("groups") or []) or "—"
    raw = str(item.get("access_key") or "")
    if raw:
        key_line = f"🔑 Ключ:\n<code>{raw}</code>"
    elif item.get("status") == "active":
        key_line = (
            "🔑 Ключ не сохранён. Нажмите «Выдать новый ключ» — "
            "препода и взводы удалять не нужно."
        )
    else:
        key_line = f"🔑 Ключ …{item.get('key_hint') or 'ещё нет'}"
    status = _STATUS.get(str(item.get("status") or ""), item.get("status"))
    count = item.get("devices_count", 0)
    text = (
        f"👨‍🏫 <b>{item.get('full_name')}</b>\n"
        f"🪪 Логин: <code>{item.get('login')}</code>\n"
        f"📌 Статус: {status}\n"
        f"👥 Взводы: {groups}\n"
        f"🤝 Общие группы: {', '.join(item.get('staff_groups') or []) or '—'}\n"
        f"{key_line}\n"
        f"💻 Компьютеров: {count}/{item.get('max_devices') or 5}"
    )
    if item.get("removal_pending"):
        text += "\n🕐 <b>Удаление ждёт кворум.</b> Пока его нет, кабинет работает."
    rows = [
        [{"text": "👀 Состав", "callback_data": f"cab:rost:{teacher_id}"}],
        [{"text": "✏️ Переименовать", "callback_data": f"cab:rnask:{teacher_id}"}],
        [{"text": "➕ Добавить взвод", "callback_data": f"cab:gadd:{teacher_id}"}],
        [{"text": f"💻 Устройства ({count})", "callback_data": f"cab:devs:{teacher_id}"}],
    ]
    if item.get("status") == "active":
        label = "🆕 Выдать новый ключ" if not raw else "🔑 Заменить ключ"
        rows.append([{"text": label, "callback_data": f"cab:reask:{teacher_id}"}])
    if item.get("status") == "active":
        rows.append([{"text": "🚫 Заблокировать", "callback_data": f"cab:blk:{teacher_id}"}])
    if not item.get("removal_pending"):
        rows.append([{"text": "🗑 Убрать препода", "callback_data": f"cab:rmask:{teacher_id}"}])
    rows.extend([
        [{"text": "📋 К списку", "callback_data": "cab:teachers"}],
        _back(),
    ])
    for group in item.get("groups") or []:
        rows.insert(1, [{"text": f"➖ Убрать «{group}»", "callback_data": f"cab:gdel:{teacher_id}:{group[:20]}"}])
    return text, {"inline_keyboard": rows}


def render_roster(api: ServerAPI, teacher_id: int) -> tuple[str, dict]:
    item = _find_teacher(api, teacher_id) or {}
    data = api.teacher_roster(teacher_id)
    groups = data.get("groups") or []
    lines = [f"👀 <b>Состав</b> · {item.get('full_name') or 'препод'}"]
    rows: list[list[dict]] = []
    if not groups:
        lines.append("\nВ снимке пока нет взводов. Сначала примите синхронизацию этого препода.")
    for group in groups[:20]:
        count = len(group.get("students") or [])
        mark = "🤝" if group.get("shared") else "👥"
        lines.append(f"\n{mark} {group.get('name')} · {count}")
        rows.append(
            [{
                "text": f"{mark} {group.get('name')} ({count})",
                "callback_data": f"cab:pl:{teacher_id}:{int(group['id'])}",
            }]
        )
    rows.append([{"text": "◀️ Назад", "callback_data": f"cab:t:{teacher_id}"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def _roster_group(api: ServerAPI, teacher_id: int, group_id: int) -> dict | None:
    data = api.teacher_roster(teacher_id)
    for group in data.get("groups") or []:
        if int(group.get("id") or 0) == int(group_id):
            return group
    return None


def render_platoon(api: ServerAPI, teacher_id: int, group_id: int) -> tuple[str, dict]:
    group = _roster_group(api, teacher_id, group_id)
    if not group:
        return "Взвод не найден.", {"inline_keyboard": [[{"text": "◀️ К составу", "callback_data": f"cab:rost:{teacher_id}"}]]}
    students = group.get("students") or []
    lines = [f"👥 <b>{group.get('name')}</b>", f"Учеников: {len(students)}"]
    rows: list[list[dict]] = []
    for student in students[:30]:
        rows.append(
            [{
                "text": str(student.get("full_name") or "без имени")[:40],
                "callback_data": f"cab:stu:{teacher_id}:{int(student['id'])}",
            }]
        )
    if len(students) > 30:
        lines.append("\nПоказаны первые 30.")
    if not students:
        lines.append("\nВ этом взводе учеников нет.")
    if not group.get("shared"):
        rows.append(
            [{
                "text": "🗑 Удалить взвод",
                "callback_data": f"cab:gdrop:{teacher_id}:{int(group['id'])}",
            }]
        )
    rows.append([{"text": "◀️ К составу", "callback_data": f"cab:rost:{teacher_id}"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def _find_roster_student(api: ServerAPI, teacher_id: int, student_id: int) -> tuple[dict, dict] | None:
    data = api.teacher_roster(teacher_id)
    for group in data.get("groups") or []:
        for student in group.get("students") or []:
            if int(student.get("id") or 0) == int(student_id):
                return group, student
    return None


def render_roster_student(api: ServerAPI, teacher_id: int, student_id: int) -> tuple[str, dict]:
    found = _find_roster_student(api, teacher_id, student_id)
    if not found:
        return "Ученик не найден.", {"inline_keyboard": [[{"text": "◀️ К составу", "callback_data": f"cab:rost:{teacher_id}"}]]}
    group, student = found
    if group.get("shared"):
        text = (
            f"👤 <b>{student.get('full_name')}</b>\n"
            f"🤝 Взвод коллеги: {group.get('name')}\n"
            "Этот взвод ведёт другой препод из общей группы. Здесь его можно только смотреть."
        )
        rows = [
            [{"text": "◀️ К взводу", "callback_data": f"cab:pl:{teacher_id}:{int(group['id'])}"}],
        ]
    else:
        text = (
            f"👤 <b>{student.get('full_name')}</b>\n"
            f"👥 Взвод: {group.get('name')}\n"
            "Переименование и удаление уходят на кворум. "
            "Препод увидит их, когда примет изменения при синхронизации."
        )
        rows = [
            [{"text": "✏️ Переименовать", "callback_data": f"cab:sren:{teacher_id}:{student_id}"}],
            [{"text": "🗑 Удалить", "callback_data": f"cab:sask:{teacher_id}:{student_id}"}],
            [{"text": "◀️ К взводу", "callback_data": f"cab:pl:{teacher_id}:{int(group['id'])}"}],
        ]
    return text, {"inline_keyboard": rows}


def render_staff_groups(api: ServerAPI) -> tuple[str, dict]:
    items = (api.list_staff_groups().get("items") or [])
    lines = [
        "🤝 <b>Общие группы</b>",
        "Преподы одной группы при синхронизации видят взводы друг друга.",
    ]
    rows: list[list[dict]] = []
    if not items:
        lines.append("\nПока групп нет.")
    for group in items[:20]:
        names = ", ".join(t.get("full_name") or "" for t in group.get("teachers") or []) or "никого"
        lines.append(f"\n<b>{group.get('name')}</b>\n{names}")
        rows.append([{"text": f"🤝 {group.get('name')}", "callback_data": f"cab:sg:{int(group['id'])}"}])
    rows.append([{"text": "➕ Новая группа", "callback_data": "cab:sgnew"}])
    rows.append(_back())
    return "\n".join(lines), {"inline_keyboard": rows}


def _staff_group(api: ServerAPI, group_id: int) -> dict | None:
    for group in api.list_staff_groups().get("items") or []:
        if int(group.get("id") or 0) == int(group_id):
            return group
    return None


def render_staff_group(api: ServerAPI, group_id: int) -> tuple[str, dict]:
    group = _staff_group(api, group_id)
    if not group:
        return "Группа не найдена.", {"inline_keyboard": [[{"text": "◀️ К группам", "callback_data": "cab:staff"}]]}
    members = group.get("teachers") or []
    lines = [f"🤝 <b>{group.get('name')}</b>", "Эти преподы видят взводы друг друга."]
    rows: list[list[dict]] = []
    if not members:
        lines.append("\nПока никого.")
    for teacher in members:
        lines.append(f"\n👨‍🏫 {teacher.get('full_name')}")
        rows.append(
            [{
                "text": f"➖ {teacher.get('full_name')}",
                "callback_data": f"cab:sgr:{group_id}:{int(teacher['teacher_id'])}",
            }]
        )
    rows.append([{"text": "➕ Добавить препода", "callback_data": f"cab:sgpick:{group_id}"}])
    rows.append([{"text": "◀️ К группам", "callback_data": "cab:staff"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def render_staff_picker(api: ServerAPI, group_id: int) -> tuple[str, dict]:
    group = _staff_group(api, group_id) or {}
    member_ids = {int(t["teacher_id"]) for t in group.get("teachers") or []}
    teachers = api.list_teachers().get("items") or []
    rows: list[list[dict]] = []
    for teacher in teachers:
        teacher_id = int(teacher["teacher_id"])
        if teacher_id in member_ids or teacher.get("status") == "blocked":
            continue
        rows.append(
            [{
                "text": f"👨‍🏫 {teacher.get('full_name')}",
                "callback_data": f"cab:sgm:{group_id}:{teacher_id}",
            }]
        )
    if not rows:
        rows.append([{"text": "Нет свободных преподов", "callback_data": f"cab:sg:{group_id}"}])
    rows.append([{"text": "◀️ Назад", "callback_data": f"cab:sg:{group_id}"}])
    return f"➕ Кого добавить в <b>{group.get('name') or 'группу'}</b>?", {"inline_keyboard": rows}


def render_devices(api: ServerAPI, teacher_id: int) -> tuple[str, dict]:
    item = _find_teacher(api, teacher_id)
    if not item:
        return "Препод не найден.", {"inline_keyboard": [_back()]}
    devices = item.get("devices") or []
    lines = [
        f"💻 <b>Устройства</b>\n{item.get('full_name')}",
        "Нажмите компьютер, чтобы отвязать его от ключа.",
    ]
    rows: list[list[dict]] = []
    if not devices:
        lines.append("\nПока ни одного компьютера.")
    for dev in devices:
        label = (dev.get("device_label") or "Компьютер")[:40]
        lines.append(f"\n• {label}")
        rows.append(
            [{"text": f"💻 {label}", "callback_data": f"cab:dask:{teacher_id}:{int(dev['id'])}"}]
        )
    rows.append([{"text": "◀️ Назад", "callback_data": f"cab:t:{teacher_id}"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def render_device_ask(api: ServerAPI, teacher_id: int, device_row_id: int) -> tuple[str, dict]:
    item = _find_teacher(api, teacher_id) or {}
    dev = next((d for d in (item.get("devices") or []) if int(d["id"]) == device_row_id), None)
    label = (dev or {}).get("device_label") or "этот компьютер"
    text = (
        f"🚫 Отвязать <b>{label}</b>?\n"
        "Этот компьютер выйдет из кабинета. Остальные компьютеры преподавателя останутся."
    )
    rows = [
        [{"text": "🚫 Отвязать", "callback_data": f"cab:dun:{device_row_id}"}],
        [{"text": "◀️ Назад", "callback_data": f"cab:devs:{teacher_id}"}],
    ]
    return text, {"inline_keyboard": rows}


def render_sync(api: ServerAPI) -> tuple[str, dict]:
    proposals = (api.list_proposals().get("items") or [])
    history = (api.list_sync_history().get("items") or [])
    lines = ["🔄 <b>Синхронизации</b>"]
    rows: list[list[dict]] = []
    if not proposals:
        lines.append("\nНет заявок на подтверждение.")
    for item in proposals[:10]:
        pid = int(item["proposal_id"])
        groups = ", ".join(item.get("groups") or []) or "взводы не приехали"
        lines.append(
            f"\n#{pid} {item.get('teacher_name') or 'ключ'} …{item.get('key_hint')}\n"
            f"💻 {item.get('device_label') or 'ПК'} · база rev {item.get('base_revision')}\n"
            f"👥 {groups}"
        )
        rows.append(
            [
                {"text": f"✅ Принять #{pid}", "callback_data": f"cab:sok:{pid}"},
                {"text": "❌ Отклонить", "callback_data": f"cab:sno:{pid}"},
            ]
        )
    if history:
        lines.append("\n⏪ <b>Можно откатить</b>")
    for item in history[:8]:
        lid = int(item["license_id"])
        lines.append(f"\n{item.get('teacher_name')} · была rev {item.get('revision')}")
        rows.append([{"text": f"⏪ Откатить {item.get('teacher_name') or lid}", "callback_data": f"cab:rb:{lid}"}])
    rows.append(_back())
    return "\n".join(lines), {"inline_keyboard": rows}


def render_keys(api: ServerAPI) -> tuple[str, dict]:
    data = api.list_licenses("active")
    items = data.get("items") or []
    teachers = {int(t["license_id"]): t for t in (api.list_teachers().get("items") or []) if t.get("license_id")}
    lines = ["🔑 <b>Ключи</b>\nОтзыв — одним подтверждающим."]
    rows = []
    if not items:
        lines.append("\nАктивных ключей нет.")
    for item in items[:15]:
        lid = int(item["license_id"])
        teacher = teachers.get(lid)
        who = (teacher or {}).get("full_name") or "без препода"
        raw = str((teacher or {}).get("access_key") or "")
        if raw:
            lines.append(
                f"\n<code>{raw}</code>\n{who} · устройств {item.get('devices_count', 0)}"
            )
        else:
            lines.append(f"\n…{item.get('key_hint')} · {who} · устройств {item.get('devices_count', 0)}")
        rows.append([{"text": f"🚫 Отозвать …{item.get('key_hint')}", "callback_data": f"revask:{lid}"}])
    rows.append(_back())
    return "\n".join(lines), {"inline_keyboard": rows}


def handle_callback(tg: TelegramClient, api: ServerAPI, callback: dict, policy: dict) -> bool:
    data = callback.get("data") or ""
    if not (
        data.startswith("cab:")
        or data.startswith("tvote:")
        or data.startswith("trvote:")
        or data.startswith("svote:")
    ):
        return False
    user_id = int((callback.get("from") or {}).get("id") or 0)
    cq_id = callback.get("id")
    message = callback.get("message") or {}
    chat_id = int((message.get("chat") or {}).get("id") or 0)
    message_id = int(message.get("message_id") or 0)
    approvers = set(policy.get("approver_telegram_ids") or [])
    if user_id not in approvers:
        tg.answer_callback(cq_id, "Нет прав", alert=True)
        return True
    tg.answer_callback(cq_id, "Ок")

    if data == "cab:staff":
        state = _wizard.get(user_id) or {}
        if state.get("step") == "staff_name":
            _wizard.pop(user_id, None)
    if data == "cab:home":
        _wizard.pop(user_id, None)
        name = str((callback.get("from") or {}).get("first_name") or "")
        _show(tg, chat_id, message_id, home_text(name), home_keyboard())
        return True
    if data == "cab:staff":
        text, kb = render_staff_groups(api)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data == "cab:sgnew":
        _wizard[user_id] = {"step": "staff_name", "chat_id": chat_id}
        _show(
            tg,
            chat_id,
            message_id,
            "🤝 <b>Новая общая группа</b>\nНапишите название одним сообщением. Потом добавьте в неё преподов.",
            {"inline_keyboard": [[{"text": "❌ Отмена", "callback_data": "cab:staff"}]]},
        )
        return True
    if data.startswith("cab:sgpick:"):
        group_id = int(data.split(":")[2])
        text, kb = render_staff_picker(api, group_id)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:sgm:"):
        _, _, group_s, teacher_s = data.split(":", 3)
        api.add_staff_member(int(group_s), int(teacher_s), user_id)
        text, kb = render_staff_group(api, int(group_s))
        _show(tg, chat_id, message_id, f"✅ Препод добавлен в группу.\n\n{text}", kb)
        return True
    if data.startswith("cab:sgr:"):
        _, _, group_s, teacher_s = data.split(":", 3)
        api.remove_staff_member(int(group_s), int(teacher_s), user_id)
        text, kb = render_staff_group(api, int(group_s))
        _show(tg, chat_id, message_id, f"➖ Препод убран из группы.\n\n{text}", kb)
        return True
    if data.startswith("cab:sg:"):
        group_id = int(data.split(":")[2])
        text, kb = render_staff_group(api, group_id)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data == "cab:teachers":
        text, kb = render_teachers(api)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:t:"):
        state = _wizard.get(user_id) or {}
        if state.get("step") == "rename":
            _wizard.pop(user_id, None)
        text, kb = render_teacher(api, int(data.split(":")[2]), user_id)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data == "cab:add":
        _wizard[user_id] = {"step": "name", "groups": [], "chat_id": chat_id}
        _show(
            tg,
            chat_id,
            message_id,
            "➕ <b>Новый препод</b>\nНапишите ФИО одним сообщением.",
            {"inline_keyboard": [[{"text": "❌ Отмена", "callback_data": "cab:home"}]]},
        )
        return True
    if data.startswith("cab:rost:"):
        teacher_id = int(data.split(":")[2])
        text, kb = render_roster(api, teacher_id)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:pl:"):
        _, _, teacher_s, group_s = data.split(":", 3)
        text, kb = render_platoon(api, int(teacher_s), int(group_s))
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:stu:"):
        state = _wizard.get(user_id) or {}
        if state.get("step") == "student_rename":
            _wizard.pop(user_id, None)
        _, _, teacher_s, student_s = data.split(":", 3)
        text, kb = render_roster_student(api, int(teacher_s), int(student_s))
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:sren:"):
        _, _, teacher_s, student_s = data.split(":", 3)
        teacher_id = int(teacher_s)
        student_id = int(student_s)
        found = _find_roster_student(api, teacher_id, student_id)
        name = (found[1].get("full_name") if found else "") or "ученика"
        _wizard[user_id] = {
            "step": "student_rename",
            "teacher_id": teacher_id,
            "student_id": student_id,
            "chat_id": chat_id,
        }
        _show(
            tg,
            chat_id,
            message_id,
            f"✏️ <b>Новое имя</b>\nСейчас: {name}\nНапишите ФИО одним сообщением. Заявка уйдёт на кворум.",
            {"inline_keyboard": [[{"text": "◀️ Назад", "callback_data": f"cab:stu:{teacher_id}:{student_id}"}]]},
        )
        return True
    if data.startswith("cab:sask:"):
        _, _, teacher_s, student_s = data.split(":", 3)
        teacher_id = int(teacher_s)
        student_id = int(student_s)
        found = _find_roster_student(api, teacher_id, student_id)
        name = (found[1].get("full_name") if found else "") or "ученика"
        _show(
            tg,
            chat_id,
            message_id,
            f"🗑 <b>Удалить {name}?</b>\n"
            "Заявка уйдёт на кворум. Пока его нет, ученик остаётся.\n"
            "После кворума препод увидит удаление, когда примет изменения администратора.",
            {
                "inline_keyboard": [
                    [{"text": "✅ На кворум", "callback_data": f"cab:sgo:{teacher_id}:{student_id}"}],
                    [{"text": "◀️ Назад", "callback_data": f"cab:stu:{teacher_id}:{student_id}"}],
                ]
            },
        )
        return True
    if data.startswith("cab:sgo:"):
        _, _, teacher_s, student_s = data.split(":", 3)
        teacher_id = int(teacher_s)
        student_id = int(student_s)
        result = api.request_student_delete(teacher_id, student_id, user_id)
        note = result.get("message") or result.get("detail") or "Заявка отправлена"
        if result.get("finalized"):
            text, kb = render_roster(api, teacher_id)
        else:
            text, kb = render_roster_student(api, teacher_id, student_id)
        _show(tg, chat_id, message_id, f"🕐 {note}\n\n{text}", kb)
        return True
    if data.startswith("cab:rnask:"):
        teacher_id = int(data.split(":")[2])
        item = _find_teacher(api, teacher_id) or {}
        _wizard[user_id] = {"step": "rename", "teacher_id": teacher_id, "chat_id": chat_id}
        _show(
            tg,
            chat_id,
            message_id,
            f"✏️ <b>Новое ФИО</b>\n"
            f"Сейчас: {item.get('full_name') or '—'}\n"
            "Напишите новое имя одним сообщением. Всем админам придёт уведомление.",
            {"inline_keyboard": [[{"text": "◀️ Назад", "callback_data": f"cab:t:{teacher_id}"}]]},
        )
        return True
    if data.startswith("cab:gadd:"):
        teacher_id = int(data.split(":")[2])
        _wizard[user_id] = {"step": "group", "teacher_id": teacher_id, "chat_id": chat_id}
        _show(
            tg,
            chat_id,
            message_id,
            "👥 Напишите название взвода одним сообщением.",
            {"inline_keyboard": [[{"text": "◀️ Назад", "callback_data": f"cab:t:{teacher_id}"}]]},
        )
        return True
    if data.startswith("cab:gdrop:"):
        _, _, teacher_s, group_s = data.split(":", 3)
        group = _roster_group(api, int(teacher_s), int(group_s)) or {}
        name = str(group.get("name") or "").strip()
        if not name or group.get("shared"):
            tg.answer_callback(cq_id, "Этот взвод удалить нельзя", alert=True)
            return True
        result = _delete_group(api, int(teacher_s), name, user_id)
        text, kb = render_roster(api, int(teacher_s))
        note = (result or {}).get("message") or "Взвод убран."
        _show(tg, chat_id, message_id, f"➖ {note}\n\n{text}", kb)
        return True
    if data.startswith("cab:gdel:"):
        _, _, teacher_s, group = data.split(":", 3)
        # удаление по полному имени из карточки не влезает в callback — ищем по префиксу
        teacher = next(
            (t for t in (api.list_teachers().get("items") or []) if int(t["teacher_id"]) == int(teacher_s)),
            None,
        )
        full = next((g for g in (teacher or {}).get("groups") or [] if g.startswith(group)), group)
        result = _delete_group(api, int(teacher_s), full, user_id)
        text, kb = render_teacher(api, int(teacher_s), user_id)
        note = (result or {}).get("message") or "Взвод убран."
        _show(tg, chat_id, message_id, f"➖ {note}\n\n{text}", kb)
        return True
    if data.startswith("cab:rmask:"):
        teacher_id = int(data.split(":")[2])
        item = _find_teacher(api, teacher_id) or {}
        name = item.get("full_name") or "препода"
        _show(
            tg,
            chat_id,
            message_id,
            f"🗑 <b>Удалить {name} из списка?</b>\n"
            "Это кворум, не блокировка. Один админ может только заблокировать.\n"
            "Пока кворума нет, препод остаётся в списке.\n"
            "Когда кворум соберётся, запись исчезнет, ключ отзовут.",
            {
                "inline_keyboard": [
                    [{"text": "✅ На кворум", "callback_data": f"cab:rmgo:{teacher_id}"}],
                    [{"text": "◀️ Назад", "callback_data": f"cab:t:{teacher_id}"}],
                ]
            },
        )
        return True
    if data.startswith("cab:rmgo:"):
        teacher_id = int(data.split(":")[2])
        result = api.request_teacher_removal(teacher_id, user_id)
        note = result.get("message") or result.get("detail") or "Заявка отправлена"
        if result.get("status") == "deleted":
            text, kb = render_teachers(api)
            _show(tg, chat_id, message_id, f"🗑 {note}\n\n{text}", kb)
            return True
        text, kb = render_teacher(api, teacher_id, user_id)
        _show(tg, chat_id, message_id, f"🕐 {note}\n\n{text}", kb)
        return True
    if data.startswith("cab:blk:"):
        teacher_id = int(data.split(":")[2])
        api.block_teacher(teacher_id, user_id)
        text, kb = render_teacher(api, teacher_id, user_id)
        _show(tg, chat_id, message_id, "🚫 Препод заблокирован, ключ отозван. В списке он остаётся.\n\n" + text, kb)
        return True
    if data.startswith("cab:reask:"):
        teacher_id = int(data.split(":")[2])
        _show(
            tg,
            chat_id,
            message_id,
            "🔑 <b>Новый ключ</b>\n"
            "Старый перестанет работать на всех компьютерах этого препода. "
            "Самого препода удалять не нужно: взводы и данные останутся.\n"
            "Каждый его компьютер заново вводит логин и новый ключ.",
            {
                "inline_keyboard": [
                    [{"text": "✅ Да, выдать новый", "callback_data": f"cab:rekey:{teacher_id}"}],
                    [{"text": "◀️ Назад", "callback_data": f"cab:t:{teacher_id}"}],
                ]
            },
        )
        return True
    if data.startswith("cab:rekey:"):
        teacher_id = int(data.split(":")[2])
        result = api.reissue_teacher_key(teacher_id, user_id)
        text, kb = render_teacher(api, teacher_id, user_id)
        if result.get("status_code"):
            note = result.get("detail") or "Не удалось выдать ключ"
        else:
            note = result.get("message") or "Новый ключ выдан"
        _show(tg, chat_id, message_id, f"{note}\n\n{text}", kb)
        return True
    if data.startswith("cab:devs:"):
        teacher_id = int(data.split(":")[2])
        text, kb = render_devices(api, teacher_id)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:dask:"):
        _, _, teacher_s, device_s = data.split(":", 3)
        text, kb = render_device_ask(api, int(teacher_s), int(device_s))
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:dun:"):
        result = api.remove_device(int(data.split(":")[2]), user_id)
        teacher_id = result.get("teacher_id")
        note = result.get("message") or result.get("detail") or "Готово"
        if teacher_id:
            text, kb = render_devices(api, int(teacher_id))
            _show(tg, chat_id, message_id, f"{note}\n\n{text}", kb)
        else:
            tg.send_to(chat_id, note)
        return True
    if data == "cab:sync":
        text, kb = render_sync(api)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data.startswith("cab:sok:"):
        result = api.vote_proposal(int(data.split(":")[2]), user_id, "approve")
        text, kb = render_sync(api)
        note = result.get("message") or "Готово"
        _show(tg, chat_id, message_id, f"{note}\n\n{text}", kb)
        return True
    if data.startswith("cab:sno:"):
        result = api.vote_proposal(int(data.split(":")[2]), user_id, "reject")
        text, kb = render_sync(api)
        _show(tg, chat_id, message_id, f"{result.get('message') or 'Отклонено'}\n\n{text}", kb)
        return True
    if data.startswith("cab:rb:"):
        result = api.rollback(int(data.split(":")[2]), user_id)
        text, kb = render_sync(api)
        _show(tg, chat_id, message_id, f"{result.get('message') or result.get('detail') or 'Откат'}\n\n{text}", kb)
        return True
    if data == "cab:keys":
        text, kb = render_keys(api)
        _show(tg, chat_id, message_id, text, kb)
        return True
    if data == "cab:submit":
        state = _wizard.get(user_id) or {}
        name = str(state.get("name") or "").strip()
        if not name:
            tg.send_to(chat_id, "Сначала пришлите ФИО.")
            return True
        result = api.create_teacher(user_id, name, list(state.get("groups") or []))
        _wizard.pop(user_id, None)
        if result.get("status_code"):
            tg.send_to(chat_id, f"Не удалось создать: {result.get('detail')}")
            return True
        tg.send_to(
            chat_id,
            f"🕐 Заявка на <b>{name}</b> ушла на кворум.\n"
            "После одобрения здесь появятся логин и ключ.",
            home_keyboard(),
        )
        return True
    if data.startswith("tvote:"):
        # tvote:a:ID / tvote:r:ID
        _decision, teacher_s = data.split(":")[1], data.split(":")[2]
        decision = "approve" if _decision == "a" else "reject"
        result = api.vote_teacher(int(teacher_s), user_id, decision)
        extra = ""
        if result.get("access_key"):
            extra = (
                f"\n\n🔑 <b>Ключ препода</b> (он останется в карточке):\n"
                f"<code>{result.get('access_key')}</code>\n"
                f"🪪 Логин: <code>{result.get('login')}</code>"
            )
        tg.send_to(chat_id, f"{result.get('message') or 'Голос учтён'}{extra}", home_keyboard())
        return True
    if data.startswith("trvote:"):
        _decision, teacher_s = data.split(":")[1], data.split(":")[2]
        decision = "approve" if _decision == "a" else "reject"
        result = api.vote_teacher_removal(int(teacher_s), user_id, decision)
        tg.send_to(chat_id, result.get("message") or result.get("detail") or "Голос учтён", home_keyboard())
        return True
    if data.startswith("svote:"):
        _decision, change_s = data.split(":")[1], data.split(":")[2]
        decision = "approve" if _decision == "a" else "reject"
        result = api.vote_student_change(int(change_s), user_id, decision)
        tg.send_to(chat_id, result.get("message") or result.get("detail") or "Голос учтён", home_keyboard())
        return True
    return True


def handle_text(tg: TelegramClient, api: ServerAPI, user_id: int, chat_id: int, text: str) -> bool:
    state = _wizard.get(user_id)
    if not state:
        return False
    step = state.get("step")
    if step == "staff_name":
        label = text.strip()[:80]
        if len(label) < 2:
            tg.send_to(chat_id, "Название слишком короткое.")
            return True
        result = api.create_staff_group(user_id, label)
        _wizard.pop(user_id, None)
        if result.get("status_code"):
            tg.send_to(chat_id, result.get("detail") or "Не удалось создать группу")
            return True
        group_id = int((result.get("group") or {}).get("id") or 0)
        body, kb = render_staff_group(api, group_id) if group_id else render_staff_groups(api)
        tg.send_to(chat_id, f"✅ Группа «{label}» создана. Добавьте преподов.\n\n{body}", kb)
        return True
    if step == "name":
        state["name"] = text.strip()[:80]
        state["step"] = "groups"
        tg.send_to(
            chat_id,
            f"ФИО: <b>{state['name']}</b>\n"
            "Можно прислать названия взводов по одному сообщению\n"
            "или сразу отправить заявку на кворум.",
            {
                "inline_keyboard": [
                    [{"text": "✅ На кворум", "callback_data": "cab:submit"}],
                    [{"text": "❌ Отмена", "callback_data": "cab:home"}],
                ]
            },
        )
        return True
    if step == "groups":
        label = text.strip()[:80]
        if label:
            state.setdefault("groups", []).append(label)
        groups = ", ".join(state.get("groups") or []) or "—"
        tg.send_to(
            chat_id,
            f"Взводы: {groups}\nПришлите ещё или отправьте на кворум.",
            {
                "inline_keyboard": [
                    [{"text": "✅ На кворум", "callback_data": "cab:submit"}],
                    [{"text": "❌ Отмена", "callback_data": "cab:home"}],
                ]
            },
        )
        return True
    if step == "student_rename":
        teacher_id = int(state["teacher_id"])
        student_id = int(state["student_id"])
        new_name = text.strip()[:80]
        if len(new_name) < 2:
            tg.send_to(chat_id, "Имя слишком короткое. Напишите ФИО ещё раз.")
            return True
        result = api.request_student_rename(teacher_id, student_id, user_id, new_name)
        _wizard.pop(user_id, None)
        note = result.get("message") or result.get("detail") or "Заявка отправлена"
        body, kb = render_roster_student(api, teacher_id, student_id)
        if result.get("status_code") == 404 or (result.get("finalized") and result.get("status") == "accepted"):
            body, kb = render_roster(api, teacher_id)
        tg.send_to(chat_id, f"✏️ {note}\n\n{body}", kb)
        return True
    if step == "rename":
        teacher_id = int(state["teacher_id"])
        new_name = text.strip()[:80]
        if len(new_name) < 2:
            tg.send_to(chat_id, "Имя слишком короткое. Напишите ФИО ещё раз.")
            return True
        result = api.rename_teacher(teacher_id, user_id, new_name)
        _wizard.pop(user_id, None)
        if result.get("status_code"):
            tg.send_to(chat_id, result.get("detail") or "Не удалось переименовать")
            return True
        body, kb = render_teacher(api, teacher_id, user_id)
        tg.send_to(chat_id, f"✏️ {result.get('message') or 'Готово'}\n\n{body}", kb)
        return True
    if step == "group":
        teacher_id = int(state["teacher_id"])
        result = api.add_teacher_group(teacher_id, user_id, text.strip())
        _wizard.pop(user_id, None)
        body, kb = render_teacher(api, teacher_id, user_id)
        note = result.get("message") or "Взвод добавлен."
        tg.send_to(chat_id, f"✅ {note}\n\n{body}", kb)
        return True
    return False


def _delete_group(api: ServerAPI, teacher_id: int, group_name: str, telegram_user_id: int) -> dict:
    import httpx

    with httpx.Client(timeout=20) as client:
        resp = client.delete(
            f"{api.base}/v1/admin/teachers/{teacher_id}/groups",
            headers=api.headers,
            params={"group_name": group_name, "telegram_user_id": telegram_user_id},
        )
        if resp.status_code >= 400:
            return {"ok": False, "message": resp.text}
        try:
            return resp.json()
        except Exception:
            return {"ok": True, "message": "Взвод убран."}
