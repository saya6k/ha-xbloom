"""Update platform — set up by the entry's model."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .models import async_setup_platform_entry

# The latest-firmware poll (models/j15/update.py). HA reads SCAN_INTERVAL
# from this platform module, not the model's, so it lives here — left in
# the model it was ignored and the poll ran on HA's 15-minute default.
# Once a day: it hits xBloom's production API, which publishes no rate
# limit, and firmware ships every few months.
SCAN_INTERVAL = timedelta(hours=24)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    await async_setup_platform_entry(Platform.UPDATE, hass, entry, async_add_entities)
