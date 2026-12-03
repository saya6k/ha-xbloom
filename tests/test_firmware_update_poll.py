"""The latest-firmware check polls daily, and once at startup.

SCAN_INTERVAL used to sit in models/j15/update.py, which HA never reads
(it looks in the platform module), so the check ran every 15 minutes.
"""
from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock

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
