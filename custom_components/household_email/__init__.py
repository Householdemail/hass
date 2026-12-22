"""household.email todos as a Home Assistant to-do list."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import HouseholdEmailClient, HouseholdEmailError, InvalidAuth
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.TODO]

type HouseholdEmailConfigEntry = ConfigEntry[HouseholdEmailCoordinator]


class HouseholdEmailCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Polls the household's open todos."""

    def __init__(
        self, hass: HomeAssistant, entry: HouseholdEmailConfigEntry, client: HouseholdEmailClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=5),
        )
        self.client = client

    async def _async_update_data(self) -> list[dict[str, Any]]:
        try:
            return await self.client.active_todos()
        except InvalidAuth as err:
            # Keys can expire or be revoked in the web app; this asks for a new one.
            raise ConfigEntryAuthFailed from err
        except HouseholdEmailError as err:
            raise UpdateFailed(str(err)) from err


async def async_setup_entry(hass: HomeAssistant, entry: HouseholdEmailConfigEntry) -> bool:
    """Set up household.email from a config entry."""
    client = HouseholdEmailClient(
        async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_API_KEY]
    )
    coordinator = HouseholdEmailCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HouseholdEmailConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
