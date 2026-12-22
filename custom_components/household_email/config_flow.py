"""Set up household.email with a URL and an API key."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HouseholdEmailClient, HouseholdEmailError, InvalidAuth
from .const import DEFAULT_URL, DOMAIN

USER_SCHEMA = vol.Schema({vol.Required(CONF_URL): str, vol.Required(CONF_API_KEY): str})
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_API_KEY): str})


class HouseholdEmailConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry per household."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the URL and key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            me, error = await self._check(user_input)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(me["household"]["id"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=me["household"]["name"], data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, user_input or {CONF_URL: DEFAULT_URL}
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The key stopped working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new key for the same household."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entry = self._get_reauth_entry()
            data = {**entry.data, **user_input}
            me, error = await self._check(data)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(me["household"]["id"])
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data=data)

        return self.async_show_form(
            step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors
        )

    async def _check(self, data: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
        """The key's /api/me, or the error to show instead."""
        client = HouseholdEmailClient(
            async_get_clientsession(self.hass), data[CONF_URL], data[CONF_API_KEY]
        )
        try:
            me = await client.me()
        except InvalidAuth:
            return None, "invalid_auth"
        except HouseholdEmailError:
            return None, "cannot_connect"

        # "todos" is read and write, "todos:read" and the like are narrower.
        if not any(p.split(":")[0] == "todos" for p in me["api_key"]["permissions"]):
            return None, "no_todos_permission"
        return me, None
