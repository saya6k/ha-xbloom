"""The recipe dropdowns are filled after the services exist.

The model's setup refreshed the dropdowns before async_setup_entry had
registered the services, so the refresh found nothing to patch and every
recipe dropdown stayed empty (seen live on 2026-12-04 with 11 recipes).
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import custom_components.xb as xb
from custom_components.xb.machine import Capability


def test_dropdowns_refresh_after_services_register(monkeypatch):
    calls: list[str] = []

    async def _model_setup(hass, entry):
        return True

    async def _refresh():
        calls.append("refresh")

    machine = SimpleNamespace(
        capabilities=frozenset({Capability.RECIPES}),
        machine_label="x",
        _async_refresh_recipe_service_schemas=_refresh,
    )
    monkeypatch.setattr(xb, "_model", lambda entry: SimpleNamespace(async_setup_entry=_model_setup))
    monkeypatch.setattr(xb, "get_machine", lambda hass, entry_id: machine)
    monkeypatch.setattr(xb, "register_llm_api", lambda *a: None)
    monkeypatch.setattr(xb, "async_register_services", lambda hass: calls.append("register"))

    assert asyncio.run(xb.async_setup_entry(None, SimpleNamespace(entry_id="e")))
    assert calls == ["register", "refresh"]
