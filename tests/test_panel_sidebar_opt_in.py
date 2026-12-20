"""The panel's sidebar item is opt-in; the integration's page always opens it.

Registered with ``config_panel_domain`` (frenck/spook's pattern), the panel
gets an "Open" button on Settings → Devices & services → xBloom and takes
over each entry's cog — so the options flow has to be reachable from the
panel itself, and the sidebar item is a stored, panel-wide choice.
"""
from __future__ import annotations

import asyncio
import inspect
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components import frontend
from homeassistant.exceptions import Unauthorized

from custom_components.xb import panel

JS = (
    Path(__file__).resolve().parent.parent
    / "custom_components" / "xb" / "panel" / "frontend" / "xbloom-panel.js"
).read_text()


def _fake_hass(stored):
    store = MagicMock()
    store.async_load = AsyncMock(return_value=stored)
    store.async_save = AsyncMock()
    hass = MagicMock()
    hass.data = {}
    hass.http.async_register_static_paths = AsyncMock()
    hass.async_add_executor_job = AsyncMock(return_value="hash")

    async def register_custom(hass_, **kwargs):
        hass_.data.setdefault(frontend.DATA_PANELS, {})[kwargs["frontend_url_path"]] = (
            SimpleNamespace(
                component_name="custom",
                sidebar_title=kwargs["sidebar_title"],
                sidebar_icon=kwargs["sidebar_icon"],
                config={"_panel_custom": {}},
                require_admin=kwargs["require_admin"],
                config_panel_domain=kwargs["config_panel_domain"],
            )
        )

    return hass, store, register_custom


def _register(stored):
    hass, store, register_custom = _fake_hass(stored)
    with (
        patch.object(panel, "Store", return_value=store),
        patch.object(panel.panel_custom, "async_register_panel", side_effect=register_custom),
        patch.object(panel.frontend, "async_register_built_in_panel") as built_in,
        patch.object(panel.websocket_api, "async_register_command"),
    ):
        asyncio.run(panel.async_register_panel(hass))
    return hass, store, built_in


def test_panel_is_the_integrations_config_panel():
    hass, _, _ = _register(None)
    assert hass.data[frontend.DATA_PANELS]["xbloom"].config_panel_domain == "xb"


@pytest.mark.parametrize(("stored", "shown"), [(None, False), ({"show_in_sidebar": True}, True)])
def test_sidebar_item_follows_the_stored_choice_and_is_off_by_default(stored, shown):
    _, _, built_in = _register(stored)
    kwargs = built_in.call_args.kwargs
    assert kwargs["show_in_sidebar"] is shown
    assert kwargs["update"] is True
    assert kwargs["config_panel_domain"] == "xb"
    # Kept out of the sidebar it keeps its name and icon (quick bar, editor).
    assert built_in.call_args.args[2:] == (panel.PANEL_TITLE, panel.PANEL_ICON)


def test_set_show_in_sidebar_needs_an_admin():
    connection = SimpleNamespace(user=SimpleNamespace(is_admin=False))
    msg = {"id": 1, "type": "xbloom/set_show_in_sidebar", "show_in_sidebar": True}
    with pytest.raises(Unauthorized):
        panel.ws_set_show_in_sidebar(None, connection, msg)


def test_set_show_in_sidebar_saves_and_reregisters():
    hass, store, _ = _register(None)
    connection = MagicMock()
    handler = inspect.unwrap(panel.ws_set_show_in_sidebar)
    with patch.object(panel.frontend, "async_register_built_in_panel") as built_in:
        asyncio.run(handler(hass, connection, {"id": 7, "show_in_sidebar": True}))
    store.async_save.assert_awaited_once_with({"show_in_sidebar": True})
    assert built_in.call_args.kwargs["show_in_sidebar"] is True
    connection.send_result.assert_called_once_with(7, {"show_in_sidebar": True})


def test_failed_save_leaves_the_sidebar_as_it_was():
    hass, store, _ = _register(None)
    store.async_save.side_effect = OSError("disk full")
    handler = inspect.unwrap(panel.ws_set_show_in_sidebar)
    with (
        patch.object(panel.frontend, "async_register_built_in_panel") as built_in,
        pytest.raises(OSError),
    ):
        asyncio.run(handler(hass, MagicMock(), {"id": 1, "show_in_sidebar": True}))
    assert panel._show_in_sidebar(hass) is False
    built_in.assert_not_called()


def test_options_flow_survives_cancel_and_rejections():
    # An answer for a flow abandoned meanwhile is dropped, not resurrected.
    assert "if (this._flow !== flow)" in JS
    # A 400 schema rejection lands on the fields; callApi errors aren't Errors.
    assert "err?.body?.errors" in JS
    assert "err?.error" in JS
    # Loaded one after the other, so the last localize has both categories.
    assert "Promise.all([\n        this._hass.loadBackendTranslation" not in JS
    # The reloading entry is waited for instead of leaving "no machines".
    assert "_reloadAfterOptions(entryId)" in JS


def test_panel_runs_the_options_flow_and_honours_the_cog_link():
    # The cog links to /xbloom?config_entry=<id>; the flow it used to open
    # runs through HA's own options-flow REST API instead.
    assert 'get("config_entry")' in JS
    assert '"config/config_entries/options/flow"' in JS
    assert "config/config_entries/options/flow/${flow.id}" in JS
    assert 'loadBackendTranslation("options", "xb")' in JS
    assert 'type: "xbloom/set_show_in_sidebar"' in JS
