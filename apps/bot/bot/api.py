"""Клиент API. Бот никогда не ходит в базу: только сюда."""

import time
from dataclasses import dataclass
from typing import Any

import httpx

from .metrics import API_ERRORS

TOKEN_REFRESH_BEFORE = 300  # секунд до истечения часового токена


class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


class NotLinked(ApiError):
    pass


@dataclass
class _Token:
    value: str
    expires: float


class Api:
    def __init__(self, base_url: str, bot_token: str, timeout: float = 10.0):
        self._http = httpx.AsyncClient(base_url=base_url.rstrip("/"), timeout=timeout)
        self._bot_headers = {"X-Bot-Token": bot_token}
        self._tokens: dict[int, _Token] = {}

    async def close(self) -> None:
        await self._http.aclose()

    # --- низкий уровень ---

    async def _request(self, method: str, url: str, **kw: Any) -> Any:
        try:
            r = await self._http.request(method, url, **kw)
        except httpx.HTTPError as exc:
            API_ERRORS.labels("network").inc()
            raise ApiError(0, "API недоступно, попробуй чуть позже") from exc
        if r.status_code >= 400:
            API_ERRORS.labels(str(r.status_code)).inc()
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            if isinstance(detail, list):  # ошибки валидации FastAPI
                detail = "; ".join(str(d.get("msg", d)) for d in detail)
            raise ApiError(r.status_code, str(detail))
        return r.json() if r.content else None

    async def _token(self, telegram_id: int) -> str:
        cached = self._tokens.get(telegram_id)
        if cached and cached.expires - time.time() > TOKEN_REFRESH_BEFORE:
            return cached.value
        try:
            data = await self._request(
                "POST", "/bot/token", headers=self._bot_headers, json={"telegram_id": telegram_id}
            )
        except ApiError as exc:
            if exc.status == 404:
                raise NotLinked(404, "Telegram не привязан") from exc
            raise
        self._tokens[telegram_id] = _Token(data["access_token"], time.time() + 3600)
        return data["access_token"]

    async def _as_user(self, telegram_id: int, method: str, url: str, **kw: Any) -> Any:
        token = await self._token(telegram_id)
        try:
            return await self._request(
                method, url, headers={"Authorization": f"Bearer {token}"}, **kw
            )
        except ApiError as exc:
            if exc.status != 401:
                raise
            # токен отозван или аккаунт отвязан: пробуем один раз заново
            self._tokens.pop(telegram_id, None)
            token = await self._token(telegram_id)
            return await self._request(
                method, url, headers={"Authorization": f"Bearer {token}"}, **kw
            )

    # --- служебное ---

    async def healthy(self) -> bool:
        try:
            r = await self._http.get("/healthz")
            return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def link(self, telegram_id: int, code: str) -> dict:
        self._tokens.pop(telegram_id, None)
        return await self._request(
            "POST",
            "/bot/link",
            headers=self._bot_headers,
            json={"telegram_id": telegram_id, "code": code},
        )

    async def reminders(self, hour: int) -> list[dict]:
        return await self._request(
            "GET", "/bot/reminders", headers=self._bot_headers, params={"hour": hour}
        )

    # --- от имени человека ---

    async def me(self, tg: int) -> dict:
        return await self._as_user(tg, "GET", "/me")

    async def roles(self, tg: int) -> list[dict]:
        return await self._as_user(tg, "GET", "/roles")

    async def day(self, tg: int, day: str = "today") -> dict:
        return await self._as_user(tg, "GET", f"/days/{day}")

    async def add_segment(
        self, tg: int, role_id: int, minutes: int, note: str | None = None
    ) -> dict:
        body = {"role_id": role_id, "minutes": minutes, "source": "bot"}
        if note:
            body["note"] = note
        return await self._as_user(tg, "POST", "/days/today/segments", json=body)

    async def delete_segment(self, tg: int, segment_id: int) -> None:
        await self._as_user(tg, "DELETE", f"/days/today/segments/{segment_id}")

    async def add_highlight(self, tg: int, text: str) -> dict:
        return await self._as_user(tg, "POST", "/days/today/highlights", json={"text": text})

    async def wheel(self, tg: int, period: str) -> dict:
        return await self._as_user(tg, "GET", "/wheel", params={"period": period})
