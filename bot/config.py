from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_approvers(raw: str) -> tuple[set[int], set[str]]:
    """APPROVERS=@ivanov,123456789 → (ids, usernames lower без @)."""
    ids: set[int] = set()
    names: set[str] = set()
    for part in (raw or "").split(","):
        s = part.strip().lstrip("@")
        if not s:
            continue
        if s.isdigit():
            ids.add(int(s))
        else:
            names.add(s.lower())
    return ids, names


class Config:
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    server_url: str = os.getenv("SERVER_URL", "http://127.0.0.1:8000").rstrip("/")
    admin_api_token: str = os.getenv("ADMIN_API_TOKEN", "")
    poll_interval_sec: float = float(os.getenv("POLL_INTERVAL_SEC", "3"))
    # socks5://user:pass@host:1080 или http://host:8080
    telegram_proxy: str = (
        os.getenv("TELEGRAM_PROXY", "").strip()
        or os.getenv("HTTPS_PROXY", "").strip()
        or os.getenv("HTTP_PROXY", "").strip()
    )
    approver_ids: set[int]
    approver_usernames: set[str]

    def __init__(self) -> None:
        ids, names = _parse_approvers(os.getenv("APPROVERS", ""))
        self.approver_ids = ids
        self.approver_usernames = names

    def is_allowed(self, user_id: int, username: str = "") -> bool:
        if user_id in self.approver_ids:
            return True
        uname = (username or "").strip().lstrip("@").lower()
        return bool(uname) and uname in self.approver_usernames


config = Config()
