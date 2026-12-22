"""Fixtures for the household.email integration tests."""

import pytest
from homeassistant.const import CONF_API_KEY, CONF_URL
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.household_email.const import DOMAIN

URL = "https://household.test"
API = f"{URL}/api"

ME = {
    "household": {"id": "household-1", "name": "The Cipollas"},
    "user": None,
    "api_key": {"name": "Home Assistant", "permissions": ["todos"]},
}

TODOS = [
    {
        "id": "water",
        "title": "Pay the water bill",
        "description": "Online",
        "status": "active",
        "due_date": "2026-12-24T00:00:00Z",
        "all_day": True,
    },
    {
        "id": "swim",
        "title": "Swimming",
        "description": None,
        "status": "active",
        "due_date": "2026-12-22T05:30:00Z",
        "all_day": False,
    },
    {
        "id": "bins",
        "title": "Bins",
        "description": None,
        "status": "active",
        "due_date": None,
        "all_day": False,
    },
]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components."""
    yield


@pytest.fixture
def config_entry(hass):
    """A set-up household."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="household-1",
        title="The Cipollas",
        data={CONF_URL: URL, CONF_API_KEY: "secret"},
    )
    entry.add_to_hass(hass)
    return entry


def mock_todos(aioclient_mock, **kwargs):
    """Answer the coordinator's poll."""
    aioclient_mock.get(f"{API}/todos", params={"status": "active"}, **kwargs)
