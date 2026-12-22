"""The part of the household.email API this integration uses."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientError, ClientSession


class HouseholdEmailError(Exception):
    """The API could not be reached, or refused the request."""


class InvalidAuth(HouseholdEmailError):
    """The API key was not accepted: unknown, revoked or expired."""


class HouseholdEmailClient:
    """Talks to /api with one API key."""

    def __init__(self, session: ClientSession, url: str, api_key: str) -> None:
        self._session = session
        self._base = f"{url.rstrip('/')}/api"
        self._headers = {"Authorization": f"Bearer {api_key}"}

    async def me(self) -> dict[str, Any]:
        """The household and permissions the key belongs to."""
        return await self._request("get", "/me")

    async def active_todos(self) -> list[dict[str, Any]]:
        """Every todo not yet completed or cancelled."""
        return (await self._request("get", "/todos", params={"status": "active"}))["todos"]

    async def create_todo(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Add a todo."""
        return (await self._request("post", "/todos", json={"todo": fields}))["todo"]

    async def update_todo(self, todo_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        """Change the given fields of a todo, and only those."""
        return (await self._request("patch", f"/todos/{todo_id}", json={"todo": fields}))["todo"]

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            async with self._session.request(
                method, self._base + path, headers=self._headers, **kwargs
            ) as response:
                if response.status == 401:
                    raise InvalidAuth
                if response.status >= 400:
                    raise HouseholdEmailError(f"{response.status}: {await response.text()}")
                return await response.json()
        except ClientError as err:
            raise HouseholdEmailError(str(err)) from err
