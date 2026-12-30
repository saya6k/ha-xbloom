"""Sidebar panel — a self-contained management UI modeled on the official app.

The panel is a single, build-free web component (``frontend/xbloom-panel.js``)
served from this package. It reads live state straight from the entities
and acts through the existing entities/services, so the only backend it
needs is a few websocket commands: ``xbloom/machines``, which hands it each
machine's entity map plus the full recipe store (``list_recipes`` only
returns summaries — the editor needs the pours), ``xbloom/cloud_search``, a
paged collective-hub search, and ``xbloom/pods*`` for the pod library
(list, save one of a pod's recipes, forget a pod).

Registered once from ``async_setup`` — the panel is global, not per entry;
it lists every configured machine and lets the user switch between them.
It opens from Settings → Devices & services → xBloom; a sidebar item is
opt-in, switched from the panel's own Settings tab.
It knows machines only through ``machine.py``: each one's ``capabilities``
are sent along, and the frontend shows only the tabs and controls they
cover.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta
from pathlib import Path
from typing import Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.http import KEY_HASS, HomeAssistantView
from homeassistant.helpers.storage import Store

from ..const import CONF_STORE_REGION, DOMAIN
from ..machine import Capability, get_machine, machines
from ..recipes.schema import find_recipe
from .stores import STORE_REGIONS, STORES, effective_region, region_for_country

PANEL_URL_PATH = "xbloom"
PANEL_ICON = "mdi:coffee-maker"
PANEL_TITLE = "xBloom"
_WEBCOMPONENT = "xbloom-panel"
_STATIC_URL = "/xbloom_static"
_FRONTEND_DIR = Path(__file__).parent / "frontend"
_PANEL_FILE = "xbloom-panel.js"
_BRAND_DIR = Path(__file__).parent.parent / "brand"
# Panel-wide settings (the panel is global, not per entry): whether it has
# a sidebar item. Off by default — the integration's page opens it anyway.
_SETTINGS_KEY = f"{DOMAIN}.panel"
_SETTINGS_VERSION = 1
_DATA_SETTINGS = f"{DOMAIN}_panel_settings"
SETTING_SHOW_IN_SIDEBAR = "show_in_sidebar"
# How long a signed photo URL stays valid, and how long the browser caches it.
_PHOTO_URL_TTL = timedelta(days=1)


class MachinePhotoView(HomeAssistantView):
    """The machine photo the panel shows, served from HA's own cache (the
    model's ``async_read_photo``) so it loads without internet access."""

    url = "/api/xbloom/machine_photo/{entry_id}"
    name = "api:xbloom:machine_photo"
    # An <img> can't send a bearer token, so the panel gets a signed URL
    # (_photo_url) and HA's auth middleware checks its authSig instead.
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        hass: HomeAssistant = request.app[KEY_HASS]
        machine = get_machine(hass, entry_id, Capability.PHOTO)
        if machine is None:
            return web.Response(status=404)
        photo = await machine.async_read_photo()
        if photo is None:
            return web.Response(status=404)
        data, content_type = photo
        # The URL carries a version key (_photo_url), so a day is safe.
        return web.Response(
            body=data, content_type=content_type,
            headers={"Cache-Control": "private, max-age=86400"},
        )


def _photo_url(hass: HomeAssistant, entry_id: str, machine: Any) -> str:
    """The panel's signed photo URL; the query changes when a newer server
    cover is cached, so the browser doesn't keep showing the older one.

    Signed for the websocket caller and valid as long as the browser caches
    the photo, so a re-render of a long-open panel still hits the cache."""
    return async_sign_path(
        hass,
        f"{MachinePhotoView.url.format(entry_id=entry_id)}?v={machine.photo_version}",
        _PHOTO_URL_TTL,
    )


def _file_hash(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:10]


