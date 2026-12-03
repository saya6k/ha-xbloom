"""binary_sensor.problem follows the machine's own problem states.

data["error"] used to be hard-coded to None, so the problem sensor stayed
off through an empty tank or a no-beans stop.
"""
from __future__ import annotations

import asyncio
import time

from custom_components.xb.models.j15.ble.models import DeviceState, DeviceStatus
from custom_components.xb.models.j15.coordinator.constants import WATER_SOURCE_TANK
from tests.test_connection_idle_standby import _Coordinator, _FakeClient


def _tick(*, water_shortage: bool = False, state: DeviceState | None = None) -> dict:
    client = _FakeClient()
    client.status = DeviceStatus()
    if state is not None:
        client.status.state = state
    client._machine_mode = lambda: "pro"
    client.is_calibrating_grinder = lambda: False
    coordinator = _Coordinator(client, session_timeout=0)
    coordinator._last_activity_monotonic = time.monotonic()
    coordinator._mode = None
    coordinator._live_grind_size = None
    coordinator._last_serial = None
    coordinator._water_shortage = water_shortage
    coordinator.water_source = WATER_SOURCE_TANK
    return asyncio.run(coordinator._async_update_data())


def test_no_problem_when_idle():
    data = _tick()
    assert data["state"] == "idle"
    assert data["error"] is None


def test_water_shortage_is_a_problem():
    data = _tick(water_shortage=True)
    assert data["state"] == "water_shortage"
    assert data["error"] == "water_shortage"


def test_machine_error_state_is_a_problem():
    data = _tick(state=DeviceState.ERROR)
    assert data["error"] == "error"


def test_brewing_is_not_a_problem():
    data = _tick(state=DeviceState.BREWING)
    assert data["error"] is None
