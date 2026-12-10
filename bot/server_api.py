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

    def list_staff_groups(self) -> dict[str, Any]:
        return self._get("/v1/admin/staff-groups")

    def create_staff_group(self, telegram_user_id: int, name: str) -> dict[str, Any]:
        return self._post(
            "/v1/admin/staff-groups",
            {"telegram_user_id": telegram_user_id, "name": name},
        )

    def add_staff_member(self, group_id: int, teacher_id: int, telegram_user_id: int) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/staff-groups/{group_id}/members",
            {"telegram_user_id": telegram_user_id, "teacher_id": teacher_id},
        )

    def remove_staff_member(self, group_id: int, teacher_id: int, telegram_user_id: int) -> dict[str, Any]:
        import httpx

        with httpx.Client(timeout=20) as client:
            resp = client.delete(
                f"{self.base}/v1/admin/staff-groups/{group_id}/members",
                headers=self.headers,
                params={"teacher_id": teacher_id, "telegram_user_id": telegram_user_id},
            )
            if resp.status_code in {400, 401, 403, 404, 409}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
            resp.raise_for_status()
            return resp.json()

    def list_teachers(self) -> dict[str, Any]:
        return self._get("/v1/admin/teachers")

    def teacher_key(self, teacher_id: int, telegram_user_id: int) -> dict[str, Any]:
        return self._get(
            f"/v1/admin/teachers/{teacher_id}/key",
            {"telegram_user_id": telegram_user_id},
        )

    def remove_device(self, device_row_id: int, telegram_user_id: int) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/devices/{device_row_id}/remove",
            {"telegram_user_id": telegram_user_id},
        )

    def reissue_teacher_key(self, teacher_id: int, telegram_user_id: int) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/reissue",
            {"telegram_user_id": telegram_user_id},
        )

    def create_teacher(self, telegram_user_id: int, full_name: str, groups: list[str]) -> dict[str, Any]:
        return self._post(
            "/v1/admin/teachers",
            {
                "telegram_user_id": telegram_user_id,
                "full_name": full_name,
                "groups": groups,
            },
        )

    def vote_teacher(self, teacher_id: int, telegram_user_id: int, decision: str) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/vote",
            {"telegram_user_id": telegram_user_id, "decision": decision},
        )

    def teacher_roster(self, teacher_id: int) -> dict[str, Any]:
        return self._get(f"/v1/admin/teachers/{teacher_id}/roster")

    def request_student_rename(
        self, teacher_id: int, student_id: int, telegram_user_id: int, full_name: str
    ) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/students/{student_id}/rename-request",
            {"telegram_user_id": telegram_user_id, "full_name": full_name},
        )

    def request_student_delete(
        self, teacher_id: int, student_id: int, telegram_user_id: int
    ) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/students/{student_id}/delete-request",
            {"telegram_user_id": telegram_user_id},
        )

    def vote_student_change(self, change_id: int, telegram_user_id: int, decision: str) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/student-changes/{change_id}/vote",
            {"telegram_user_id": telegram_user_id, "decision": decision},
        )

    def rename_teacher(self, teacher_id: int, telegram_user_id: int, full_name: str) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/rename",
            {"telegram_user_id": telegram_user_id, "full_name": full_name},
        )

    def request_teacher_removal(self, teacher_id: int, telegram_user_id: int) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/remove-request",
            {"telegram_user_id": telegram_user_id},
        )

    def vote_teacher_removal(self, teacher_id: int, telegram_user_id: int, decision: str) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/remove-vote",
            {"telegram_user_id": telegram_user_id, "decision": decision},
        )

    def block_teacher(self, teacher_id: int, telegram_user_id: int) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/block",
            {"telegram_user_id": telegram_user_id},
        )

    def add_teacher_group(self, teacher_id: int, telegram_user_id: int, group_name: str) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/teachers/{teacher_id}/groups",
            {"telegram_user_id": telegram_user_id, "group_name": group_name},
        )

    def list_proposals(self) -> dict[str, Any]:
        return self._get("/v1/admin/sync/proposals")

    def vote_proposal(self, proposal_id: int, telegram_user_id: int, decision: str) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/sync/proposals/{proposal_id}/vote",
            {"telegram_user_id": telegram_user_id, "decision": decision},
        )

    def list_sync_history(self) -> dict[str, Any]:
        return self._get("/v1/admin/sync/history")

    def rollback(self, license_id: int, telegram_user_id: int) -> dict[str, Any]:
        return self._post(
            f"/v1/admin/sync/{license_id}/rollback",
            {"telegram_user_id": telegram_user_id},
        )

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.get(f"{self.base}{path}", headers=self.headers, params=params)
            if resp.status_code in {401, 403, 404}:
                return {"ok": False, "items": [], "status_code": resp.status_code, "detail": resp.text}
            resp.raise_for_status()
            return resp.json()

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        with httpx.Client(timeout=20) as client:
            resp = client.post(f"{self.base}{path}", headers=self.headers, json=payload)
            if resp.status_code in {400, 401, 403, 404, 409}:
                return {"ok": False, "detail": resp.text, "status_code": resp.status_code}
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
