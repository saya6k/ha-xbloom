"""The latest-firmware check polls daily, and once at startup.

SCAN_INTERVAL used to sit in models/j15/update.py, which HA never reads
(it looks in the platform module), so the check ran every 15 minutes.
"""
from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from homeassistant.components.update import UpdateEntityFeature

from custom_components.xb import update as update_platform
from custom_components.xb.models.j15.update import XBloomFirmwareUpdateEntity


def test_platform_module_sets_a_daily_scan_interval():
    assert timedelta(hours=24) == update_platform.SCAN_INTERVAL


def test_first_check_runs_when_the_entity_is_added():
    coordinator = Mock()
    entity = XBloomFirmwareUpdateEntity(coordinator, SimpleNamespace(entry_id="e"))
    entity.async_schedule_update_ha_state = Mock()
    asyncio.run(entity.async_added_to_hass())
    entity.async_schedule_update_ha_state.assert_called_once_with(force_refresh=True)


def test_full_release_notes_are_offered_without_an_install_button():
    # HA only calls async_release_notes() when RELEASE_NOTES is declared.
    entity = _entity_after_startup_poll()
    entity.coordinator.data["version"] = "V12.0D.400"
    assert entity.supported_features == UpdateEntityFeature.RELEASE_NOTES
    assert entity.latest_version == "V12.0D.500"
    assert asyncio.run(entity.async_release_notes()) == "1. First\n2. Second"
    assert not entity.release_url.endswith(".bin")


def test_older_published_firmware_is_never_offered():
    entity = _entity_after_startup_poll()
    # The machine reports its version only after the poll has finished.
    entity.coordinator.data["version"] = "V12.0D.530"
    assert entity.latest_version == "V12.0D.530"
    assert entity.state == "off"
    assert entity.release_summary is None
    assert entity.release_url is None
    assert asyncio.run(entity.async_release_notes()) is None


def _entity_after_startup_poll() -> XBloomFirmwareUpdateEntity:
    coordinator = Mock(data={})
    coordinator.cloud_client.get_latest_firmware = AsyncMock(return_value={
        "version": "V12.0D.500",
        "release_notes": "1. First\n2. Second",
        "download_url": "https://example.com/firmware.bin",
    })
    entity = XBloomFirmwareUpdateEntity(coordinator, SimpleNamespace(entry_id="e"))
    asyncio.run(entity.async_update())
    return entity