async def async_register_panel(hass: HomeAssistant) -> None:
    """Serve the panel bundle, add the sidebar entry and its websocket API."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(_STATIC_URL, str(_FRONTEND_DIR), cache_headers=False),
            # The panel header uses the integration's own wordmark.
            StaticPathConfig("/xbloom_brand", str(_BRAND_DIR), cache_headers=True),
        ]
    )
    # Content hash as a cache-buster — the manifest version is 0.0.0 in
    # the repo, so it can't tell two builds of the panel apart.
    version = await hass.async_add_executor_job(_file_hash, _FRONTEND_DIR / _PANEL_FILE)
    store: Store[dict[str, Any]] = Store(hass, _SETTINGS_VERSION, _SETTINGS_KEY)
    hass.data[_DATA_SETTINGS] = {"store": store, **(await store.async_load() or {})}
    # config_panel_domain puts an "Open xBloom" button on the integration's
    # page and points each entry's cog at the panel (frenck/spook's pattern);
    # the options flow is then reached from the panel's Settings tab.
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=_WEBCOMPONENT,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        module_url=f"{_STATIC_URL}/{_PANEL_FILE}?v={version}",
        require_admin=False,
        config_panel_domain=DOMAIN,
    )
    _async_apply_sidebar(hass)
    hass.http.register_view(MachinePhotoView())
    websocket_api.async_register_command(hass, ws_machines)
    websocket_api.async_register_command(hass, ws_cloud_search)
    websocket_api.async_register_command(hass, ws_cloud_detail)
    websocket_api.async_register_command(hass, ws_set_store_region)
    websocket_api.async_register_command(hass, ws_pods)
    websocket_api.async_register_command(hass, ws_pod_save_recipe)
    websocket_api.async_register_command(hass, ws_pod_delete)
    websocket_api.async_register_command(hass, ws_pod_refresh)
    websocket_api.async_register_command(hass, ws_set_show_in_sidebar)


def _show_in_sidebar(hass: HomeAssistant) -> bool:
    return bool(hass.data.get(_DATA_SETTINGS, {}).get(SETTING_SHOW_IN_SIDEBAR, False))


@callback
def _async_apply_sidebar(hass: HomeAssistant) -> None:
    """Re-register the panel with the stored sidebar choice.

    ``panel_custom`` can't pass ``show_in_sidebar``, so the panel it made is
    registered again over itself with only that changed. Kept out of the
    sidebar it still keeps its title and icon, for the quick bar and the
    sidebar editor.
    """
    panel = hass.data[frontend.DATA_PANELS][PANEL_URL_PATH]
    frontend.async_register_built_in_panel(
        hass,
        panel.component_name,
        panel.sidebar_title,
        panel.sidebar_icon,
        frontend_url_path=PANEL_URL_PATH,
        config=panel.config,
        require_admin=panel.require_admin,
        config_panel_domain=panel.config_panel_domain,
        show_in_sidebar=_show_in_sidebar(hass),
        update=True,
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "xbloom/set_show_in_sidebar",
        vol.Required(SETTING_SHOW_IN_SIDEBAR): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_show_in_sidebar(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Add the panel to the sidebar, or take it out (for every user)."""
    settings = hass.data[_DATA_SETTINGS]
    saved = {k: v for k, v in settings.items() if k != "store"}
    saved[SETTING_SHOW_IN_SIDEBAR] = msg[SETTING_SHOW_IN_SIDEBAR]
    # Saved first, so a failed write leaves the sidebar as it was.
    await settings["store"].async_save(saved)
    settings.update(saved)
    _async_apply_sidebar(hass)
    connection.send_result(msg["id"], {SETTING_SHOW_IN_SIDEBAR: _show_in_sidebar(hass)})


