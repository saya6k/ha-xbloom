"""Tests for RD_WATER_VOLUME (40523) decoding and sensor.water_poured."""
from __future__ import annotations

import asyncio
import json
import struct
from pathlib import Path
from types import SimpleNamespace

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfVolume

from custom_components.xb.models.j15.ble.client import XBloomClient
from custom_components.xb.models.j15.ble.models import DeviceStatus
from custom_components.xb.models.j15.coordinator import XBloomCoordinator
from custom_components.xb.models.j15.coordinator.constants import DEFAULT_STATE
from custom_components.xb.models.j15.sensor import XBloomWaterPouredSensor
from tests.test_connection_idle_standby import (
    _AsleepClient,
    _full_path_coordinator,
    _tick,
)

# Captured 40523 (0x9E4B) frame carrying float32 35000.0 (= 35.0 mL).
_GOLDEN_35ML_FRAME = bytes.fromhex("5802074b9e10000000c100b8084759b4")


class _FakeConnection:
    is_connected = False

    async def connect(self, address, timeout=20.0):
        return False

    async def disconnect(self):
        pass

    async def write_command(self, char_uuid, data, response=False):
        pass

    async def start_notify(self, char_uuid, callback):
        pass

    async def stop_notify(self, char_uuid):
        pass


def _client() -> XBloomClient:
    return XBloomClient(mac_address="AA:BB:CC:DD:EE:FF", connection=_FakeConnection())


def _frame(cmd: int, payload: bytes = b"") -> bytes:
    total_len = 12 + len(payload)
    return (
        bytes([0x58, 0x02, 0x07])
        + cmd.to_bytes(2, "little")
        + total_len.to_bytes(4, "little")
        + bytes([0xC1])
        + payload
        + b"\x00\x00"
    )


def _sensor(data: dict, brewer_info: object | None = None) -> XBloomWaterPouredSensor:
    sensor = object.__new__(XBloomWaterPouredSensor)
    sensor.coordinator = SimpleNamespace(
        data=data,
        brewer_device_info=brewer_info or {"identifiers": {("xb", "brewer")}},
    )
    return sensor


def test_golden_frame_decodes_35_ml():
    client = _client()
    client._on_notification(None, bytearray(_GOLDEN_35ML_FRAME))
    assert client.status.brewer.water_poured == 35.0


def test_zero_and_small_negative_drift_clamp_to_zero():
    client = _client()
    client._on_notification(None, bytearray(_frame(40523, struct.pack("<f", 0.0))))
    assert client.status.brewer.water_poured == 0.0

    client._on_notification(None, bytearray(_frame(40523, struct.pack("<f", -10.0))))
    assert client.status.brewer.water_poured == 0.0


@pytest.mark.parametrize(
    "bad_raw",
    # 5_000_001.0 (not .1): float32 ULP at 5e6 is 0.5, so .1 rounds back to 5e6.
    [float("nan"), float("inf"), float("-inf"), -500.1, 5_000_001.0],
)
def test_invalid_readings_are_rejected_without_overwriting_last_valid(bad_raw):
    client = _client()
    client._on_notification(None, bytearray(_GOLDEN_35ML_FRAME))
    assert client.status.brewer.water_poured == 35.0

    client._on_notification(None, bytearray(_frame(40523, struct.pack("<f", bad_raw))))
    assert client.status.brewer.water_poured == 35.0


def test_machine_info_water_volume_stays_isolated_from_water_poured():
    client = _client()
    info = bytearray(40)
    info[0:6] = b"4CV030"
    info[19:29] = b"V12.0D.530"
    info[33] = 1
    info[36] = 75
    client._on_notification(None, bytearray(_frame(40521, bytes(info))))
    assert client.status.water_volume == 75
    assert client.status.brewer.water_poured is None

    client._on_notification(None, bytearray(_GOLDEN_35ML_FRAME))
    assert client.status.water_volume == 75
    assert client.status.brewer.water_poured == 35.0


def test_machine_sleeping_clears_water_poured():
    client = _client()
    client._on_notification(None, bytearray(_GOLDEN_35ML_FRAME))
    assert client.status.brewer.water_poured == 35.0

    client._on_notification(None, bytearray(_frame(8009)))
    assert client.status.is_sleeping is True
    assert client.status.brewer.water_poured is None


def test_coordinator_water_poured_and_status_summary():
    assert DEFAULT_STATE["water_poured"] is None

    # Disconnected
    assert _sensor({**DEFAULT_STATE}).native_value is None

    # Awake before first 40523 frame
    awake = _AsleepClient()
    awake._sleeping = False
    awake.status = DeviceStatus(is_sleeping=False)
    coord = _full_path_coordinator(awake)
    data = asyncio.run(_tick(coord))
    assert data["water_poured"] is None
    summary = XBloomCoordinator.status_summary(
        SimpleNamespace(mac_address="AA:BB:CC:DD:EE:FF", data=data)
    )
    assert summary["water_poured_ml"] is None

    # Awake after 40523 frame
    awake.status.brewer.water_poured = 35.04
    data = asyncio.run(_tick(coord))
    assert data["water_poured"] == 35.0
    summary = XBloomCoordinator.status_summary(
        SimpleNamespace(mac_address="AA:BB:CC:DD:EE:FF", data=data)
    )
    assert summary["water_poured_ml"] == 35.0

    # Sleeping
    asleep = _AsleepClient()
    asleep.status.brewer.water_poured = 35.04
    sleep_data = asyncio.run(_tick(_full_path_coordinator(asleep)))
    assert sleep_data["state"] == "sleeping"
    assert sleep_data["water_poured"] is None


def test_sensor_metadata_and_translations_contract():
    brewer_info = {"identifiers": {("xb", "brewer_1")}}
    sensor = _sensor({**DEFAULT_STATE, "connected": True, "water_poured": 35.0}, brewer_info)

    assert sensor.native_value == 35.0
    assert sensor.device_class == SensorDeviceClass.VOLUME
    assert sensor.native_unit_of_measurement == UnitOfVolume.MILLILITERS
    assert sensor.suggested_display_precision == 1
    assert sensor.device_info is brewer_info
    assert not hasattr(sensor, "_attr_name")
    assert not hasattr(sensor, "_attr_icon")

    icons_path = Path(__file__).resolve().parent.parent / "custom_components" / "xb" / "icons.json"
    icons = json.loads(icons_path.read_text())
    assert icons["entity"]["sensor"]["water_poured"]["default"] == "mdi:water"
