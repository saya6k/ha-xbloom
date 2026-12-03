"""Tare, calibrate and cancel report a failed send instead of success.

The coordinator logs and swallows BLE errors, and these three methods
returned None either way, so the LLM tools always told the user the scale
was zeroed, calibration had started or the brew was stopped.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.xb.llm.calibrate import XBloomCalibrateGrinderTool
from custom_components.xb.llm.cancel import XBloomCancelTool
from custom_components.xb.llm.tare import XBloomTareScaleTool
from tests.machine_fakes import FakeStudio
from tests.test_finish_run_and_pause_gate import _Coordinator
from tests.test_llm_results import call

_TOOLS = [
    (XBloomTareScaleTool, "async_tare_scale"),
    (XBloomCalibrateGrinderTool, "async_calibrate_grinder"),
    (XBloomCancelTool, "async_cancel"),
]


def _studio(method: str, ok: bool) -> FakeStudio:
    return FakeStudio(
        client=SimpleNamespace(is_connected=True),
        **{method: AsyncMock(return_value=ok)},
    )


@pytest.mark.parametrize(("tool", "method"), _TOOLS)
def test_failed_send_is_reported(tool, method):
    result = call(tool(_studio(method, ok=False), None))
    assert result.error
    assert not result.data["success"]


@pytest.mark.parametrize(("tool", "method"), _TOOLS)
def test_successful_send_is_reported(tool, method):
    result = call(tool(_studio(method, ok=True), None))
    assert not result.error
    assert result.data["success"]


def test_cancel_returns_true_when_the_stop_is_sent():
    assert asyncio.run(_Coordinator().async_cancel()) is True


def test_cancel_returns_false_when_disconnected():
    coordinator = _Coordinator()
    coordinator._async_ensure_connected = AsyncMock(return_value=False)
    assert asyncio.run(coordinator.async_cancel()) is False


def test_cancel_returns_false_when_the_send_fails():
    coordinator = _Coordinator()
    coordinator.client.stop_recipe = AsyncMock(side_effect=TimeoutError)
    assert asyncio.run(coordinator.async_cancel()) is False


def test_tare_returns_false_when_disconnected():
    coordinator = _Coordinator()
    coordinator._async_ensure_connected = AsyncMock(return_value=False)
    assert asyncio.run(coordinator.async_tare_scale()) is False