def _machine_payload(hass: HomeAssistant, entry_id: str, machine: Any) -> dict:
    entry = hass.config_entries.async_get_entry(entry_id)
    caps = machine.capabilities
    # "<domain>.<translation_key>" -> entity_id, so the panel never has to
    # guess (or hardcode) entity ids the user may have renamed.
    entities = {
        f"{ent.domain}.{ent.translation_key}": ent.entity_id
        for ent in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        if ent.translation_key and not ent.disabled_by
    }
    # A model whose entities use other translation keys maps the panel's
    # generic keys onto its own (e.g. "number.volume" -> "number.j20_volume").
    for generic, own in getattr(machine, "panel_entity_aliases", {}).items():
        if own in entities:
            entities.setdefault(generic, entities[own])
    payload = {
        "entry_id": entry_id,
        "title": entry.title if entry else machine.machine_label,
        # What the header shows: the device name ("xBloom Studio 4CV030")
        # when the model has one, else the entry title.
        "name": getattr(machine, "machine_name", None)
        or (entry.title if entry else machine.machine_label),
        "mac": machine.machine_label,
        "serial": getattr(machine, "machine_serial", None),
        "capabilities": sorted(caps),
        # Whether the grind/pour/recipe buttons arm first and start on a
        # second press (the Studio) or act on the first press.
        "arm_buttons": bool(getattr(machine, "arming_buttons", False)),
        # Its "ready" state means ready to brew, not finished (the Original).
        "ready_is_idle": bool(getattr(machine, "ready_is_idle", False)),
        # The panel's descaling how-to for a model without a scale (the
        # Studio's comes with its scale-calibration guide).
        "descale_guide": getattr(machine, "descale_guide", None),
        "entities": entities,
        "recipes": [],
        "selected_recipe": None,
        "easy_slots": {},
        "cloud_login": False,
        "detected_color": None,
        "photo_url": None,
        # The machine's own display unit (g/oz/ml) — the scale sensor is
        # always grams, so the panel converts to match the machine screen.
        "weight_unit": getattr(machine, "_weight_unit", "g"),
        "grind_micron": (
            list(micron)
            if (micron := getattr(getattr(machine, "limits", None), "grind_micron", None))
            else None
        ),
        **_store_payload(hass, entry),
    }
    if Capability.RECIPES in caps:
        payload["recipes"] = [
            {**recipe, "name": name}
            for name, recipe in (machine.recipes or {}).items()
            if isinstance(recipe, dict)
        ]
        payload["selected_recipe"] = machine.selected_recipe
        payload["cloud_login"] = machine.cloud_login_configured
    if Capability.EASY_SLOTS in caps:
        payload["easy_slots"] = {
            letter: machine.easy_slot_contents(letter) for letter in ("A", "B", "C")
        }
    if Capability.PHOTO in caps:
        # None when the code is unknown — the panel falls back to black.
        payload["detected_color"] = machine.detected_color
        # Served by HA from its own cache — the server cover for the serial
        # when one is cached, else the store photo for its colour.
        payload["photo_url"] = _photo_url(hass, entry_id, machine)
    return payload


