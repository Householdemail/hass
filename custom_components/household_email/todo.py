"""The household's open todos as a to-do list entity."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import HouseholdEmailConfigEntry, HouseholdEmailCoordinator
from .api import HouseholdEmailError
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HouseholdEmailConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the household's to-do list."""
    async_add_entities([HouseholdTodoList(entry.runtime_data, entry)])


class HouseholdTodoList(CoordinatorEntity[HouseholdEmailCoordinator], TodoListEntity):
    """The household's open todos, named after the household."""

    _attr_has_entity_name = True
    _attr_name = None
    # No delete: deleting a todo also deletes its linked Google Task, so it is
    # left to the web app, as it is for the MCP server. No reordering either.
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
        | TodoListEntityFeature.SET_DUE_DATETIME_ON_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(
        self, coordinator: HouseholdEmailCoordinator, entry: HouseholdEmailConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_todos"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def todo_items(self) -> list[TodoItem]:
        """The open todos, in the household's order."""
        return [_item(todo) for todo in self.coordinator.data]

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Add a todo."""
        await self._write(self.coordinator.client.create_todo(_fields(item)))

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Send only what changed: the server treats a resent status as a fresh tick."""
        current = next((todo for todo in self.coordinator.data if todo["id"] == item.uid), None)
        before = _fields(_item(current)) if current else {}
        changed = {key: value for key, value in _fields(item).items() if before.get(key) != value}
        if changed:
            await self._write(self.coordinator.client.update_todo(item.uid, changed))

    async def _write(self, request: Any) -> None:
        try:
            await request
        except HouseholdEmailError as err:
            raise HomeAssistantError(f"household.email refused the change: {err}") from err
        await self.coordinator.async_refresh()


def _item(todo: dict[str, Any]) -> TodoItem:
    return TodoItem(
        uid=todo["id"],
        summary=todo["title"],
        description=todo["description"],
        status=TodoItemStatus.COMPLETED
        if todo["status"] == "completed"
        else TodoItemStatus.NEEDS_ACTION,
        due=_due(todo),
    )


def _due(todo: dict[str, Any]) -> date | datetime | None:
    if not todo["due_date"]:
        return None
    due = datetime.fromisoformat(todo["due_date"])
    # An all-day due date is stored as midnight UTC on that day, whatever the
    # household's time zone, so its date is read in UTC.
    return due.astimezone(UTC).date() if todo["all_day"] else dt_util.as_local(due)


def _fields(item: TodoItem) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "title": item.summary,
        "description": item.description,
        "status": "completed" if item.status == TodoItemStatus.COMPLETED else "active",
        "due_date": item.due.isoformat() if item.due else None,
    }
    if item.due:
        # datetime is a date too, so it is the one to check for.
        fields["all_day"] = not isinstance(item.due, datetime)
    return fields
