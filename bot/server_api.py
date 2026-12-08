from __future__ import annotations

from typing import Any

import httpx

from bot.config import config


class ServerAPI:
    def __init__(self) -> None:
        self.base = config.server_url
        self.headers = {"X-Admin-Token": config.admin_api_token}

    def policy(self) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.get(f"{self.base}/v1/admin/policy", headers=self.headers)
            resp.raise_for_status()
            return resp.json()

    def outbox(self, limit: int = 50) -> list[dict[str, Any]]:
        with httpx.Client(timeout=20) as client:
            resp = client.get(
                f"{self.base}/v1/admin/outbox",
                headers=self.headers,
                params={"limit": limit},
            )
            resp.raise_for_status()
            return resp.json().get("items") or []

    def ack(self, notify_id: int) -> None:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                f"{self.base}/v1/admin/outbox/{notify_id}/ack",
                headers=self.headers,
            )
            resp.raise_for_status()

    def vote_access(self, request_id: int, telegram_user_id: int, decision: str) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                f"{self.base}/v1/admin/access/{request_id}/vote",
                headers=self.headers,
                json={"telegram_user_id": telegram_user_id, "decision": decision},
            )
            if resp.status_code in {403, 404, 409}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()

    def vote_device(self, auth_id: int, telegram_user_id: int, decision: str) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                f"{self.base}/v1/admin/device-auth/{auth_id}/vote",
                headers=self.headers,
                json={"telegram_user_id": telegram_user_id, "decision": decision},
            )
            if resp.status_code in {403, 404, 409}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()

    def claim_approver(
        self, telegram_user_id: int, username: str = "", display_name: str = ""
    ) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                f"{self.base}/v1/admin/approvers/claim",
                headers=self.headers,
                json={
                    "telegram_user_id": telegram_user_id,
                    "username": username,
                    "display_name": display_name,
                },
            )
            if resp.status_code in {403, 400}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()

    def register_approver(
        self, telegram_user_id: int, setup_code: str, display_name: str = ""
    ) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                f"{self.base}/v1/admin/approvers/register",
                headers=self.headers,
                json={
                    "telegram_user_id": telegram_user_id,
                    "setup_code": setup_code,
                    "display_name": display_name,
                },
            )
            if resp.status_code in {403, 400}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()

    def add_approver(
        self, telegram_user_id: int, by_telegram_user_id: int, display_name: str = ""
    ) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                f"{self.base}/v1/admin/approvers/add",
                headers=self.headers,
                json={
                    "telegram_user_id": telegram_user_id,
                    "by_telegram_user_id": by_telegram_user_id,
                    "display_name": display_name,
                },
            )
            if resp.status_code in {403, 400}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()

    def list_licenses(self, status: str = "active") -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.get(
                f"{self.base}/v1/admin/licenses",
                headers=self.headers,
                params={"status": status},
            )
            if resp.status_code in {403, 401}:
                return {"ok": False, "items": [], "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()

    def revoke_license(self, license_id: int, telegram_user_id: int) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                f"{self.base}/v1/admin/licenses/{license_id}/revoke",
                headers=self.headers,
                json={"telegram_user_id": telegram_user_id},
            )
            if resp.status_code in {403, 404, 409}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()
