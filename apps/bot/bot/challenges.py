"""Клиент API «Челленджей». Человека там узнают по короткому токену WhoAmI.

Играть в чате может тот, кого позвал админ семьи.
"""

import time
from typing import Any

import httpx

from .api import TOKEN_REFRESH_BEFORE, Api, ApiError, _Token

LIFETIME = 3600  # токен челленджей для бота живёт час


class Challenges:
    def __init__(self, base_url: str, app_token: str, api: Api, timeout: float = 10.0):
        self._api = api
        self._http = httpx.AsyncClient(base_url=base_url.rstrip("/"), timeout=timeout)
        self._app = {"X-App-Token": app_token}
        self._tokens: dict[int, _Token] = {}

    async def close(self) -> None:
        await self._http.aclose()

    async def _request(self, method: str, url: str, **kw: Any) -> Any:
        try:
            r = await self._http.request(method, url, **kw)
        except httpx.HTTPError as exc:
            raise ApiError(0, "network") from exc
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail")
            except ValueError:
                detail = None
            code = detail if isinstance(detail, str) else f"http_{r.status_code}"
            raise ApiError(r.status_code, code)
        return r.json() if r.content else None

    async def _token(self, tg: int, fresh: bool = False) -> str:
        whoami = await self._api.token(tg)  # отвязанного Telegram здесь уже не пропустят
        cached = self._tokens.get(tg)
        if not fresh and cached and cached.expires - time.time() > TOKEN_REFRESH_BEFORE:
            return cached.value
        data = await self._request("POST", "/login/whoami", json={"token": whoami})
        self._tokens[tg] = _Token(data["access_token"], time.time() + LIFETIME)
        return data["access_token"]

    async def _as(self, tg: int, method: str, url: str, **kw: Any) -> Any:
        extra = kw.pop("headers", {})
        for fresh in (False, True):
            headers = {"Authorization": f"Bearer {await self._token(tg, fresh)}"} | extra
            try:
                return await self._request(method, url, headers=headers, **kw)
            except ApiError as exc:
                if exc.status != 401 or fresh:
                    raise

    def forget(self, tg: int) -> None:
        self._tokens.pop(tg, None)

    # --- игра ---

    async def games(self, tg: int) -> list[dict]:
        return await self._as(tg, "GET", "/challenges")

    async def game(self, tg: int, cid: int) -> dict:
        return await self._as(tg, "GET", f"/challenges/{cid}")

    async def join(self, tg: int, player: int, cid: int, choice: dict | None = None) -> None:
        """Без choice это «да» на приглашение как есть."""
        await self._as(tg, "PUT", f"/challenges/{cid}/players/{player}", json=choice)

    async def decline(self, tg: int, player: int, cid: int) -> None:
        await self._as(tg, "DELETE", f"/challenges/{cid}/players/{player}")

    async def invite(self, tg: int, player: int, cid: int) -> bool:
        """Позвать или напомнить. True — приглашение придёт человеку в Telegram."""
        res = await self._as(tg, "POST", f"/challenges/{cid}/players/{player}/invite")
        return bool(res and res["telegram"])

    async def submit(
        self, tg: int, task: int, day: str, kind: str, file: tuple[bytes, str] | None, at: str
    ) -> dict:
        params = {"day": day, "kind": kind, "added_at": at}
        more: dict[str, Any] = {}
        if file:
            more = {"content": file[0], "headers": {"Content-Type": file[1]}, "timeout": 120}
        return await self._as(tg, "PUT", f"/tasks/{task}/submission", params=params, **more)

    async def withdraw(self, tg: int, task: int, day: str) -> None:
        await self._as(tg, "DELETE", f"/tasks/{task}/submission", params={"day": day})

    async def wallet(self, tg: int) -> dict:
        """Свой кошелёк API всегда ставит первым."""
        return (await self._as(tg, "GET", "/wallets"))[0]

    # --- сообщения ---

    async def notices_on(self, tg: int) -> bool:
        return (await self._as(tg, "GET", "/telegram"))["on"]

    async def set_notices(self, tg: int, on: bool) -> None:
        await self._as(tg, "PUT" if on else "DELETE", "/telegram")

    async def notices(self) -> list[dict]:
        return await self._request("GET", "/bot/notices", headers=self._app)

    async def notices_done(self, ids: list[int]) -> None:
        await self._request("POST", "/bot/notices/done", headers=self._app, json={"ids": ids})
