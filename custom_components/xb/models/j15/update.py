"""Update entity for XBloom — informational firmware-version tracking only.

No install/flash capability: sending the machine's own OTA sequence (cmd
8100 handshake -> 8101 -> YMODEM transfer) from this integration would risk
bricking a real device with no rollback we control, and isn't reversible
the way every other action here is. This entity only tells the user their
current firmware and the actual latest one xBloom has published, plus its
real release notes — see ``_cloud_client.get_latest_firmware()`` for the
live endpoint this polls and coordinator.py's firmware-version block for
the version gates this same ``_firmware_build`` helper feeds for Easy Mode
/ tea recipes.
"""
from __future__ import annotations

import logging

from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DATA_COORDINATOR, DOMAIN
from ...entity import scope_unique_ids
from .coordinator import XBloomCoordinator, _firmware_build

_LOGGER = logging.getLogger(__name__)

# The API's own link is the raw .bin, which would download on click.
_RELEASE_URL = (
    "https://tbdxsupport.zendesk.com/hc/en-us/sections/"
    "25914689676443-xBloom-Studio-Firmware-Update-Summary"
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: XBloomCoordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    async_add_entities(
        scope_unique_ids(entry.entry_id, [XBloomFirmwareUpdateEntity(coordinator, entry)])
    )


class XBloomFirmwareUpdateEntity(CoordinatorEntity[XBloomCoordinator], UpdateEntity):
    """Reports current vs. actual-latest firmware, fetched live from
    xBloom's own update-check API. No ``install()`` — ``INSTALL`` is
    deliberately left out of ``_attr_supported_features``, so HA shows no
    update button, only the version comparison + release notes.

    ``installed_version`` tracks the BLE coordinator (push updates, no
    polling needed for that half). The "what's the latest" half is a
    separate, slow poll (``SCAN_INTERVAL`` in the platform module
    ``custom_components/xb/update.py``) against xBloom's cloud
    API — enabled by setting ``_attr_should_poll = True`` alongside the
    coordinator subscription, so both update paths run independently.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "firmware"
    _attr_unique_id = "xbloom_firmware_update"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_should_poll = True
    _attr_supported_features = UpdateEntityFeature.RELEASE_NOTES

    def __init__(self, coordinator: XBloomCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._latest: dict | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # The daily poll's first tick is a day away; check once now.
        self.async_schedule_update_ha_state(force_refresh=True)

    @property
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    def installed_version(self) -> str | None:
        return self.coordinator.data.get("version") or None

    @property
    def _published(self) -> dict | None:
        """The polled release, or None when the machine already runs a newer
        one: xBloom's API can lag behind the firmware its app installs.

        Compared on read, not in async_update(): the startup poll usually
        finishes before the machine has reported its version, and the
        machine can be updated between two daily polls. HA can't catch it
        either — it can't order "V12.0D.NNN" strings, so any difference
        shows as an available update."""
        if self._latest is None:
            return None
        installed = _firmware_build(self.installed_version)
        latest = _firmware_build(self._latest["version"])
        if installed is not None and latest is not None and latest < installed:
            return None
        return self._latest

    @property
    def latest_version(self) -> str | None:
        # Nothing to offer: report "up to date" rather than guessing at a
        # version we don't actually know.
        published = self._published
        return published["version"] if published else self.installed_version

    @property
    def release_summary(self) -> str | None:
        published = self._published
        if not published:
            return None
        notes = published["release_notes"]
        return notes.splitlines()[0] if notes else None

    @property
    def release_url(self) -> str | None:
        return _RELEASE_URL if self._published else None

    async def async_release_notes(self) -> str | None:
        published = self._published
        return published["release_notes"] if published else None

    async def async_update(self) -> None:
        """Slow poll (SCAN_INTERVAL) against xBloom's live firmware-check
        API. Never raises — a failed/blocked check just keeps whatever was
        last known (or None, before the first success)."""
        latest = await self.coordinator.cloud_client.get_latest_firmware()
        if latest is None:
            _LOGGER.debug("Firmware update check failed or returned nothing; keeping last known")
            return
        self._latest = latest
