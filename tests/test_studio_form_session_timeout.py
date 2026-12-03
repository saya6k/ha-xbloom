"""The manual Studio form accepts its own session_timeout default.

The field defaulted to 0 ("stay connected") but was bounded at min=10, so
submitting the form as pre-filled failed validation.
"""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, Mock

from custom_components.xb import config_flow
from custom_components.xb.config_flow import XBloomConfigFlow
from custom_components.xb.const import CONF_SESSION_TIMEOUT, DEFAULT_SESSION_TIMEOUT


def test_studio_form_accepts_the_default_session_timeout(monkeypatch):
    # The form pre-fills from a real BLE scan otherwise.
    monkeypatch.setattr(config_flow, "discover_devices", AsyncMock(return_value=[]))
    flow = XBloomConfigFlow()
    flow.hass = Mock()
    flow.context = {}
    result = asyncio.run(flow.async_step_studio())
    validated = result["data_schema"]({"mac_address": "AA:BB:CC:DD:EE:FF"})
    assert validated[CONF_SESSION_TIMEOUT] == DEFAULT_SESSION_TIMEOUT == 0
