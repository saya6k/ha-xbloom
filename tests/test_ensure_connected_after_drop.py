"""A user action reconnects after any drop the user did not ask for.

_async_ensure_connected only reconnected from idle standby, so after the
machine dropped the link (or before the supervisor's backed-off retry) a
grind, pour, brew or cancel failed until the next supervisor tick.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from custom_components.xb.models.j15.coordinator import XBloomCoordinator


def _coordinator(*, manual: bool, idle: bool = False) -> SimpleNamespace:
    return SimpleNamespace(
        client=None,
        _manual_disconnect=manual,
        _idle_disconnected=idle,
        _note_activity=lambda: None,
        async_connect=AsyncMock(return_value=True),
        _check_connected=lambda: False,
    )


def _ensure(coordinator) -> bool:
    return asyncio.run(XBloomCoordinator._async_ensure_connected(coordinator))


def test_unexpected_drop_reconnects_on_demand():
    coordinator = _coordinator(manual=False)
    assert _ensure(coordinator) is True
    coordinator.async_connect.assert_awaited_once()


def test_idle_standby_still_reconnects():
    coordinator = _coordinator(manual=True, idle=True)
    assert _ensure(coordinator) is True
    coordinator.async_connect.assert_awaited_once()


def test_connection_switch_off_is_respected():
    coordinator = _coordinator(manual=True)
    assert _ensure(coordinator) is False
    coordinator.async_connect.assert_not_awaited()
