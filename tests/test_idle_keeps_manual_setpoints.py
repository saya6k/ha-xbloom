"""An idle refresh leaves the manual-pour setpoints alone.

Every idle refresh copied the last cached 8108/8107 reading onto
number.temperature / select.pour_pattern. After a brew that is the heater's
last reading, and the telemetry stream refreshes several times a second, so
a value set in HA snapped back almost at once. Knob turns on the pour page
are mirrored by _apply_brewer_knob, which this does not change.
"""
from __future__ import annotations

import asyncio
import time

from custom_components.xb.models.j15.ble.models import DeviceStatus
from custom_components.xb.models.j15.coordinator.constants import WATER_SOURCE_TANK
from tests.test_connection_idle_standby import _Coordinator, _FakeClient


def test_idle_refresh_does_not_overwrite_setpoints():
    client = _FakeClient()
    client.status = DeviceStatus()
    client.status.brewer.temperature = 91.4  # left over from a brew
    client.status.pour_pattern_live = 0
    client._machine_mode = lambda: "pro"
    client.is_calibrating_grinder = lambda: False
    coordinator = _Coordinator(client, session_timeout=0)
    coordinator._last_activity_monotonic = time.monotonic()
    coordinator._mode = None
    coordinator._live_grind_size = None
    coordinator._last_serial = None
    coordinator._water_shortage = False
    coordinator.water_source = WATER_SOURCE_TANK
    coordinator.temperature = 85
    coordinator.pour_pattern = 2

    data = asyncio.run(coordinator._async_update_data())

    assert data["state"] == "idle"
    assert (coordinator.temperature, coordinator.pour_pattern) == (85, 2)
