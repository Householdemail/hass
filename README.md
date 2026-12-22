# household.email for Home Assistant

Your household's open todos from [household.email](https://household.email) as a
Home Assistant to-do list. Add todos, tick them off, rename them and set due dates
from a dashboard, a voice assistant or an automation.

Deleting is left to the web app on purpose: deleting a todo there also deletes its
linked Google Task. For the calendar, use Home Assistant's built-in **Remote
Calendar** integration with your iCal feed URL (Integrations, iCal feed, in
household.email).

## Install

With [HACS](https://hacs.xyz):

1. HACS, then the three-dot menu, then **Custom repositories**.
2. Add `https://github.com/householdemail/hass` as an **Integration**.
3. Install **household.email**, then restart Home Assistant.

By hand: copy `custom_components/household_email` into your Home Assistant
`config/custom_components/` folder and restart.

## Set up

1. In household.email, go to Integrations, API access, and create a key with
   **Todos: Read & write** (or **Read only** to just show them).
2. In Home Assistant, Settings, Devices & services, Add integration, **household.email**.
3. Paste the key. The URL is `https://household.email` unless you run your own.

The list refreshes every five minutes, and straight after any change made from
Home Assistant. If the key expires or is revoked, Home Assistant asks for a new one.

## Development

This repository is published from `apps/home-assistant` in the household.email
monorepo; make changes there.

```bash
bin/test   # ruff, then pytest against Home Assistant's test harness
```
