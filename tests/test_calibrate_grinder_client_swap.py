"""Grinder calibration survives a reconnect and keeps one timeout per run.

The send passed the bound method self.client.async_calibrate_grinder to the
sleep retry, so after a wake that reconnected it called the old client.
The 180s fallback task was untracked: a second run could be ended early by
the first run's timer, and it crashed if the link was gone by then.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from custom_components.xb.models.j15.coordinator import advanced_settings
from custom_components.xb.models.j15.coordinator.advanced_settings import AdvancedSettingsMixin


class _Client:
    def __init__(self) -> None:
        self.calls = 0
        self.status = SimpleNamespace(is_calibrating_grinder=False)
        self.events: list[str] = []

    async def async_calibrate_grinder(self) -> None:
        self.calls += 1

    def is_calibrating_grinder(self) -> bool:
        return self.status.is_calibrating_grinder

    def _fire_event(self, category, event_type, attrs=None) -> None:
        self.events.append(event_type)


class _Hass:
    def async_create_task(self, coro):
        return asyncio.get_running_loop().create_task(coro)


class _Coordinator(AdvancedSettingsMixin):
    def __init__(self) -> None:
        self.hass = _Hass()
        self.client = _Client()
        self._calibration_timeout_task = None

    async def _async_ensure_connected(self) -> bool:
        return True

    async def async_refresh(self) -> None:
        pass


def test_retry_after_a_reconnect_uses_the_new_client():
    coordinator = _Coordinator()
    old, new = coordinator.client, _Client()

    async def _retry(action):
        coordinator.client = new  # a wake reconnected before the send
        return await action()

    coordinator._async_retry_while_sleeping = _retry

    async def _run():
        assert await coordinator.async_calibrate_grinder() is True
        coordinator._cancel_calibration_timeout()

    asyncio.run(_run())
    assert (old.calls, new.calls) == (0, 1)


def test_a_new_run_cancels_the_previous_timeout(monkeypatch):
    coordinator = _Coordinator()

    async def _retry(action):
        return await action()

    coordinator._async_retry_while_sleeping = _retry

    async def _run():
        await coordinator.async_calibrate_grinder()
        first = coordinator._calibration_timeout_task
        await coordinator.async_calibrate_grinder()
        await asyncio.sleep(0)
        assert first.cancelled()
        coordinator._cancel_calibration_timeout()

    asyncio.run(_run())


def test_timeout_after_the_link_is_gone_does_not_raise(monkeypatch):
    async def _no_sleep(_):
        return None

    monkeypatch.setattr(advanced_settings.asyncio, "sleep", _no_sleep)
    coordinator = _Coordinator()
    coordinator.client = None
    asyncio.run(coordinator._async_calibration_timeout_fallback())
