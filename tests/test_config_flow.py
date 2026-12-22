"""Setting up and reconnecting a household."""

from aiohttp import ClientError
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.data_entry_flow import FlowResultType

from custom_components.household_email.const import DOMAIN

from .conftest import API, ME, TODOS, URL, mock_todos

USER_INPUT = {CONF_URL: URL, CONF_API_KEY: "secret"}


async def _submit(hass, user_input=USER_INPUT):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_creates_an_entry_named_after_the_household(hass, aioclient_mock):
    aioclient_mock.get(f"{API}/me", json=ME)
    mock_todos(aioclient_mock, json={"todos": TODOS})

    result = await _submit(hass)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "The Cipollas"
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == "household-1"
    assert aioclient_mock.mock_calls[0][3] == {"Authorization": "Bearer secret"}


async def test_offers_household_email_as_the_url(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    schema_keys = {str(key): key for key in result["data_schema"].schema}
    assert schema_keys[CONF_URL].description == {"suggested_value": "https://household.email"}


async def test_refuses_a_key_that_is_not_accepted(hass, aioclient_mock):
    aioclient_mock.get(f"{API}/me", status=401)

    result = await _submit(hass)

    assert result["errors"] == {"base": "invalid_auth"}


async def test_says_when_the_url_cannot_be_reached(hass, aioclient_mock):
    aioclient_mock.get(f"{API}/me", exc=ClientError)

    result = await _submit(hass)

    assert result["errors"] == {"base": "cannot_connect"}


async def test_refuses_a_key_with_no_access_to_todos(hass, aioclient_mock):
    aioclient_mock.get(
        f"{API}/me", json={**ME, "api_key": {"name": "HA", "permissions": ["calendar:read"]}}
    )

    result = await _submit(hass)

    assert result["errors"] == {"base": "no_todos_permission"}


async def test_accepts_a_read_only_todos_key(hass, aioclient_mock):
    aioclient_mock.get(
        f"{API}/me", json={**ME, "api_key": {"name": "HA", "permissions": ["todos:read"]}}
    )
    mock_todos(aioclient_mock, json={"todos": []})

    result = await _submit(hass)

    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_sets_a_household_up_once(hass, aioclient_mock, config_entry):
    aioclient_mock.get(f"{API}/me", json=ME)

    result = await _submit(hass)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_takes_a_new_key_for_the_same_household(hass, aioclient_mock, config_entry):
    aioclient_mock.get(f"{API}/me", json=ME)
    mock_todos(aioclient_mock, json={"todos": []})

    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "fresh"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data == {CONF_URL: URL, CONF_API_KEY: "fresh"}


async def test_reauth_shows_errors_from_the_new_key(hass, aioclient_mock, config_entry):
    aioclient_mock.get(f"{API}/me", status=401)

    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "still-wrong"}
    )

    assert result["errors"] == {"base": "invalid_auth"}


async def test_reauth_refuses_a_key_for_another_household(hass, aioclient_mock, config_entry):
    aioclient_mock.get(
        f"{API}/me", json={**ME, "household": {"id": "household-2", "name": "The Smiths"}}
    )

    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "theirs"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert config_entry.data[CONF_API_KEY] == "secret"
