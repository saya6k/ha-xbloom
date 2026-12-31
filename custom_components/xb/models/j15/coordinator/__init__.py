"""XBloomCoordinator — manages BLE lifecycle and state.

Package split from a single ~2900-line coordinator.py (Phase 3 of the
de-vendoring refactor, structural only — see
adr/001-clean-room-reimplementation-of-xbloom-ble.md). Composed via mixins
so every method body carried over unchanged from the original file; this
module defines only ``__init__`` and the handful of methods too small to
warrant their own module (connectivity check, device-registry properties).

- ``connection.py`` — connect/disconnect, reconnect supervisor, silence
  watchdog, mode switching, display-unit/water-source sync.
- ``state.py`` — the ``DataUpdateCoordinator`` contract (state derivation)
  and BLE event dispatch.
- ``recipes.py`` — recipe selection/execution, Easy Mode slot writes (the
  model-agnostic store is ``recipes.store.RecipeStoreMixin``).
- ``advanced_settings.py`` — pour radius / vibration amplitude / display
  brightness / grinder calibration.
- ``operations.py`` — manual grind/pour/tare and pause/resume/cancel.

The composed ``XBloomCoordinator`` class is still the single object every
entity/service/LLM tool imports and calls — its public method surface is
unchanged from the pre-split file.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import ChildDeviceInfo, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from custom_components.xb.cloud.client import XBloomCloudClient
from custom_components.xb.const import (
    DEFAULT_MODE,
    DEFAULT_SESSION_TIMEOUT,
    DEFAULT_TEMP_UNIT,
    DEFAULT_WATER_SOURCE,
    DEFAULT_WEIGHT_UNIT,
    DOMAIN,
)
from custom_components.xb.machine import Capability, ManualLimits
from custom_components.xb.models.j15.ble.client import XBloomClient
from custom_components.xb.models.j15.machine_color import color_code, color_from_serial
from custom_components.xb.models.j15.machine_photo import async_read_photo
from custom_components.xb.pods import PodLibrary
from custom_components.xb.recipes.store import RecipeStoreMixin

from .advanced_settings import AdvancedSettingsMixin
from .connection import ConnectionMixin

# Re-exported for backward-compatible imports — other modules import these
# names via `from .coordinator import X` (now a package, same import path).
from .constants import (  # noqa: F401
    DEFAULT_STATE,
    MIN_FIRMWARE_EASY_MODE,
    MIN_FIRMWARE_TEA,
    POUR_PATTERN_OPTIONS,
    TEMP_UNIT_OPTIONS,
    WATER_SOURCE_DIRECT,
    WATER_SOURCE_OPTIONS,
    WATER_SOURCE_TANK,
    WEIGHT_UNIT_OPTIONS,
    _firmware_at_least,
    _firmware_build,
    _pour_radius_level_to_raw,
    _vibration_level_to_raw,
)
from .operations import OperationsMixin
from .recipes import RecipesMixin
from .state import StateMixin

_LOGGER = logging.getLogger(__name__)


_ADVERTISED_NAME = re.compile(r"^XBLOOM[ _-]?([A-Z0-9]{6})$", re.IGNORECASE)


def serial_suffix_from_name(name: str | None) -> str | None:
    """"XBLOOM 4CV030" (the Studio's Bluetooth name) → "4CV030"."""
    if name and (match := _ADVERTISED_NAME.match(name.strip())):
        return match.group(1).upper()
    return None


class XBloomCoordinator(
    ConnectionMixin,
    StateMixin,
    RecipesMixin,
    RecipeStoreMixin,
    AdvancedSettingsMixin,
    OperationsMixin,
    DataUpdateCoordinator[dict[str, Any]],
):
    """Coordinate data updates from XBloom via BLE."""

    # machine.Machine — the Studio supports every shared feature.
    capabilities = frozenset(Capability)
    # Its grind/pour/recipe buttons arm on the first press (panel hint).
    arming_buttons = True
    # Mirrors the number entities and the LLM tools' historical bounds; the
    # 96 °C setpoint is the slider's BP end, sent as the 98 °C constant.
    limits = ManualLimits(
        grind_size=(1, 80),
        temperature_c=(40, 95),
        boiling_c=96,
        volume_ml=(10, 500),
        rpm=(60, 120),
        flow_rate=(3.0, 3.5),
        grind_guide=(
            ("Turkish", 0, 3), ("Espresso", 0, 18), ("Moka Pot", 17, 44),
            ("Filter Coffee Machine", 12, 66), ("Aeropress", 13, 71),
            ("Siphon", 18, 57), ("V60", 21, 47), ("Pour Over", 22, 68),
            ("Steep-and-release", 25, 59), ("Cupping", 26, 61),
            ("French Press", 47, 80), ("Cold Brew", 58, 80), ("Cold Drip", 59, 80),
        ),
        grind_micron=(180.0, 11.013),
    )
    unreachable_hint = (
        "Tell the user the xBloom could not be reached over Bluetooth. Ask "
        "them to check the machine is powered on and in range."
    )

    def __init__(
        self,
        hass: HomeAssistant,
        mac_address: str,
        entry_id: str,
        update_interval: int = 5,
        initial_water_source: int = DEFAULT_WATER_SOURCE,
        initial_mode: str = DEFAULT_MODE,
        initial_weight_unit: str = DEFAULT_WEIGHT_UNIT,
        initial_temp_unit: str = DEFAULT_TEMP_UNIT,
        session_timeout: int = DEFAULT_SESSION_TIMEOUT,
        cloud_email: str | None = None,
        cloud_password: str | None = None,
        serial_suffix: str | None = None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=update_interval),
            always_update=False,
        )
        self.mac_address = mac_address
        self.serial_suffix = serial_suffix
        self.entry_id = entry_id
        self.parent_device_id: str | None = None
        self.client: XBloomClient | None = None
        self._connect_lock = asyncio.Lock()
        self._machine_info_task: asyncio.Task | None = None
        self._calibration_timeout_task: asyncio.Task | None = None

        # Cloud account (recipe sync) — entirely optional. The client is
        # always constructed (fetch_shared_recipe needs no login at all),
        # but authenticated calls (search/create/edit/delete, added later)
        # must check ``cloud_login_configured`` first and fail gracefully
        # rather than assume credentials exist.
        self._cloud_email = cloud_email
        self._cloud_password = cloud_password
        self.cloud_client = XBloomCloudClient(async_get_clientsession(hass))
        # Server-assigned machine photo (tuMachineCover) cached this run —
        # see _async_refresh_machine_photos. (colour code, version, fetched at).
        self._machine_cover: tuple[str, int, float] | None = None
        # Scanned pods (panel data, not recipes) — loaded in async_setup_entry.
        self.pod_library = PodLibrary(hass, entry_id)

        # Merged recipe view (name → dict) — YAML < entry.options; see
        # _rebuild_recipes. The options layer (the local store) is the
        # source of truth; the cloud is only consulted by the one-time
        # seed (async_seed_recipes) and the explicit import/export
        # services.
        self.recipes: dict[str, dict] = {}
        self.selected_recipe: str | None = None

        # Slider/parameter values stored here; entities read & write these
        self.grind_size: int = 50
        self.rpm: int = 80
        self.temperature: int = 93
        # Manual/standalone pour ONLY — recipes carry per-pour volumes.
        # 250 matches the machine's own pour-page default (hardware
        # 2026-07-20: the 9001 entry snapshot).
        self.volume: int = 250
        self.flow_rate: float = 3.0
        # Pour pattern for MANUAL POUR only (0=center, 1=circular, 2=spiral).
        # Default matches the app's per-pour default (center). Recipe
        # execution uses each pour's own pattern from the YAML.
        self.pour_pattern: int = 0
        # sensor.live_grind_size's held value — only updated while a grind
        # actually runs (see state._tracked_live_grind_size).
        self._live_grind_size: int | None = None

        # Recipe-execution pour tracking, so sensor.xbloom_flow_rate can
        # report the *current* pour's flow rate instead of a fixed manual
        # setpoint — recipes vary it per pour (see default_recipes.py).
        # Populated by async_execute_recipe(); advanced live by each
        # RD_BLOOM ("bloom") notification's pour_index (see
        # ble/client.py/_dispatch_event below). Cleared on recipe completion
        # or cancel, at which point self.flow_rate reverts to being the
        # manual-pour setpoint again.
        self._executing_recipe: bool = False
        self._active_recipe_pours: list | None = None
        self.current_pour_index: int | None = None

        # Water source for MANUAL POUR only (0=tank, 1=direct).
        # Loaded from entry.options so it survives HA restarts.
        # Recipe execution (APP_RECIPE_EXECUTE) does NOT use this value.
        self.water_source: int = initial_water_source

        # Machine operating mode ("pro" / "easy").  Persisted in entry.options
        # so the user's preference survives restarts and reconnects.
        self._mode: str = initial_mode

        # Machine display units (config_flow's Settings step only — see
        # WEIGHT_UNIT_OPTIONS/TEMP_UNIT_OPTIONS). Only pushed to the machine
        # (_apply_unit_preferences) for the keys sitting in
        # _pending_unit_pushes — see that set's own comment for why this
        # isn't unconditional per connection anymore.
        self._weight_unit: str = initial_weight_unit
        self._temp_unit: str = initial_temp_unit

        # Option keys (CONF_WEIGHT_UNIT/CONF_TEMP_UNIT/CONF_WATER_SOURCE)
        # whose machine-side SET command still has to go out, filled by a
        # config_flow Settings-step change (connection.py's
        # _handle_unit_options_change) and emptied as each send lands.
        # async_connect() pushes whatever is still in here.
        #
        # Deliberately NOT filled on every connect: the official app
        # (decompiled 2026-07-18, MachineJ15Fragment) only ever sends the
        # 8005/8010/4508 SET commands from an explicit button tap in its own
        # Settings screen, never automatically on connect — hardware-reported
        # that unconditionally resending them on every reconnect (the
        # behavior before that) made the machine's own unit-settings screen
        # pop up first on every single reconnect, since receiving those SET
        # commands is indistinguishable to the firmware from a user tapping
        # that screen's buttons.
        #
        # Per key rather than one dirty flag for the same reason
        # (hardware-reported 2026-08-24): pushing all three whenever any one
        # of them changed sent the user through the machine's whole settings
        # wizard, starting at the weight-unit page, for what was only a
        # water-source change.
        self._pending_unit_pushes: set[str] = set()

        # Single-flight gate for _apply_unit_preferences. Its two call
        # sites (async_connect and _async_push_unit_preferences) are both
        # reachable concurrently, and one push takes seconds — an ACK per
        # key plus _SETTINGS_PAGE_SETTLE_S before its 8022. Unserialized,
        # a second change landing in that window sends its SET back-to-back
        # with the first push's 8022 (the documented dropped-second-command
        # quirk) or re-sends a key the first push hasn't discarded yet.
        self._unit_push_lock = asyncio.Lock()

        # Event entity callbacks registered by event.py entities.
        # List (not set) so ordering is preserved; guarded by _event_lock.
        self._event_listeners: list[Callable[[str, str, dict], None]] = []

        # Track last-known device info so we can update the device registry
        # when MachineInfo notification arrives (possibly well after first setup).
        self._last_serial: str = ""
        self._last_version: str = ""

        # Water shortage is event-driven: firmwares that never emit
        # RD_MachineInfo also leave _status.water_level_ok at the dataclass
        # default (False) forever, which would show a permanent "problem".
        # Instead, default to "no shortage" and flip True only when the
        # machine actually fires RD_ErrorLackOfWater. Cleared by the next
        # successful brew/pour notification.
        self._water_shortage: bool = False

        # Whether the machine is currently showing its own local "start
        # this pod?" prompt (RD_Pods/pod_detected, cmd 40501) — nothing has
        # been armed/executed yet. async_cancel() branches on this to send
        # the one command (8017/quitRecipeStart) the official app itself
        # uses to dismiss that exact prompt, instead of the heavier
        # stop/quit sequence meant for an in-progress recipe.
        self._pod_prompt_active: bool = False
        self._recipe_complete_sent: bool = False

        # Which kind of operation is currently running, if any — one of
        # "recipe" / "manual_grind" / "manual_pour" / None. Lets
        # async_pause_resume()/async_cancel() target the right underlying
        # command family: a manual grind/pour started via async_grind()/
        # async_pour() must use the GrinderController/BrewerController's
        # own pause/restart/stop (cmds 8018/8020/3505 grinder,
        # 8019/8021/4507 brewer — decompile-confirmed real),
        # not the whole-recipe 40518/40524/40519 family, which only applies
        # to an actual recipe execution. Cleared in _dispatch_event() on
        # the matching completion event.
        self._active_operation: str | None = None

        # Two-stage arm/confirm manual button flow (2026-07-18) — a first
        # button press queues the operation on the machine (enter grinder/
        # pour mode, or queue a recipe) without starting anything
        # irreversible, giving the user time to place a cup etc.; a second
        # press on the SAME button sends the actual go/start command.
        # Used by the HA buttons (button.py) and the grind/pour/
        # execute_recipe LLM tools, whose first call arms and whose
        # confirmed=true call starts — the execute_recipe /
        # execute_tea_recipe services and async_grind()/async_pour() still
        # act in one call. One of "grind" /
        # "pour" / "recipe" / None. No timeout: stays armed until confirmed
        # or cancelled (async_cancel() sends the per-operation quit command
        # matching whichever machine screen the arm press opened).
        # sensor.state surfaces "recipe" as "armed_recipe"; for grind/pour
        # the telemetry-driven "standalone_grind"/"standalone_pour" states
        # (from status.screen, T4 2026-07-20) cover the armed page, with
        # this flag as the no-screen-reported fallback (see
        # state._derive_state_string) — so the user knows a second press
        # is needed.
        self._armed_operation: str | None = None
        # Only meaningful while _armed_operation == "recipe" — which go
        # command async_confirm_recipe() must send, and (tea only) the
        # exact payload bytes 4512 must re-send (brewing.async_confirm_recipe
        # can't rebuild them itself; the firmware expects the identical
        # bytes from the matching 4513).
        self._armed_recipe_is_tea: bool = False
        self._armed_recipe_tea_payload: bytes | None = None

        # Set just before a user/HA-initiated disconnect so
        # _handle_unexpected_disconnect() can tell it apart from the
        # machine dropping the link on its own (observed on Easy<->Pro
        # mode switches) and skip reconnecting in the former case.
        self._manual_disconnect: bool = False

        # Guards against the silence watchdog spawning a second overlapping
        # _async_drop_stale_link() task if it fires again on a later poll
        # tick while the first one is still mid-teardown (disconnect() is
        # awaited, so self.client briefly still reports connected).
        self._force_reconnect_pending: bool = False

        # Idle standby (2026-07-19). The official app never holds an
        # unattended BLE link: AppDeviceManager's 5s poll loop only
        # supervises and reconnects while the app is in the FOREGROUND
        # (it returns early when resumeTime < pauseTime), and its own
        # "heart check" answer to a quiet link is disconnect(), not a
        # reconnect (decompiled 2026-07-19 — see project memory). This
        # integration used to hold the link 24/7 and defend it with an
        # immediate-reconnect watchdog; a machine left connected overnight
        # locked up hard enough to need a power cycle. So: after
        # ``_session_timeout`` seconds with nothing happening, drop the
        # link and stay down (``_idle_disconnected`` suppresses the
        # reconnect supervisor) until the user actually wants the machine
        # again — any coordinator action reconnects on demand via
        # ``_async_ensure_connected()``, as does the connection switch.
        # 0 disables the whole behavior and restores the always-on link.
        self._session_timeout: int = session_timeout
        self._idle_disconnected: bool = False
        self._last_activity_monotonic: float = time.monotonic()
        # Same overlap guard as _force_reconnect_pending, for the standby
        # drop's own awaited teardown.
        self._idle_standby_pending: bool = False
        # Consecutive failed connects, and the monotonic time before which
        # the reconnect supervisor should not try again (see
        # _RECONNECT_BACKOFF_BASE_S).
        self._reconnect_failures: int = 0
        self._reconnect_blocked_until: float = 0.0

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _check_connected(self) -> bool:
        if not self.client or not self.client.is_connected:
            _LOGGER.warning("Action requested but XBloom is not connected")
            return False
        return True

    def _note_activity(self) -> None:
        """Restart the idle-standby countdown (see ``_session_timeout``)."""
        self._last_activity_monotonic = time.monotonic()

    async def _async_ensure_connected(self) -> bool:
        """Connectivity gate for every user-initiated action.

        Replaces the bare ``_check_connected()`` guard at the top of each
        coordinator action: with idle standby (``_session_timeout``) the
        link is *expected* to be down between uses, so an action that
        finds it down reconnects on demand rather than failing. Also
        stamps the idle countdown, since "the user asked for something"
        is exactly what that countdown measures.

        A user-requested disconnect (the connection switch, tracked by
        ``_manual_disconnect``) is deliberately NOT overridden here. A
        standby drop we made ourselves reconnects, and so does a drop the
        machine made, without waiting for the supervisor's next (possibly
        backed-off) attempt.
        """
        self._note_activity()
        if self.client and self.client.is_connected:
            return True
        if self._idle_disconnected:
            _LOGGER.info("Action requested while in idle standby — reconnecting")
            return await self.async_connect()
        if not self._manual_disconnect:
            _LOGGER.info("Action requested while disconnected — reconnecting")
            return await self.async_connect()
        return self._check_connected()

    # ------------------------------------------------------------------
    # machine.Machine interface (shared services / LLM tools / panel)
    # ------------------------------------------------------------------

    @property
    def machine_label(self) -> str:
        return self.mac_address

    @property
    def machine_name(self) -> str:
        """Device name, told apart by the serial number's last six
        characters ("xBloom Studio 4CV030", as the machine advertises
        itself) so several Studios get distinct names and entity ids. Falls
        back to the MAC's last two bytes when the serial wasn't read."""
        suffix = self.serial_suffix or self.mac_address.replace(":", "").upper()[-4:]
        return f"xBloom Studio {suffix}"

    @property
    def armed_operation(self) -> str | None:
        return self._armed_operation

    async def async_ensure_available(self) -> bool:
        """Connect if the link is down (even after a manual disconnect —
        the caller is an explicit request to use the machine)."""
        if self.client is not None and self.client.is_connected:
            return True
        try:
            return await self.async_connect()
        except Exception as exc:  # reported to the caller as unavailable
            _LOGGER.exception("Auto-connect failed: %s", exc)
            return False

    def status_summary(self) -> dict[str, Any]:
        data = self.data or {}
        return {
            "mac_address": self.mac_address,
            "state": data.get("state", "unknown"),
            "brewer_temperature_c": data.get("temperature", 0.0),
            "scale_weight_g": data.get("weight", 0.0),
            "water_poured_ml": data.get("water_poured"),
            "grinder_running": bool(data.get("grinder_running")),
            "brewer_running": bool(data.get("brewer_running")),
            "water_level_ok": bool(data.get("water_level_ok")),
            "firmware_version": data.get("version") or "",
            "serial_number": data.get("serial_number") or "",
            "error": data.get("error"),
        }

    @property
    def water_shortage(self) -> bool:
        """The tank is low and the tank is the water source (a plumbed
        machine's empty tank is by design, not a shortage)."""
        return self.water_source == WATER_SOURCE_TANK and not (self.data or {}).get(
            "water_level_ok", True
        )

    @property
    def machine_serial(self) -> str | None:
        """Live serial when connected, else the one kept on the device entry
        (the link is dropped in idle standby)."""
        serial = (self.data or {}).get("serial_number")
        if serial:
            return serial
        device = (
            dr.async_get(self.hass).async_get(self.parent_device_id)
            if self.parent_device_id else None
        )
        return device.serial_number if device else None

    @property
    def detected_color(self) -> str | None:
        return color_from_serial(self.machine_serial)

    @property
    def photo_version(self) -> str:
        """Changes whenever the photo served for this machine would."""
        return f"{color_code(self.machine_serial)}-{self.machine_cover_version}"

    async def async_read_photo(self) -> tuple[bytes, str] | None:
        serial = self.machine_serial
        return await async_read_photo(self.hass, color_code(serial), color_from_serial(serial))

    @property
    def device_info(self) -> DeviceInfo:
        """Dynamic DeviceInfo populated from BLE MachineInfo data.

        serial_number and sw_version may be empty at first entity setup
        because MachineInfo notification hasn't arrived yet.
        _maybe_update_device_registry() will push updates to the HA
        device registry as soon as they become available.

        ``model`` is intentionally omitted: the firmware fills the
        ``theModel`` slice of RD_MachineInfo with 0xFF padding (per
        the upstream xbloom-ble's PROTOCOL.md), so any value would be misleading.
        """
        data = self.data or {}
        serial = data.get("serial_number") or self.mac_address
        version = data.get("version") or None
        # Pass sw_version only when known: item assignment is the deprecated
        # dict-style DeviceInfo API, and sw_version=None would clear the field.
        extra = {"sw_version": version} if version else {}
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry_id)},
            name=self.machine_name,
            manufacturer="xBloom",
            serial_number=serial,
            **extra,
        )

    def _sub_device_info(self, key: str) -> ChildDeviceInfo:
        """Child device info for a logical machine component.

        Existing identifiers are retained so Home Assistant converts the
        former via devices in place, preserving device ids and automations.

        ``translation_key`` (not a literal ``name``) + the top-level
        ``device.<key>.name`` block in strings.json/translations — a
        literal ``name`` would ship English-only device names regardless
        of the user's HA UI language (confirmed live 2026-07-15: showed
        untranslated "Grinder"/"Scale"/"Brewer" on a Korean-language
        instance).

        The main device is registered before platforms are forwarded, so
        ``parent_device_id`` is always available when entity device info is
        read. Child devices inherit the parent's area unless users assign an
        explicit area to the child.
        """
        if self.parent_device_id is None:
            raise RuntimeError("XBloom main device has not been registered")
        return ChildDeviceInfo(
            identifiers={(DOMAIN, f"{self.entry_id}_{key}")},
            translation_key=key,
            # "{machine} Grinder" — so a second Studio's parts (and the
            # entity ids derived from them) don't collide with the first's.
            translation_placeholders={"machine": self.machine_name},
            parent_device_id=self.parent_device_id,
        )

    @property
    def grinder_device_info(self) -> ChildDeviceInfo:
        return self._sub_device_info("grinder")

    @property
    def scale_device_info(self) -> ChildDeviceInfo:
        return self._sub_device_info("scale")

    @property
    def brewer_device_info(self) -> ChildDeviceInfo:
        return self._sub_device_info("brewer")
