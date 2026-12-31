"""Tests for 2-tier status-refresh coalescing and always_update=False."""
from __future__ import annotations

import asyncio
import struct
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from custom_components.xb.models.j15.ble.client import XBloomClient
from custom_components.xb.models.j15.coordinator import XBloomCoordinator
from custom_components.xb.models.j15.coordinator.connection import ConnectionMixin
from custom_components.xb.models.j15.coordinator.constants import (
    _TELEMETRY_REFRESH_INTERVAL_S,
)
from custom_components.xb.models.j15.coordinator.state import StateMixin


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


def _frame(cmd: int, payload: bytes = b"", *, type_byte: int = 0x01, marker: int = 0xC1) -> bytes:
    total_len = 12 + len(payload)
    return (
        bytes([0x58, 0x02, type_byte])
        + cmd.to_bytes(2, "little")
        + total_len.to_bytes(4, "little")
        + bytes([marker])
        + payload
        + b"\x00\x00"
    )


def _heartbeat(code: int) -> bytes:
    return (
        bytes([0x58, 0x02, 0x07, 0x57, 0x1F, 0x0D, 0x00, 0x00, 0x00, 0xC1])
        + bytes([code])
        + b"\x00\x00"
    )


def _oversized_machine_info_frame(serial: bytes, version: bytes) -> bytes:
    payload = bytearray(60)
    payload[0 : len(serial)] = serial
    payload[19 : 19 + len(version)] = version
    # Bogus oversized length so iter_frames discards it while _scan_for_machine_info recovers it.
    return (
        bytes([0x58, 0x02, 0x07])
        + (40521).to_bytes(2, "little")
        + (99999).to_bytes(4, "little")
        + bytes([0xC1])
        + bytes(payload)
        + b"\x00\x00"
    )


def test_high_rate_telemetry_frames_signal_non_immediate():
    for cmd in (10507, 20501, 40505, 40523):
        client = _client()
        seen: list[bool] = []
        client.on_status_update(lambda _status, immediate, out=seen: out.append(immediate))
        client._on_notification(None, bytearray(_frame(cmd, struct.pack("<f", 10.0))))
        assert seen == [False], f"cmd {cmd} should be non-immediate"


def test_urgent_frames_signal_immediate():
    cases = [
        _heartbeat(0x23),
        _frame(40506),
        _frame(40522, struct.pack("<I", 0)),
        _frame(8009),
        _frame(40521, b"J15A01B4CV030" + b"\xff" * 6 + b"V12.0D.530" + b"\x00" * 30),
    ]
    for raw in cases:
        client = _client()
        seen: list[bool] = []
        client.on_status_update(lambda _status, immediate, out=seen: out.append(immediate))
        client._on_notification(None, bytearray(raw))
        assert seen == [True]


def test_multi_frame_notification_calls_back_once_with_highest_urgency():
    client = _client()
    seen: list[bool] = []
    client.on_status_update(lambda _status, immediate: seen.append(immediate))
    combined = _frame(20501, struct.pack("<f", 100.0)) + _heartbeat(0x23)
    client._on_notification(None, bytearray(combined))
    assert seen == [True]


def test_manual_machine_info_recovery_signals_immediate():
    client = _client()
    seen: list[bool] = []
    client.on_status_update(lambda _status, immediate: seen.append(immediate))
    raw = _oversized_machine_info_frame(b"J15A01B4CV030", b"V12.0D.530")
    client._on_notification(None, bytearray(raw))
    assert client.status.serial_number == "J15A01B4CV030"
    assert seen == [True]


class _FakeHandle:
    def __init__(self, cb) -> None:
        self.cb = cb
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True


class _Harness(ConnectionMixin):
    def __init__(self) -> None:
        self.refreshes = 0
        self.scheduled: list[tuple[float, _FakeHandle]] = []
        self.created_tasks: list[asyncio.Task] = []
        self.refresh_gate: asyncio.Event | None = None
        self.client = SimpleNamespace(is_connected=True)
        self._manual_disconnect = False
        self._machine_info_task = None
        self._calibration_timeout_task = None
        self._status_refresh_handle = None
        self._status_refresh_task = None
        self._status_refresh_rerun = False
        self.hass = SimpleNamespace(
            loop=SimpleNamespace(
                call_later=self._call_later,
                call_soon_threadsafe=lambda fn, *args: fn(*args),
            ),
            async_create_task=self._create_task,
        )

    def _call_later(self, delay: float, cb) -> _FakeHandle:
        handle = _FakeHandle(cb)
        self.scheduled.append((delay, handle))
        return handle

    def _create_task(self, coro) -> asyncio.Task:
        task = asyncio.get_running_loop().create_task(coro)
        self.created_tasks.append(task)
        return task

    def _cancel_calibration_timeout(self) -> None:
        pass

    async def async_refresh(self) -> None:
        self.refreshes += 1
        if self.refresh_gate is not None:
            await self.refresh_gate.wait()


