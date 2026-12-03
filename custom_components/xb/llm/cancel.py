"""Tool: xbloom__cancel — cancel an armed operation or stop a running one."""

from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm

from custom_components.xb.machine import Capability

from .base import XBloomBaseTool

_LOGGER = logging.getLogger(__name__)


class XBloomCancelTool(XBloomBaseTool):
    """Back out of an armed grind/pour/recipe, or stop a running one."""

    required = frozenset({Capability.CANCEL})
    name = "xbloom__cancel"
    title = "Cancel xBloom"
    annotations = llm.ToolAnnotations(
        read_only=False, destructive=True, idempotent=True, open_world=True
    )
    description = (
        "Cancel whatever the xBloom is doing: back out of an armed "
        "(waiting-to-confirm) grind, pour, or recipe — for example when "
        "the user declines a confirmation after xbloom__grind or "
        "xbloom__pour armed the machine — or stop a grind, pour, or brew "
        "that is already running. Safe to call when nothing is active."
    )
    parameters = vol.Schema({})

    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        try:
            ok = await self.coordinator.async_cancel()
        except Exception as exc:
            _LOGGER.exception("xbloom__cancel failed: %s", exc)
            return llm.ToolResult(
                data={"success": False, "error": f"Cancel failed: {exc!s}"}, error=True
            )
        if not ok:
            # The coordinator logs and swallows BLE failures.
            return llm.ToolResult(
                data={
                    "success": False,
                    "error": "cancel_failed",
                    "instruction": (
                        "Tell the user the xBloom did not respond, so "
                        "it may still be running."
                    ),
                },
                error=True,
            )
        return llm.ToolResult(
            data={
                "success": True,
                "instruction": (
                    "Briefly confirm to the user that the operation was cancelled/stopped."
                ),
            }
        )