def _store_payload(hass: HomeAssistant, entry: Any) -> dict:
    """The panel's store region: the user's choice or, by default, the one
    Home Assistant's country implies (the app's own region rule)."""
    setting = entry.options.get(CONF_STORE_REGION) if entry else None
    region = effective_region(setting, hass.config.country)
    return {
        "store_region_setting": setting if setting in STORE_REGIONS else "auto",
        "store_region": region,
        "store_auto_region": region_for_country(hass.config.country),
        "store": STORES[region],
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): "xbloom/set_store_region",
        vol.Required("entry_id"): str,
        # "auto" follows Home Assistant's country.
        vol.Required("region"): vol.In(("auto", *STORE_REGIONS)),
    }
)
# It writes the config entry's options, which only admins may change.
@websocket_api.require_admin
@callback
def ws_set_store_region(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Save which XBloom web store the panel's shop links open."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], "not_found", "No xBloom machine with that entry id.")
        return
    options = {k: v for k, v in entry.options.items() if k != CONF_STORE_REGION}
    if msg["region"] != "auto":
        options[CONF_STORE_REGION] = msg["region"]
    hass.config_entries.async_update_entry(entry, options=options)
    connection.send_result(msg["id"], _store_payload(hass, entry))


@websocket_api.websocket_command({vol.Required("type"): "xbloom/machines"})
@callback
def ws_machines(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Every configured machine with its capabilities, entity map and (for
    recipe-capable models) full recipe store."""
    payloads = [
        _machine_payload(hass, entry_id, machine)
        for entry_id, machine in machines(hass).items()
    ]
    connection.send_result(
        msg["id"], {"machines": payloads, SETTING_SHOW_IN_SIDEBAR: _show_in_sidebar(hass)}
    )


def _coordinator(hass: HomeAssistant, entry_id: str, capability: Capability) -> Any | None:
    """The machine for a websocket call, if it has the capability the call needs."""
    return get_machine(hass, entry_id, capability)


@websocket_api.websocket_command(
    {vol.Required("type"): "xbloom/pods", vol.Required("entry_id"): str}
)
@callback
def ws_pods(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """The machine's pod library — every pod scanned, newest first."""
    coordinator = _coordinator(hass, msg["entry_id"], Capability.PODS)
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "No xBloom machine with that entry id.")
        return
    connection.send_result(msg["id"], {"pods": coordinator.pod_library.pods()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "xbloom/pods/save_recipe",
        vol.Required("entry_id"): str,
        vol.Required("xid"): str,
        vol.Required("index"): vol.All(int, vol.Range(min=0)),
    }
)
@callback
def ws_pod_save_recipe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Save one of a pod's recipes to the local recipes ("save to my recipes")."""
    coordinator = _coordinator(hass, msg["entry_id"], Capability.PODS)
    if coordinator is not None and Capability.RECIPES not in coordinator.capabilities:
        coordinator = None
    pod = coordinator.pod_library.get(msg["xid"]) if coordinator else None
    recipes = (pod or {}).get("recipes") or []
    if msg["index"] >= len(recipes):
        connection.send_error(msg["id"], "not_found", "No such pod recipe.")
        return
    recipe = recipes[msg["index"]]
    added = coordinator.save_pod_recipes([recipe])
    # Already saved earlier: report the local copy's name instead.
    existing = find_recipe(coordinator.recipes or {}, recipe.get("share_url") or "")
    name = added[0] if added else (existing[0] if existing else recipe.get("name"))
    connection.send_result(msg["id"], {"name": name, "added": bool(added)})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "xbloom/pods/refresh",
        vol.Required("entry_id"): str,
        vol.Required("xid"): str,
    }
)
@websocket_api.async_response
async def ws_pod_refresh(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Retry the cloud lookup for a pod scanned while it failed."""
    coordinator = _coordinator(hass, msg["entry_id"], Capability.PODS)
    if coordinator is None or coordinator.pod_library.get(msg["xid"]) is None:
        connection.send_error(msg["id"], "not_found", "No such pod.")
        return
    detail = await coordinator._async_lookup_pod(msg["xid"])
    updated = await coordinator.pod_library.async_update_detail(msg["xid"], detail)
    connection.send_result(msg["id"], {"updated": updated})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "xbloom/pods/delete",
        vol.Required("entry_id"): str,
        vol.Required("xid"): str,
    }
)
@websocket_api.async_response
async def ws_pod_delete(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Forget a pod (its saved recipes, if any, stay)."""
    coordinator = _coordinator(hass, msg["entry_id"], Capability.PODS)
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "No xBloom machine with that entry id.")
        return
    connection.send_result(
        msg["id"], {"deleted": await coordinator.pod_library.async_delete(msg["xid"])}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "xbloom/cloud_detail",
        vol.Required("entry_id"): str,
        vol.Required("community_recipe_id"): vol.All(int, vol.Range(min=1)),
    }
)
@websocket_api.async_response
async def ws_cloud_detail(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """A hub recipe's detail page, plus the store link for an official one."""
    coordinator = _coordinator(hass, msg["entry_id"], Capability.RECIPES)
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "No xBloom machine with that entry id.")
        return
    client = coordinator.cloud_client
    detail = await client.fetch_collective_detail(msg["community_recipe_id"])
    if detail is None:
        connection.send_error(msg["id"], "fetch_failed", "Could not load that recipe from the hub.")
        return
    store = _store_payload(hass, hass.config_entries.async_get_entry(msg["entry_id"]))
    # Product-level links only exist for xbloom.com (see stores.py); the
    # Korean and Chinese stores get a link to their xPod page / home.
    if store["store_region"] == "global":
        if detail.get("official"):
            detail["product_url"] = await client.find_store_product(detail.get("name"))
    else:
        detail["store_url"] = store["store"]["pods"]
    detail["store_region"] = store["store_region"]
    connection.send_result(msg["id"], detail)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "xbloom/cloud_search",
        vol.Required("entry_id"): str,
        vol.Optional("keyword"): str,
        vol.Optional("category"): vol.In(["coffee", "tea"]),
        vol.Optional("src"): vol.In(["official", "user"]),
        vol.Optional("sort", default="likes"): vol.In(["date", "likes", "downloads"]),
        vol.Optional("page", default=1): vol.All(int, vol.Range(min=1)),
    }
)
@websocket_api.async_response
async def ws_cloud_search(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Search the public collective hub, one page at a time.

    The ``cloud_search_collective_recipes`` service only returns the first
    page; the panel's "load more" needs ``page``. Importing a result goes
    through the regular ``cloud_import_recipe`` service.
    """
    coordinator = _coordinator(hass, msg["entry_id"], Capability.RECIPES)
    if coordinator is None:
        connection.send_error(msg["id"], "not_found", "No xBloom machine with that entry id.")
        return
    result = await coordinator.async_search_collective_recipes(
        keyword=msg.get("keyword") or None,
        category=msg.get("category"),
        src=msg.get("src"),
        sort=msg["sort"],
        sort_direction="desc",
        page=msg["page"],
    )
    if not result.get("success"):
        connection.send_error(msg["id"], "search_failed", result.get("message", "Search failed."))
        return
    connection.send_result(
        msg["id"],
        {
            "recipes": result["list"],
            "page": result.get("page_index") or msg["page"],
            "total_page": result.get("total_page") or 1,
            "total": result.get("total"),
        },
    )