def test_telemetry_burst_coalesces_into_single_timer():
    async def _run() -> None:
        h = _Harness()
        for _ in range(10):
            h._schedule_status_refresh(False)
        assert len(h.scheduled) == 1
        delay, handle = h.scheduled[0]
        assert delay == _TELEMETRY_REFRESH_INTERVAL_S
        assert h.refreshes == 0

        handle.cb()
        await asyncio.gather(*h.created_tasks)
        assert h.refreshes == 1

    asyncio.run(_run())


def test_immediate_refresh_cancels_pending_telemetry_timer():
    async def _run() -> None:
        h = _Harness()
        h._schedule_status_refresh(False)
        _, handle = h.scheduled[0]
        assert not handle.cancelled

        h._schedule_status_refresh(True)
        assert handle.cancelled
        assert h._status_refresh_handle is None

        await asyncio.gather(*h.created_tasks)
        assert h.refreshes == 1

    asyncio.run(_run())


def test_immediate_refresh_during_inflight_task_reruns_once():
    async def _run() -> None:
        h = _Harness()
        h.refresh_gate = asyncio.Event()

        h._schedule_status_refresh(True)
        await asyncio.sleep(0)
        assert h.refreshes == 1
        assert len(h.created_tasks) == 1

        # Multiple urgent triggers while refresh 1 is running coalesce into one rerun.
        h._schedule_status_refresh(True)
        h._schedule_status_refresh(True)
        assert h._status_refresh_rerun is True
        assert len(h.created_tasks) == 1

        h.refresh_gate.set()
        await h.created_tasks[0]
        await asyncio.sleep(0)
        assert len(h.created_tasks) == 2
        await h.created_tasks[1]
        await asyncio.sleep(0)
        assert h.refreshes == 2
        assert h._status_refresh_task is None
        assert h._status_refresh_rerun is False

    asyncio.run(_run())


def test_disconnect_and_unexpected_disconnect_cancel_pending_timer():
    async def _run() -> None:
        h = _Harness()
        h._schedule_status_refresh(False)
        _, handle = h.scheduled[0]

        h._handle_unexpected_disconnect()
        assert handle.cancelled
        assert h._status_refresh_handle is None
        assert h.client is None

        # Re-arm and verify async_disconnect cancels it too.
        h.client = SimpleNamespace(
            is_connected=False,
            disconnect=MagicMock(return_value=asyncio.sleep(0)),
        )
        h._schedule_status_refresh(False)
        _, handle2 = h.scheduled[1]
        await h.async_disconnect()
        assert handle2.cancelled
        assert h._status_refresh_handle is None

    asyncio.run(_run())


def test_coordinator_disables_always_update():
    async def _run() -> None:
        loop = asyncio.get_running_loop()
        hass = SimpleNamespace(
            loop=loop,
            data={},
            config=SimpleNamespace(config_dir="/tmp"),
            config_entries=SimpleNamespace(async_get_entry=lambda _id: None),
        )
        # Patch aiohttp session lookup so coordinator constructs cleanly without full HA.
        import custom_components.xb.models.j15.coordinator as coord_mod

        with (
            patch.object(coord_mod, "async_get_clientsession", return_value=SimpleNamespace()),
            patch.object(coord_mod, "PodLibrary", return_value=SimpleNamespace()),
            patch("homeassistant.helpers.frame.report_usage"),
        ):
            coord = XBloomCoordinator(hass, "AA:BB:CC:DD:EE:FF", "entry-1")

        assert coord.always_update is False
        assert coord._status_refresh_handle is None
        assert coord._status_refresh_task is None
        assert coord._status_refresh_rerun is False

    asyncio.run(_run())


def test_pour_index_changed_calls_update_listeners_directly():
    calls: list[str] = []

    class _StateHarness(StateMixin):
        def __init__(self) -> None:
            self._event_listeners = []
            self._water_shortage = False
            self._pod_prompt_active = False
            self._recipe_complete_sent = False
            self._armed_operation = None
            self._armed_recipe_is_tea = False
            self._armed_recipe_tea_payload = None
            self._active_operation = "recipe"
            self._executing_recipe = True
            self._active_recipe_pours = [
                SimpleNamespace(flow_rate=3.0),
                SimpleNamespace(flow_rate=3.5),
            ]
            self.current_pour_index = 0
            self.flow_rate = 3.0
            self.hass = SimpleNamespace(
                loop=SimpleNamespace(
                    call_soon_threadsafe=lambda fn, *args: fn(*args),
                ),
                async_create_task=lambda coro: calls.append("async_refresh"),
            )

        def async_update_listeners(self) -> None:
            calls.append("async_update_listeners")

    h = _StateHarness()
    h._dispatch_event("notification", "bloom", {"pour_index": 1})
    assert h.current_pour_index == 1
    assert h.flow_rate == 3.5
    assert calls == ["async_update_listeners"]
