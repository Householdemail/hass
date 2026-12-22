"""The household's todos as a to-do list."""

import pytest
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.exceptions import HomeAssistantError

from .conftest import API, TODOS, mock_todos

ENTITY_ID = "todo.the_cipollas"


@pytest.fixture
async def loaded(hass, aioclient_mock, config_entry):
    """The integration, set up with three open todos."""
    mock_todos(aioclient_mock, json={"todos": TODOS})
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.mock_calls.clear()
    return config_entry


async def _call(hass, service, data):
    return await hass.services.async_call(
        "todo", service, data, target={"entity_id": ENTITY_ID}, blocking=True
    )


def _writes(aioclient_mock):
    return [
        (method, str(url), data)
        for method, url, data, _ in aioclient_mock.mock_calls
        if method != "get"
    ]


async def test_lists_the_open_todos(hass, loaded):
    assert hass.states.get(ENTITY_ID).state == "3"

    response = await hass.services.async_call(
        "todo",
        "get_items",
        {},
        target={"entity_id": ENTITY_ID},
        blocking=True,
        return_response=True,
    )

    assert response[ENTITY_ID]["items"] == [
        {
            "uid": "water",
            "summary": "Pay the water bill",
            "description": "Online",
            "status": "needs_action",
            "due": "2026-12-24",
        },
        # The test instance is on US/Pacific time.
        {
            "uid": "swim",
            "summary": "Swimming",
            "status": "needs_action",
            "due": "2026-12-21T21:30:00-08:00",
        },
        {"uid": "bins", "summary": "Bins", "status": "needs_action"},
    ]


async def test_reads_an_all_day_date_in_utc_whatever_the_local_zone(
    hass, aioclient_mock, config_entry
):
    # Midnight UTC is still the 23rd in Los Angeles, but the todo is due on the 24th.
    await hass.config.async_set_time_zone("America/Los_Angeles")
    mock_todos(aioclient_mock, json={"todos": TODOS[:1]})
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    response = await hass.services.async_call(
        "todo",
        "get_items",
        {},
        target={"entity_id": ENTITY_ID},
        blocking=True,
        return_response=True,
    )

    assert response[ENTITY_ID]["items"][0]["due"] == "2026-12-24"


async def test_offers_no_delete(hass, loaded):
    features = hass.states.get(ENTITY_ID).attributes["supported_features"]

    assert not features & TodoListEntityFeature.DELETE_TODO_ITEM
    assert features & TodoListEntityFeature.CREATE_TODO_ITEM
    assert features & TodoListEntityFeature.UPDATE_TODO_ITEM


async def test_adds_a_todo_due_on_a_day(hass, aioclient_mock, loaded):
    aioclient_mock.post(f"{API}/todos", json={"todo": {}})

    await _call(hass, "add_item", {"item": "Milk", "due_date": "2026-12-25"})

    assert _writes(aioclient_mock) == [
        (
            "post",
            f"{API}/todos",
            {
                "todo": {
                    "title": "Milk",
                    "description": None,
                    "status": "active",
                    "due_date": "2026-12-25",
                    "all_day": True,
                }
            },
        )
    ]


async def test_adds_a_todo_due_at_a_time(hass, aioclient_mock, loaded):
    aioclient_mock.post(f"{API}/todos", json={"todo": {}})

    await _call(hass, "add_item", {"item": "Dentist", "due_datetime": "2026-12-25 09:00:00"})

    todo = _writes(aioclient_mock)[0][2]["todo"]
    assert todo["due_date"] == "2026-12-25T09:00:00-08:00"
    assert todo["all_day"] is False


async def test_ticks_off_a_todo_sending_only_its_status(hass, aioclient_mock, loaded):
    aioclient_mock.patch(f"{API}/todos/water", json={"todo": {}})

    await _call(hass, "update_item", {"item": "water", "status": "completed"})

    assert _writes(aioclient_mock) == [
        ("patch", f"{API}/todos/water", {"todo": {"status": "completed"}})
    ]


async def test_renames_a_todo(hass, aioclient_mock, loaded):
    aioclient_mock.patch(f"{API}/todos/bins", json={"todo": {}})

    await _call(hass, "update_item", {"item": "bins", "rename": "Bins out"})

    assert _writes(aioclient_mock) == [
        ("patch", f"{API}/todos/bins", {"todo": {"title": "Bins out"}})
    ]


async def test_sends_nothing_when_nothing_changed(hass, aioclient_mock, loaded):
    await _call(hass, "update_item", {"item": "bins", "rename": "Bins"})

    assert _writes(aioclient_mock) == []


async def test_polls_again_after_a_write(hass, aioclient_mock, loaded):
    aioclient_mock.patch(f"{API}/todos/bins", json={"todo": {}})

    await _call(hass, "update_item", {"item": "bins", "status": "completed"})

    assert [method for method, *_ in aioclient_mock.mock_calls] == ["patch", "get"]


async def test_reports_a_refused_write(hass, aioclient_mock, loaded):
    aioclient_mock.post(
        f"{API}/todos",
        status=403,
        text='{"error":"API key does not have permission to access todos:create"}',
    )

    with pytest.raises(HomeAssistantError, match="todos:create"):
        await _call(hass, "add_item", {"item": "Milk"})


async def test_asks_for_a_new_key_when_the_key_stops_working(hass, aioclient_mock, config_entry):
    mock_todos(aioclient_mock, status=401)

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_retries_when_household_email_is_down(hass, aioclient_mock, config_entry):
    mock_todos(aioclient_mock, status=502, text="Bad Gateway")

    await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unloads(hass, loaded):
    assert await hass.config_entries.async_unload(loaded.entry_id)

    assert loaded.state is ConfigEntryState.NOT_LOADED
