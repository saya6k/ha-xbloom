"""Native XBloom Studio BLE client.

Replaces both the upstream PyBloom's ``core/client.py`` (base connection/
send/receive) and ``_client.py``'s ``XBloomClientWithEvents`` (the override
layer that had grown to dominate actual runtime behavior) with one
consolidated implementation — see
``adr/001-clean-room-reimplementation-of-xbloom-ble.md``.

Only the primitives this integration actually calls are implemented —
the vendored high-level ``brew()``/``brew_without_grinding()``/
``send_recipe()``/``execute_recipe()``/``send_coffee_recipe()``/
``confirm_next()``/``set_easy_mode()``/``set_temperature()`` have no call
site anywhere in this codebase (``brewing.py`` builds its own inline
command sequences) and are not carried over.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import math
import struct
import time
from collections.abc import Callable
from typing import Any

from .components import BrewerController, GrinderController
from .connection import HABleakConnection
from .constants import NOTIFY_UUID, READ_CHAR_UUID, WRITE_UUID, Command, Response, command_name
from .framing import (
    MAX_PACKET_LEN,
    TYPE2_MARKER_BYTE,
    build_packet,
    build_packet_raw,
    frame_command,
    frame_payload,
    iter_frames,
)
from .models import DeviceState, DeviceStatus

_LOGGER = logging.getLogger(__name__)

EventCallback = Callable[[str, str, dict], None]
StatusCallback = Callable[[DeviceStatus, bool], None]

# Per-command ACK timeout, matching the official app's
# AppBleManager.DefaultTimeOut (1500 ms). Steps that legitimately take
# longer pass their own — the app raises the recipe-send step to 3000 ms.
ACK_TIMEOUT_S = 1.5
ACK_TIMEOUT_RECIPE_SEND_S = 3.0


class AckTimeout(TimeoutError):
    """A command was sent but the machine never echoed it back."""

# MachineInfo payload byte offsets (from the upstream xbloom-ble's PROTOCOL.md field
# map, plus two more cross-referenced against a third-party HA integration
# — see docs/en/protocol.md and project memory for provenance).
_MACHINE_INFO_MODE_OFFSET = 51
_MACHINE_INFO_MODE_LEN = 4
_MACHINE_INFO_MODE_EASY_HEX = "91327856"
_MACHINE_INFO_GRIND_SIZE_OFFSET = 37
_MACHINE_INFO_VOLTAGE_OFFSET = 39

# Cmd 40521 (RD_MachineInfo) as little-endian bytes — used to recover the
# frame by signature when the length-bounded framing loop discards it.
_MACHINE_INFO_CMD_BYTES = int(Response.MACHINE_INFO).to_bytes(2, "little")

_GRIND_SIZE_RAW_OFFSET = 30  # UI value = max(1, raw - 30)
_VALID_POUR_PATTERNS = (0, 1, 2)
_GRINDER_CALIBRATION_DONE_RAW = 85

# Raw status-heartbeat frame — distinct framing from the cmd-tagged
# responses above (type byte 0x57, no Response enum entry). See
# docs/en/protocol.md.
_STATUS_FRAME_TYPE_BYTE = 0x57
_RAW_STATE_LABEL_MAP = {
    # 0x0C/0x0F/0x1E/0x1F are from HomoLand/xbloom-studio-brew's D500
    # hardware notes (same firmware as this project's machine), adopted
    # 2026-07-19 for the post-8002 brew-start verification — see
    # brewing._async_verify_brew_started. 0x0F observed on this machine
    # 2026-10-28 (with 40517, on an empty grinder); the rest not yet, and
    # the verifier fails closed if they never fire.
    0x0C: "water_shortage",
    0x0F: "no_beans",
    0x1E: "awaiting_confirm",
    0x1F: "recipe_loaded",
    0x22: "starting",
    0x10: "brewing",
    0x23: "brewing",
    0x3B: "brewing",
    # Tea steep (soak) screen: sent with each 9012 (TEA_RECIPE_SOAK) and
    # replaced by 0x23 when the steep drains, twice in one two-steep brew
    # (live 2026-10-28). The app keys its soak display off 9012 and has no
    # mapping for this code, so the meaning rests on that capture alone.
    0x45: "brewing",
    0x24: "ready",
    # Knob-triple-press maintenance screens (T2 capture 2026-07-20).
    # 0x26/0x27 are the grinder-calibration sweep phases — machine-entered
    # calibration reads the same state as the HA-triggered flag path.
    # 0x2F/0x32 and 0x39/0x3A are the descale / scale-calibration confirm
    # screens; the descale run's own codes are still uncaptured (that
    # session was cancelled), so the state falls back to idle for that
    # stretch. 0x25 (calibration complete screen, shared by both
    # calibrations) is deliberately unmapped. Scale calibration's run
    # codes are handled by the latch below, not here — one of them
    # collides with brewing.
    0x26: "calibrating_grinder",
    0x27: "calibrating_grinder",
    0x2F: "descaling",
    0x32: "descaling",
    0x39: "calibrating_scale",
    0x3A: "calibrating_scale",
}

# Scale-calibration run tracking. Two hardware captures (2026-08-24):
#
#   run A  0x39 confirm → 0x3A "NO LOAD" → 0x3B → 0x3F "+100 g"
#          → 0x3B → 0x25 DONE → 0x01 home
#   run B  0x39 → 0x3A → 0x3B → 0x3F → 0x3B → 0x3C → 0x3B
#          → 0x25 DONE → 0x01 home
#
# 0x3B is *also* the brewing code, so the run can only be recognized from
# context: `_scale_calibrating` is armed by the confirm screen and
# dropped when the run ends.
#
# The first version of this listed the run's own codes and dropped the
# latch on anything else — which broke on run B, whose extra 0x3C step
# was not in that list: the latch dropped mid-run and the 0x3B that
# followed reported "brewing" again. Enumerating the run is the wrong
# way round, because the procedure's step codes are exactly what we
# don't know. So the *exit* condition is enumerated instead: the run
# ends at 0x25 (DONE, shared with grinder calibration) or at the first
# code that carries a known non-calibration meaning — a page from
# _SCREEN_CODE_MAP, or a state from _RAW_STATE_LABEL_MAP other than the
# ambiguous 0x3B. Unmapped codes are treated as further calibration
# steps, so a firmware that adds one more prompt stays covered.
#
# A brew can't be swallowed by this: every brew reaches its 0x3B through
# a page code or through 0x22/0x1F/0x23 first, all of which end the run.
_SCALE_CAL_ENTRY_CODES = frozenset({0x39, 0x3A})
# Run steps that have only ever been seen inside a scale calibration and
# mean nothing else — they arm the latch too, so connecting *into* a run
# already in progress (hardware-reported 2026-08-24: the confirm screen
# had come and gone before HA connected, and the run's 0x3B stretches
# then surfaced as "brewing") recovers at the next step instead of
# staying wrong for the whole run.
_SCALE_CAL_STEP_CODES = frozenset({0x3C, 0x3F})
_SCALE_CAL_ARMING_CODES = _SCALE_CAL_ENTRY_CODES | _SCALE_CAL_STEP_CODES
_CALIBRATION_DONE_CODE = 0x25
# Known state codes that do NOT end a calibration run — 0x3B doubles as
# the run's measuring step and as brewing.
_SCALE_CAL_AMBIGUOUS_CODES = frozenset({0x3B})

# 0x3B is only reported as brewing with a brew actually in context: one
# of these codes since the last page/ready/maintenance code, or a run
# flag set by the cmd-tagged path. Without that (the mid-run connect
# above) it is genuinely ambiguous, so no label is claimed at all rather
# than announcing a brew that isn't happening.
_BREW_CONTEXT_CODES = frozenset({0x1E, 0x1F, 0x22, 0x10, 0x23})
# Known meanings that end a brew context. Unmapped codes leave it alone,
# for the same reason the calibration latch tolerates them: a brew's own
# intermediate codes are not fully enumerated.
_ENDS_BREW_CONTEXT_LABELS = frozenset(
    {"ready", "descaling", "calibrating_grinder", "calibrating_scale"}
)


def _ends_scale_calibration(code: int) -> bool:
    """Whether this status code means the calibration run is over."""
    if code == _CALIBRATION_DONE_CODE:
        return True
    if code in _SCALE_CAL_ARMING_CODES or code in _SCALE_CAL_AMBIGUOUS_CODES:
        return False
    return code in _RAW_STATE_LABEL_MAP or code in _SCREEN_CODE_MAP


def _ends_brew_context(code: int) -> bool:
    """Whether this status code means no brew is under way any more."""
    if code == _CALIBRATION_DONE_CODE or code in _SCREEN_CODE_MAP:
        return True
    return _RAW_STATE_LABEL_MAP.get(code) in _ENDS_BREW_CONTEXT_LABELS

# Free-running telemetry streams — their RECV CMD line logs at DEBUG, not
# INFO. Measured on hardware 2026-08-24: of 6307 frames in a 4-minute
# session, 20501 and 40523 accounted for 6288 of them (~26 lines/sec,
# alternating at ~10 Hz each), which tripped HA's own "Module ... is
# logging too frequently. 200 messages since last count" limiter and
# buried every meaningful line in home-assistant.log at default INFO.
# Everything else in that session fired 14 times or fewer — even 8023,
# which turns out to be change-driven rather than a true heartbeat — so
# the rest of the command table stays at INFO. 10507/40505 are the same
# class of stream (the other weight id, and the gear position during a
# calibration sweep at ~5 Hz) and are included pre-emptively.
_HIGH_RATE_TELEMETRY_CMDS = frozenset({
    10507,  # CURRENT_WEIGHT
    20501,  # CURRENT_WEIGHT2
    40505,  # GEAR_REPORT
    40523,  # WATER_VOLUME
})

# Machine screen (page) codes from the same heartbeat/8023 channel as
# _RAW_STATE_LABEL_MAP — hardware-captured 2026-07-20 (T2, see project memory
# xbloom-t2-screen-code-capture). The two maps are deliberately disjoint: one
# answers "what is the machine doing", this one "what screen is it on".
# 0x06/0x07 (grind size / RPM adjust) and 0x08/0x09 (pattern / temperature
# adjust) are the pages' own adjust subscreens, mapped to their parent page.
_SCREEN_CODE_MAP = {
    0x01: "home",   # PRO home
    0x41: "home",   # Easy Mode home
    0x02: "grind",
    0x06: "grind",
    0x07: "grind",
    0x03: "pour",
    0x08: "pour",
    0x09: "pour",
    0x04: "scale",
    0x05: "scale",
    # The machine's own settings pages, seen 2026-08-24 in a maintainer
    # log: 0x18/0x17 alternated while the user walked the unit pages the
    # 8005/8010/4508 SET commands had opened, 0x19 was the last one before
    # the machine reported the new values back (cmd 8015) and returned to
    # 0x01 home. Which page is which is not pinned down, so all three map
    # to the one label — enough to stop them reading as "unknown code" and
    # to keep the run/arm flags from going stale behind a settings screen.
    0x17: "settings",
    0x18: "settings",
    0x19: "settings",
}

_ADVANCED_SETTINGS_TYPE_CODE = 2
_CALIBRATE_GRINDER_PAYLOAD = [1000]
_DISPLAY_BRIGHTNESS_RAW = {1: 1, 2: 8, 3: 15}

HANDSHAKE_DATA = [185, 1]

# Scale glitch filter, mirroring AppJ15AutoManager.onCoffeeVolume: reject a
# reading >300 units from the last accepted one, unless 4 consecutive
# readings insist (outOfLimitCount >= 4 in the app). Same wire units — the
# app's weight is the identical float32 (WeightBleModel.intBitsToFloat).
_WEIGHT_GLITCH_LIMIT = 300.0
_WEIGHT_GLITCH_ESCAPE_COUNT = 4

# Bounds for RD_WATER_VOLUME (40523) after dividing by 1000 (mL). Small
# negative drift clamps to 0.0; anything outside is rejected so a corrupt
# float doesn't overwrite the last valid reading.
_WATER_POURED_MIN_ML = -0.5
_WATER_POURED_MAX_ML = 5000.0

_NOTIFICATION_MAP = {
    # 9003 has never been seen firing on this firmware; 40506 is the
    # hardware-confirmed begin signal (see Response.GRINDER_RUN_BEGIN).
    # Both stay mapped — no capture has ever shown a firmware sending
    # both, so there is no double-fire in practice, and keeping 9003
    # covers any older firmware that predates 40506.
    Response.GRINDER_BEGIN: "grinding_started",
    Response.GRINDER_RUN_BEGIN: "grinding_started",
    Response.GRINDER_STOP: "grinding_complete",
    Response.BREWER_BEGIN: "brewing_started",
    Response.BREWER_COFFEE_START: "brewing_started",
    Response.BREWER_STOP: "pour_complete",
    Response.BLOOM: "bloom",
    Response.BREWER_PAUSE: "paused",
    Response.TEA_RECIPE_PAUSE: "paused",
    Response.ENJOY: "recipe_complete",
    Response.ENJOY2: "recipe_complete",
    Response.TEA_RECIPE_SOAK: "tea_soaking",
    Response.TEA_RECIPE_CHANGE_SOAK_TIME: "tea_soak_time_changed",
    Response.TEA_RECIPE_RESTART: "tea_resumed",
    Response.PODS: "pod_detected",
    Response.EASYMODE_BEGIN: "easy_slot_started",
    Response.CALIBRATING: "grinder_calibration_progress",
}

_ERROR_MAP = {
    Response.ERROR_IDLING: "no_beans",
    Response.ABNORMAL_DOSE_OR_WATER: "abnormal_dose_or_water",
    Response.ABNORMAL_GEAR_POSITION: "abnormal_gear_position",
}

# ── Machine alarm channel (cmd 0xFFFE, marker 0xCD) ──────────────────────
# jadx 2026-07-20, `ErrorBle1Model`: payload first LE u32 = alarm code,
# mapped to the app's six dialog categories. Frames carry marker 0xCD —
# rejected by iter_frames' marker gate — so _scan_for_alarm_frame handles
# them in a dedicated pre-scan. Same-id 0xC1 frames and all of 0xFFFD are
# deliberately ignored (the app's ErrorBle2/ErrorBle3 handlers are empty).
_ALARM_CMD_BYTES = (0xFFFE).to_bytes(2, "little")
_ALARM_MARKER_BYTE = 0xCD
_ALARM_CODE_EVENTS: dict = {}
for _codes, _event in (
    ((8449, 8450, 4355, 4356, 4357, 4358, 4359, 4360, 4361, 4362),
     "mismatched_power"),
    ((513, 4610, 5633, 5637, 6148, 6401, 6402, 6403, 6404, 6405, 9730, 9732,
      10241, 10242, 10243, 10245, 13827, 14342, 14598, 14599, 14600, 14601,
      14602, 14603),
     "brewing_error"),
    ((8961, 8962, 8963, 4868, 4869, 4871, 4873, 4874, 4875, 13062, 13064),
     "dock_moving_error"),
    ((1025, 5123, 5124, 5379, 9218, 9473, 9474, 9477, 9478, 13317, 13572),
     "grinding_error"),
    ((1793, 1795, 1796, 5890), "scale_overload"),
    ((7169, 7170), "upgrade_failed"),
):
    for _code in _codes:
        _ALARM_CODE_EVENTS[_code] = _event
# Codes the app receives but deliberately never surfaces (no dialog; 9479
# is additionally excluded from its cloud error log) — mirrored as
# log-only here, and NO `*_cleared` synthesis for any alarm (the
# water-shortage sole-type rule stands).
_ALARM_SILENT_CODES = frozenset({2562, 2563, 2820, 2821, 6657, 6913, 6914, 6915, 9479})


def strict_ascii(data: bytes) -> str:
    """Printable-ASCII (0x20-0x7E) bytes only, trimmed.

    Cherry-picked from the upstream xbloom-ble's ``python/xbloom.py``
    ``_handshake_notify._hex_ascii``. MachineInfo string fields are
    0xFF-padded, not NUL-padded — a naive UTF-8 decode lets 0xFF runs
    through whenever they form a valid sequence with neighboring bytes.
    """
    return "".join(chr(b) for b in data if 0x20 <= b < 0x7F).strip()


class XBloomClient:
    """XBloom Studio BLE client: connection lifecycle, command sending,
    notification dispatch, and the (category, event_type) event bus HA's
    event entities consume."""

    READ_CHAR = READ_CHAR_UUID

    def __init__(self, mac_address: str, connection: HABleakConnection) -> None:
        self.mac_address = mac_address
        self._connection = connection
        self._status = DeviceStatus()
        self._status_callbacks: list[StatusCallback] = []
        self._event_callbacks: list[EventCallback] = []
        self._device_id = 0x01
        # Cleanup-on-disconnect is opt-out: the coordinator disables it so
        # an unexpected drop doesn't reset in-progress brew state on the
        # machine before a reconnect can resume monitoring it.
        self._cleanup_on_disconnect = True
        # Freshly "seen" at construction time so the silence watchdog
        # doesn't false-positive before the first real notification has
        # had a chance to arrive.
        self._last_notification_monotonic: float = time.monotonic()
        # Waiters registered by send_and_wait(), keyed by the command id
        # whose echoed response resolves them.
        self._pending_acks: dict[int, list[asyncio.Future]] = {}
        # Scale glitch filter state — see _filter_weight.
        self._last_accepted_weight: float | None = None
        self._weight_out_of_limit_count: int = 0
        # Armed by the scale-calibration confirm screen, dropped by the
        # first status code that ends the run — see
        # _ends_scale_calibration().
        self._scale_calibrating: bool = False
        # Whether a brew is in context — see _BREW_CONTEXT_CODES. False on
        # a fresh connection: nothing observed yet is not "brewing".
        self._brew_context: bool = False

        self.grinder = GrinderController(self)
        self.brewer = BrewerController(self)

    @property
    def status(self) -> DeviceStatus:
        return self._status

    @property
    def is_connected(self) -> bool:
        return self._connection.is_connected

    def on_status_update(self, callback: StatusCallback) -> None:
        self._status_callbacks.append(callback)

    def on_event(self, callback: EventCallback) -> None:
        self._event_callbacks.append(callback)

    def is_sleeping(self) -> bool:
        """Whether the machine last reported itself asleep (cmd 8009/8011/8023).

        Defaults to False (matching the official app's static isSleeping
        field) until the first sleep-state notification arrives.
        """
        return self._status.is_sleeping

    def is_calibrating_grinder(self) -> bool:
        """Whether a grinder gear-position calibration sweep (cmd 3502) is
        in progress — set at send time by
        ``coordinator.async_calibrate_grinder()``, cleared on completion
        (``RD_CurrentGrinder == 85``, or the 180s timeout fallback in
        ``coordinator._async_calibration_timeout_fallback()``).
        """
        return self._status.is_calibrating_grinder

    def seconds_since_last_notification(self) -> float:
        """Seconds since the last raw BLE notification of any kind.

        The telemetry stream floods at multi-Hz under normal operation, so
        a large gap here means the GATT link is still "connected" but has
        gone silent/stale — the coordinator uses this to force a reconnect
        rather than trusting ``is_connected`` alone.
        """
        return time.monotonic() - self._last_notification_monotonic

    def _machine_mode(self) -> str:
        """Return "easy" or "pro" — the mode-switch ACK if we've seen one,
        else the connect-time MachineInfo payload.

        The firmware pushes RD_MachineInfo (40521) exactly once, at
        connect, and never again after a mode switch, so relying on that
        snapshot alone would stay stuck at whatever mode was active when
        HA first connected. The cmd-11511 (RD_EASYMODE_TYPE) ACK the
        firmware sends for every switch echoes the newly-applied mode
        code, so it's the freshest source once we've seen at least one.
        """
        if self._status.mode_ack_hex is not None:
            return "easy" if self._status.mode_ack_hex == _MACHINE_INFO_MODE_EASY_HEX else "pro"
        raw = self._status.mode_bytes
        if not raw or len(raw) < _MACHINE_INFO_MODE_OFFSET + _MACHINE_INFO_MODE_LEN:
            return "pro"
        mode_slice = raw[
            _MACHINE_INFO_MODE_OFFSET : _MACHINE_INFO_MODE_OFFSET + _MACHINE_INFO_MODE_LEN
        ]
        return "easy" if mode_slice.hex() == _MACHINE_INFO_MODE_EASY_HEX else "pro"

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    async def connect(self, timeout: float = 20.0) -> bool:
        if self._connection.is_connected:
            return True
        try:
            await self._connection.connect(self.mac_address, timeout=timeout)
        except Exception as exc:
            _LOGGER.error("Connection failed: %s", exc)
            return False
        if not self._connection.is_connected:
            return False
        await self._connection.start_notify(NOTIFY_UUID, self._on_notification)
        with contextlib.suppress(Exception):
            await self._connection.start_notify(self.READ_CHAR, self._on_notification)
        self._status.connected = True
        # Only the 8100 handshake, like the official app (mtuSuccess): the
        # cleanup commands in _reset_state stopped whatever was running, so
        # a reconnect after a BLE hiccup cancelled a brew or cut a pour short.
        await self.async_send_handshake()
        await asyncio.sleep(0.5)  # settle time for the first status push
        return True

    async def disconnect(self) -> None:
        if self._connection.is_connected:
            if self._cleanup_on_disconnect:
                with contextlib.suppress(Exception):
                    await self._reset_state()
            with contextlib.suppress(Exception):
                await self._connection.stop_notify(NOTIFY_UUID)
            await self._connection.disconnect()
        self._status.connected = False
        self._fail_pending_acks("BLE link closed while awaiting ACK")

    async def _reset_state(self) -> None:
        """Send the 8100 handshake, then the machine-state cleanup commands.

        The machine silently ignores every command — no display wake, no
        RD_MachineInfo — until it receives the 8100 handshake. Sending it
        first here lets the cleanup commands actually take effect and
        RD_MachineInfo flow on the very first connection.
        """
        await self.async_send_handshake()
        # The machine takes ~100-200ms to ack the handshake before it
        # accepts further writes.
        await asyncio.sleep(0.2)
        _LOGGER.info("Cleaning up machine state...")
        try:
            await self._send_command(Command.RECIPE_STOP)
            await asyncio.sleep(0.5)
            await self._send_command(Command.BREWER_QUIT)
            await self._send_command(Command.GRINDER_QUIT)
            await asyncio.sleep(0.5)
        except Exception as exc:
            _LOGGER.warning("Cleanup failed (may be disconnected): %s", exc)

    async def async_send_handshake(self) -> bool:
        if not self.is_connected:
            return False
        try:
            await self._send_command(Command.HANDSHAKE, HANDSHAKE_DATA)
            return True
        except Exception as exc:
            _LOGGER.warning("Handshake send failed: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Sending
    # ------------------------------------------------------------------

    async def _send_command(
        self,
        command: int,
        data: list | None = None,
        device_id: int | None = None,
        type_code: int = 0x01,
    ) -> bool:
        if not self.is_connected:
            raise ConnectionError("Not connected to device")
        target_device_id = device_id if device_id is not None else self._device_id
        packet = build_packet(command, data, device_id=target_device_id, type_code=type_code)
        _LOGGER.info(
            "SEND CMD [ID:0x%02x, Type:0x%02x]: %s (%s) | DATA: %s",
            target_device_id, type_code, command, command_name(command), packet.hex(),
        )
        await self._connection.write_command(WRITE_UUID, packet, response=False)
        return True

    async def _send_command_raw(
        self,
        command: int,
        data: bytes,
        device_id: int | None = None,
        type_code: int = 0x01,
    ) -> bool:
        if not self.is_connected:
            raise ConnectionError("Not connected to device")
        target_device_id = device_id if device_id is not None else self._device_id
        packet = build_packet_raw(command, data, device_id=target_device_id, type_code=type_code)
        _LOGGER.info(
            "SEND CMD RAW [ID:0x%02x, Type:0x%02x]: %s (%s) | DATA: %s",
            target_device_id, type_code, command, command_name(command), packet.hex(),
        )
        await self._connection.write_command(WRITE_UUID, packet, response=False)
        return True

    async def send_and_wait(
        self,
        command: int,
        data: list | None = None,
        *,
        raw: bytes | None = None,
        timeout: float = ACK_TIMEOUT_S,
        device_id: int | None = None,
        type_code: int = 0x01,
    ) -> bytes:
        """Send a command and wait for the machine to echo it back.

        The machine answers a command by echoing its own id with a
        ``0xC1`` (or ``0xC2`` for type-2) marker — see ``iter_frames``,
        which only yields frames carrying a valid marker, so anything
        reaching ``_parse_response`` is already an acknowledgement rather
        than an unsolicited telemetry push.

        This is the primitive the official app builds its multi-step
        sequences on: ``AppBleManager.sendMessage`` takes a per-command
        timeout (``DefaultTimeOut`` 1500 ms) plus success/fail callbacks,
        and callers chain the next step from the success callback rather
        than after a fixed delay. Chaining on ACKs is what stops a
        sequence from advancing past a step the machine never received —
        with fixed delays, a dropped ``set_bypass`` still ends in an
        "execute" against a recipe the machine does not have.

        Raises ``AckTimeout`` if no echo arrives in ``timeout`` seconds.
        Does NOT retry: the sleep-retry policy lives one layer up in
        ``coordinator._async_retry_while_sleeping``, matching the app,
        which only resends while the machine reports itself asleep.
        """
        loop = asyncio.get_running_loop()
        future: asyncio.Future = loop.create_future()
        self._pending_acks.setdefault(command, []).append(future)
        try:
            if raw is not None:
                await self._send_command_raw(
                    command, raw, device_id=device_id, type_code=type_code
                )
            else:
                await self._send_command(
                    command, data, device_id=device_id, type_code=type_code
                )
            return await asyncio.wait_for(future, timeout)
        except TimeoutError:
            raise AckTimeout(
                f"No ACK for {command} ({command_name(command)}) after {timeout:.1f}s"
            ) from None
        finally:
            waiters = self._pending_acks.get(command)
            if waiters and future in waiters:
                waiters.remove(future)
            if waiters is not None and not waiters:
                del self._pending_acks[command]

    def _resolve_pending_acks(self, command: int, frame: bytes) -> None:
        """Hand an echoed frame to whoever is waiting on that command id.

        Notifications can arrive off the event loop depending on the
        backend, so results are posted through ``call_soon_threadsafe``.
        """
        for future in list(self._pending_acks.get(command, ())):
            if future.done():
                continue
            future.get_loop().call_soon_threadsafe(
                lambda f=future: None if f.done() else f.set_result(frame)
            )

    def _fail_pending_acks(self, reason: str) -> None:
        """Fail every outstanding waiter — used when the link goes away, so
        an in-flight sequence aborts instead of sitting out its timeout."""
        for waiters in list(self._pending_acks.values()):
            for future in list(waiters):
                if future.done():
                    continue
                future.get_loop().call_soon_threadsafe(
                    lambda f=future: None
                    if f.done()
                    else f.set_exception(AckTimeout(reason))
                )
        self._pending_acks.clear()

    async def stop_recipe(self, type_code: int = 1, device_id: int | None = None) -> bool:
        return await self._send_command(
            Command.RECIPE_STOP, type_code=type_code, device_id=device_id
        )

    # Argument packing is split out from the send so an ACK-gated caller
    # (``brewing``'s recipe chains) can reuse it with ``send_and_wait``
    # instead of duplicating the float encoding.
    @staticmethod
    def _cup_args(f1: float, f2: float) -> list:
        b1 = struct.unpack("<I", struct.pack("<f", f1))[0]
        b2 = struct.unpack("<I", struct.pack("<f", f2))[0]
        return [b1, b2]

    @staticmethod
    def _bypass_args(volume: float, temp: float, dose: int) -> list:
        vol_bits = struct.unpack("<I", struct.pack("<f", volume))[0]
        temp_bits = struct.unpack("<I", struct.pack("<f", float(temp * 10)))[0]
        return [vol_bits, temp_bits, int(dose)]

    async def set_cup(
        self, f1: float, f2: float, type_code: int = 1, device_id: int | None = None
    ) -> bool:
        return await self._send_command(
            Command.SET_CUP, self._cup_args(f1, f2),
            type_code=type_code, device_id=device_id,
        )

    async def set_bypass(
        self,
        volume: float,
        temp: float,
        dose: int,
        type_code: int = 1,
        device_id: int | None = None,
    ) -> bool:
        return await self._send_command(
            Command.SET_BYPASS, self._bypass_args(volume, temp, dose),
            type_code=type_code, device_id=device_id,
        )

    async def execute_coffee_recipe(self, device_id: int | None = None) -> None:
        await self._send_command(Command.RECIPE_EXECUTE, device_id=device_id)

    # ------------------------------------------------------------------
    # Advanced settings (pour radius / vibration amplitude / brightness /
    # grinder calibration) — see docs/en/protocol.md's type-2 command
    # family and project memory (xbloom-advanced-settings-transport-bugs)
    # for why these need type_code=2.
    # ------------------------------------------------------------------

    async def async_get_pour_radius(self) -> None:
        if self.is_connected:
            await self._send_command(
                Command.POUR_RADIUS_GET, type_code=_ADVANCED_SETTINGS_TYPE_CODE
            )

    async def async_set_pour_radius(self, value: int) -> None:
        await self._send_command(
            Command.POUR_RADIUS_SET, [int(value)], type_code=_ADVANCED_SETTINGS_TYPE_CODE
        )
        self._status.pour_radius = int(value)

    async def async_get_vibration_amplitude(self) -> None:
        if self.is_connected:
            await self._send_command(
                Command.VIBRATION_AMPLITUDE_GET, type_code=_ADVANCED_SETTINGS_TYPE_CODE
            )

    async def async_set_vibration_amplitude(self, value: int) -> None:
        await self._send_command(
            Command.VIBRATION_AMPLITUDE_SET, [int(value)], type_code=_ADVANCED_SETTINGS_TYPE_CODE
        )
        self._status.vibration_amplitude = int(value)

    async def async_calibrate_grinder(self) -> None:
        """Trigger the ~120s grinder calibration sweep (cmd 3502). The
        machine runs it autonomously — no further BLE interaction needed
        once sent."""
        await self._send_command(Command.CALIBRATE_GRINDER, _CALIBRATE_GRINDER_PAYLOAD)

    async def async_set_display_brightness(self, level: int) -> None:
        """``level`` is 1-3 (matching the official app's L1-L3 labels),
        mapped to the raw device values 1/8/15."""
        await self._send_command(Command.SET_DISPLAY_BRIGHTNESS, [_DISPLAY_BRIGHTNESS_RAW[level]])

    # ------------------------------------------------------------------
    # Notification handling
    # ------------------------------------------------------------------

    def _fire_event(self, category: str, event_type: str, attributes: dict | None = None) -> None:
        for cb in self._event_callbacks:
            try:
                cb(category, event_type, attributes or {})
            except Exception as exc:
                _LOGGER.error("Event callback error: %s", exc)

    def _filter_weight(self, new: float) -> float:
        """Reject single-frame scale glitches, exactly like the official app.

        ``AppJ15AutoManager.onCoffeeVolume``: a reading more than 300 units
        from the last accepted one is dropped, unless 4 consecutive
        readings agree it (a real step change — e.g. lifting the cup),
        at which point it is accepted and the counter resets. The app only
        runs this during a brew session; applied here unconditionally with
        the same parameters, since the stream floods at ~10 Hz and the
        4-frame escape bounds the added latency at ~0.4s.
        """
        last = self._last_accepted_weight
        if (
            last is not None
            and abs(new - last) > _WEIGHT_GLITCH_LIMIT
            and self._weight_out_of_limit_count < _WEIGHT_GLITCH_ESCAPE_COUNT
        ):
            # The app checks the counter BEFORE incrementing (`<= 300 ||
            # outOfLimitCount >= 4`), so an outlier run is rejected 4 times
            # and accepted on the 5th — not the 4th.
            self._weight_out_of_limit_count += 1
            return last
        self._last_accepted_weight = new
        self._weight_out_of_limit_count = 0
        return new

    def _on_notification(self, char: Any, data: bytearray) -> None:
        self._last_notification_monotonic = time.monotonic()
        raw = bytes(data)
        char_uuid = str(getattr(char, "uuid", char))
        # DEBUG, not INFO — the firmware floods weight/water-volume frames
        # at multi-Hz rates and HA rate-limits the log at 200 messages.
        _LOGGER.debug("BLE notify on %s (%d bytes): %s", char_uuid, len(raw), raw.hex())
        # Recover MachineInfo even if the length-bounded framing loop
        # would discard the frame. Run before the framing loop so a
        # successful manual extract beats a bogus parse warning.
        had_serial = bool(self._status.serial_number)
        if not had_serial:
            self._scan_for_machine_info(raw)
        has_frame = not had_serial and bool(self._status.serial_number)
        has_urgent = has_frame
        self._scan_for_advanced_settings(raw)
        self._scan_for_alarm_frame(raw)
        for frame in iter_frames(raw):
            # Per frame, not per notification: an 8023 behind another
            # frame was missed (live 2026-10-28, 0x22 lost after confirm).
            self._scan_for_status_frame(frame)
            cmd = self._parse_response(frame)
            has_frame = True
            if cmd not in _HIGH_RATE_TELEMETRY_CMDS:
                has_urgent = True
        if has_frame:
            self._notify_status(immediate=has_urgent)

    def _scan_for_status_frame(self, raw: bytes) -> None:
        """Track ``self._status.raw_state_label`` — see ``_RAW_STATE_LABEL_MAP``.

        Recomputed on every status frame (mapped code, or None for
        anything not in the map — falling through to the cmd-tagged
        ``state``). Self-correcting: a new brew's very first status frame
        (loading/armed/etc., none of which are in the map) clears any
        stale ready/starting/brewing label from a previous brew
        automatically.
        """
        if len(raw) <= 12 or raw[3] != _STATUS_FRAME_TYPE_BYTE:
            return
        payload = raw[10:-2]
        if not payload:
            return
        code = payload[0]
        if code in _SCALE_CAL_ARMING_CODES:
            self._scale_calibrating = True
        elif self._scale_calibrating and _ends_scale_calibration(code):
            self._scale_calibrating = False
        self._update_brew_context(code)
        self._status.raw_state_label = self._state_label_for(code)
        # Same self-correcting recompute for the screen map (page codes and
        # activity codes never overlap, so exactly one of the two labels is
        # non-None per frame).
        self._log_status_code_change(code)
        self._status.screen_code = code
        self._status.screen = _SCREEN_CODE_MAP.get(code)
        if self._status.screen is not None:
            self._status.last_page = self._status.screen
            # The machine showing a page or home means nothing is actively
            # running — clear any latched run flags. Needed because a
            # 4507-stopped pour never sends 40511/RD_Brewer_Stop (hardware
            # 2026-07-20: 4507 ACKed, water stopped, machine returned to
            # the pour page — and brewer.is_running stayed True forever,
            # sticking the derived state at "brewing").
            self._status.grinder.is_running = False
            self._status.brewer.is_running = False
            # Same for the cmd-tagged state: a run cancelled while paused
            # sends no stop signal, so PAUSED stuck and sensor.state read
            # "paused" on the home screen (hardware-reported 2026-10-14).
            if self._status.state in (
                DeviceState.GRINDING, DeviceState.BREWING, DeviceState.PAUSED,
            ):
                self._status.state = DeviceState.IDLE

    def _update_brew_context(self, code: int) -> None:
        """Track whether a brew is actually under way — see
        ``_BREW_CONTEXT_CODES``. A calibration run is never a brew."""
        if self._scale_calibrating:
            self._brew_context = False
        elif code in _BREW_CONTEXT_CODES:
            self._brew_context = True
        elif _ends_brew_context(code):
            self._brew_context = False

    def _state_label_for(self, code: int) -> str | None:
        """The activity label for one heartbeat code.

        ``0x3B`` means brewing *or* the scale-calibration measuring step,
        so it is only reported as brewing with a brew in context — the
        latch above, or a run flag already set by the cmd-tagged path.
        Reported by neither, it stays unlabelled: hardware-reported
        2026-08-24, connecting mid-calibration (past its confirm screen,
        which is what arms the calibration latch) showed the machine as
        brewing for the rest of the run.
        """
        if self._scale_calibrating:
            return "calibrating_scale"
        if (
            code in _SCALE_CAL_AMBIGUOUS_CODES
            and not self._brew_context
            and not self._status.brewer.is_running
            and not self._status.grinder.is_running
        ):
            return None
        return _RAW_STATE_LABEL_MAP.get(code)

    def _log_status_code_change(self, code: int) -> None:
        """Log each heartbeat status-code transition, once per transition.

        The frames themselves stream at multi-Hz (hence the DEBUG-only
        raw-notify line), but the code only changes when the machine
        actually changes screen or activity, so one line per change is
        cheap. Unmapped codes log at INFO: every map entry in this module
        came from a maintainer-at-the-machine capture session, and the
        codes a machine-driven procedure emits *while it runs* can only be
        collected by someone running that procedure — scale calibration
        and descaling in particular have no BLE command family at all
        (jadx 2026-07-20), so passive observation is the only channel.
        That is exactly how the scale-calibration run codes were finally
        pinned down (2026-08-24); descaling's are still missing, and its
        run reports idle until someone runs one with this logging on.
        """
        if code == self._status.screen_code:
            return
        label = (
            _RAW_STATE_LABEL_MAP.get(code)
            or _SCREEN_CODE_MAP.get(code)
            or ("calibrating_scale" if code in _SCALE_CAL_STEP_CODES else None)
        )
        if label is None:
            _LOGGER.info(
                "Machine status code 0x%02X — not in the known-code map; "
                "please report it (with what the machine was showing) so it "
                "can be mapped", code,
            )
        else:
            _LOGGER.debug("Machine status code 0x%02X → %s", code, label)

    def _scan_for_alarm_frame(self, raw: bytes) -> None:
        """Machine alarm frames (cmd 0xFFFE, marker 0xCD — see the
        ``_ALARM_*`` constants' comment). Dedicated buffer walk because
        the 0xCD marker never passes ``iter_frames``' marker gate.
        Decompile-derived; not yet observed on hardware (no alarm has
        fired during a capture session)."""
        offset = 0
        n = len(raw)
        while offset + 16 <= n:
            if (
                raw[offset] != 0x58
                or raw[offset + 3 : offset + 5] != _ALARM_CMD_BYTES
                or raw[offset + 9] != _ALARM_MARKER_BYTE
            ):
                offset += 1
                continue
            code = struct.unpack_from("<I", raw, offset + 10)[0]
            event_type = _ALARM_CODE_EVENTS.get(code)
            if event_type is not None:
                _LOGGER.warning("Machine alarm: %s (code %d)", event_type, code)
                self._fire_event("error", event_type, {"code": code})
            elif code in _ALARM_SILENT_CODES:
                _LOGGER.debug("Machine alarm (app-silent list): code %d", code)
            else:
                _LOGGER.debug("Machine alarm with unmapped code %d", code)
            offset += 16

    def _scan_for_advanced_settings(self, raw: bytes) -> None:
        """Raw pre-scan for cmd 11506/11507/11508/11509 responses — these
        aren't in the Response enum's dispatch table (the official app has
        no fixed response registry for them either), so they need a direct
        buffer walk rather than going through ``_parse_response``.

        Walks the whole buffer for a header match — a single notification
        can carry more than one frame, or a leading partial/unrelated
        frame, so the target frame is not guaranteed to start at offset 0.
        Marker byte is the type-2 marker (0xC2), not the usual 0xC1.
        """

        offset = 0
        n = len(raw)
        while offset < n:
            if raw[offset] not in (0x58, 0x02):
                offset += 1
                continue
            if n - offset < 14:
                break
            total_len = int.from_bytes(raw[offset + 5 : offset + 9], "little")
            if total_len > MAX_PACKET_LEN:
                offset += 1
                continue
            if raw[offset + 9] != TYPE2_MARKER_BYTE:
                offset += 1
                continue
            cmd = int.from_bytes(raw[offset + 3 : offset + 5], "little")
            if cmd in (
                Command.POUR_RADIUS_GET,
                Command.POUR_RADIUS_SET,
                Command.VIBRATION_AMPLITUDE_GET,
                Command.VIBRATION_AMPLITUDE_SET,
            ):
                value = int.from_bytes(raw[offset + 10 : offset + 14], "little")
                _LOGGER.info("Advanced settings response: cmd=%s value=%s", cmd, value)
                if cmd in (Command.POUR_RADIUS_GET, Command.POUR_RADIUS_SET):
                    self._status.pour_radius = value
                else:
                    self._status.vibration_amplitude = value
            if offset + total_len > n or total_len <= 0:
                break
            offset += total_len

    def _scan_for_machine_info(self, raw: bytes) -> None:
        """Extract RD_MachineInfo by signature, ignoring the length field —
        a fallback for firmwares where the length-bounded framing loop
        discards the frame."""
        idx = 0
        while True:
            idx = raw.find(_MACHINE_INFO_CMD_BYTES, idx)
            if idx < 0 or idx < 3:
                return
            header_byte = raw[idx - 3]
            if header_byte not in (0x58, 0x02):
                idx += 1
                continue
            payload = raw[idx + 7 :]
            if len(payload) < 34:
                idx += 2
                continue
            try:
                serial = strict_ascii(payload[0:13])
                version = strict_ascii(payload[19:29])
            except Exception as exc:
                _LOGGER.debug("Manual MachineInfo decode error: %s", exc)
                return
            if serial:
                self._status.serial_number = serial
                self._status.version = version
                self._status.mode_bytes = payload
                _LOGGER.info(
                    "Manual MachineInfo extract: serial=%r version=%r mode=%s",
                    serial, version, self._machine_mode(),
                )
            return

    def _notify_status(self, *, immediate: bool) -> None:
        for callback in self._status_callbacks:
            try:
                callback(self._status, immediate)
            except Exception as exc:
                _LOGGER.error("Callback error: %s", exc)

    def _parse_response(self, frame: bytes) -> int:
        cmd = frame_command(frame)
        _LOGGER.log(
            logging.DEBUG if cmd in _HIGH_RATE_TELEMETRY_CMDS else logging.INFO,
            "RECV CMD: %s (%s) | DATA: %s", cmd, command_name(cmd), frame.hex(),
        )
        self._resolve_pending_acks(cmd, frame)
        try:
            response = Response(cmd)
        except ValueError:
            _LOGGER.debug("Unknown response command: %s", cmd)
        else:
            try:
                self._handle_response(response, frame)
            except Exception as exc:
                _LOGGER.error("Error handling response %s: %s", cmd, exc)
        return cmd

    def _handle_response(self, response: Response, data: bytes) -> None:
        payload = frame_payload(data)
        st = self._status

        if response == Response.MACHINE_INFO:
            _LOGGER.info(
                "RD_MachineInfo packet received: payload_len=%d hex=%s",
                len(payload), payload.hex(),
            )
            if len(payload) >= 29:
                st.serial_number = strict_ascii(payload[0:13])
                st.version = strict_ascii(payload[19:29])
            if len(payload) >= 34:
                st.water_level_ok = payload[33] == 1
            if len(payload) >= 37:
                st.water_volume = payload[36]
            st.mode_bytes = payload
            if len(payload) > _MACHINE_INFO_GRIND_SIZE_OFFSET:
                st.grinder.size = max(
                    payload[_MACHINE_INFO_GRIND_SIZE_OFFSET] - _GRIND_SIZE_RAW_OFFSET, 1
                )
            if len(payload) > _MACHINE_INFO_VOLTAGE_OFFSET:
                st.voltage = payload[_MACHINE_INFO_VOLTAGE_OFFSET]
            _LOGGER.info(
                "RD_MachineInfo parsed: serial=%r version=%r water_ok=%s mode=%s",
                st.serial_number, st.version, st.water_level_ok, self._machine_mode(),
            )
        elif response == Response.GEAR_REPORT:
            if len(payload) >= 4:
                st.grinder.position = struct.unpack_from("<I", payload, 0)[0]
        elif response == Response.CURRENT_WEIGHT2:
            if len(payload) >= 4:
                st.scale.weight = self._filter_weight(
                    struct.unpack_from("<f", payload, 0)[0]
                )
        elif response == Response.CURRENT_WEIGHT:
            # Same float32 layout as CURRENT_WEIGHT2 (20501) — a second
            # weight-telemetry cmd some firmwares/sessions send instead.
            if len(payload) >= 4:
                st.scale.weight = self._filter_weight(
                    struct.unpack_from("<f", payload, 0)[0]
                )
        elif response == Response.BREWER_TEMPERATURE:
            if len(payload) >= 4:
                raw = struct.unpack_from("<I", payload, 0)[0]
                # Knob-driven pushes carry LITERAL °C (hardware 2026-07-20:
                # payload 56 → 53 as the knob was turned down a few
                # degrees) — the old unconditional /10 showed 5.6 °C for a
                # 56 °C knob. Values above the machine's 98 °C physical
                # max can only be the ×10 encoding (the 4510-echo family),
                # so scale those down.
                st.brewer.temperature = raw / 10.0 if raw > 150 else float(raw)
                self._fire_event(
                    "settings", "brewer_knob", {"temperature": st.brewer.temperature}
                )
        elif response in (Response.GRINDER_BEGIN, Response.GRINDER_RUN_BEGIN):
            # GRINDER_RUN_BEGIN (40506) is the signal that actually fires
            # on real grinds — without it here, grinder.is_running stayed
            # False through an entire live grind (observed 2026-07-19).
            st.grinder.is_running = True
            st.state = DeviceState.GRINDING
        elif response == Response.GRINDER_STOP:
            st.grinder.is_running = False
            st.state = DeviceState.IDLE
            # 0 RPM is a real, meaningful reading here, not "unknown".
            st.grinder.speed = 0
        elif response == Response.BREWER_BEGIN:
            st.brewer.is_running = True
            st.state = DeviceState.BREWING
        elif response == Response.BREWER_STOP:
            st.brewer.is_running = False
            st.state = DeviceState.IDLE
        elif response == Response.BLOOM:
            st.state = DeviceState.BREWING
        elif response == Response.BREWER_PAUSE:
            st.state = DeviceState.PAUSED
        elif response == Response.BREWER_COFFEE_START:
            st.brewer.is_running = True
            st.state = DeviceState.BREWING
        elif response == Response.WATER_VOLUME:
            # Ignore stray frames arriving right after 8009 (MACHINE_SLEEPING)
            # so they can't repopulate water_poured before wake.
            if not st.is_sleeping and len(payload) >= 4:
                raw = struct.unpack_from("<f", payload, 0)[0]
                if math.isfinite(raw):
                    ml = raw / 1000.0
                    if _WATER_POURED_MIN_ML <= ml <= _WATER_POURED_MAX_ML:
                        st.brewer.water_poured = 0.0 if ml <= 0.0 else ml
        elif response == Response.IN_BREWER:
            # Knob-driven pour-page ENTRY snapshot (hardware 2026-07-20, T2
            # capture): 4× LE u32 (volume, temp_c, pattern, temp_c again).
            # This is NOT a brewing-started signal — the old is_running/
            # BREWING claim here made HA report "brewing" for a machine
            # merely sitting on its pour page.
            st.screen = "pour"
            if len(payload) >= 12:
                volume, temperature, pattern = struct.unpack_from("<3I", payload, 0)
                st.brewer.temperature = float(temperature)
                _LOGGER.info(
                    "POUR PAGE ENTRY: vol=%s temp=%sC pattern=%s",
                    volume,
                    temperature,
                    pattern,
                )
                # Knob-entry seed for the entities — a separate event type
                # from "brewer_knob" because the coordinator suppresses
                # the snapshot (not live turns) while an HA arm is in
                # flight, so it can't overwrite the entry push's values.
                self._fire_event(
                    "settings", "brewer_page_entry",
                    {"volume": volume, "temperature": temperature, "pattern": pattern},
                )
        elif response == Response.IN_GRINDER:
            # Grind-page entry snapshot: 2× LE u32 (size, rpm) — the size
            # is already in user units (hardware 2026-07-20: 9000 said 35
            # right after 8105's raw 65), so no -30 offset here. The RPM
            # is a setpoint, NOT a live spin reading — grinder.speed keeps
            # its "0 = not spinning" contract and is left alone.
            st.screen = "grind"
            if len(payload) >= 8:
                size, rpm = struct.unpack_from("<2I", payload, 0)
                if size:
                    st.grinder.size = size
                self._fire_event(
                    "settings", "grinder_knob", {"size": size, "rpm": rpm}
                )
        elif response == Response.IN_SCALE:
            st.screen = "scale"
        elif response in (Response.OUT_GRINDER, Response.OUT_BREWER, Response.OUT_SCALE):
            # Near-reliable (one missed 9006 in the T2 capture) — the
            # heartbeat home code corrects any miss on its next frame.
            st.screen = "home"
        elif response == Response.GRINDER_SIZE:
            if len(payload) >= 4:
                raw = struct.unpack_from("<I", payload, 0)[0]
                st.grinder.size = max(raw - _GRIND_SIZE_RAW_OFFSET, 1)
                # Knob turn on the grind page — internal "settings" event
                # (unit_change pattern): the coordinator mirrors it onto
                # the grind-size number entity, gated on the page being
                # open and nothing running (T6, 2026-07-20).
                self._fire_event("settings", "grinder_knob", {"size": st.grinder.size})
        elif response == Response.GRINDER_SPEED:
            if len(payload) >= 4:
                st.grinder.speed = struct.unpack_from("<I", payload, 0)[0]
                self._fire_event("settings", "grinder_knob", {"rpm": st.grinder.speed})
        elif response == Response.CURRENT_GRINDER:
            # Same LE u32 grind-size value as GRINDER_SIZE (identical -30
            # offset), but fires in contexts our own brew flow doesn't
            # otherwise trigger (standalone Grinder screen, calibration).
            # Also the calibration-done signal: the official app treats
            # value == 85 as "calibration complete" while a calibration is
            # in progress — RD_Grinder_Stop is NOT a valid completion
            # signal (fires early, as part of the sweep's own homing move;
            # see project memory xbloom-grinder-calibration-completion-
            # signal-saga).
            if len(payload) >= 4:
                raw = struct.unpack_from("<I", payload, 0)[0]
                st.grinder.size = max(raw - _GRIND_SIZE_RAW_OFFSET, 1)
                if st.is_calibrating_grinder and raw == _GRINDER_CALIBRATION_DONE_RAW:
                    st.is_calibrating_grinder = False
                    self._fire_event("notification", "grinder_calibration_complete")
        elif response == Response.CALIBRATE_START:
            # Best-effort only: at least one real unit never sends this —
            # async_calibrate_grinder() already sets the flag at send time.
            st.is_calibrating_grinder = True
        elif response == Response.MACHINE_SLEEPING:
            st.is_sleeping = True
            st.brewer.water_poured = None
        elif response in (Response.MACHINE_NOT_SLEEPING, Response.MACHINE_ACTIVITY):
            st.is_sleeping = False
        elif response == Response.BREWER_MODE:
            if len(payload) >= 4:
                raw = struct.unpack_from("<I", payload, 0)[0]
                if raw in _VALID_POUR_PATTERNS:
                    st.pour_pattern_live = raw
                    self._fire_event("settings", "brewer_knob", {"pattern": raw})
        elif response == Response.UNIT_CHANGE and len(payload) >= 12:
            # Machine-initiated display-units/water-source sync (e.g. the
            # user changed them on the touchscreen). Payload: 3 LE u32s —
            # weight unit, temp unit, water source. Fired as a "settings"
            # event (not "notification") so it reaches the coordinator
            # without surfacing on the notification event entity.
            weight_raw, temp_raw, water_raw = struct.unpack_from("<3I", payload, 0)
            self._fire_event(
                "settings", "unit_change",
                {"weight_unit": weight_raw, "temp_unit": temp_raw, "water_source": water_raw},
            )

        # ACK for a mode-switch command (cmd 11511) — the machine echoes the
        # newly-applied mode code back as its payload.
        if response == Response.EASYMODE_TYPE and len(payload) >= 4:
            st.mode_ack_hex = payload[:4].hex()
            _LOGGER.info("Mode switch ACK: mode=%s", self._machine_mode())

        if response in _NOTIFICATION_MAP:
            event_type = _NOTIFICATION_MAP[response]
            attrs: dict = {}
            if response == Response.BLOOM:
                if len(payload) >= 4:
                    attrs["pour_index"] = struct.unpack_from("<I", payload, 0)[0]
            elif response == Response.PODS:
                # xid is the first 6 raw payload bytes (12 hex chars,
                # hex-decoded to ASCII).
                attrs["xid"] = strict_ascii(payload[:6])
            elif response == Response.EASYMODE_BEGIN and len(payload) >= 4:
                raw = struct.unpack_from("<I", payload, 0)[0]
                if 0 <= raw <= 2:
                    attrs["slot"] = chr(ord("A") + raw)
            if (
                event_type in ("grinding_started", "grinding_complete")
                and st.is_calibrating_grinder
            ):
                # A grinder calibration sweep genuinely stops/restarts the
                # motor several times while searching for the zero
                # position — suppress the generic pair so an automation
                # listening for "my coffee grind finished" doesn't
                # false-trigger mid-calibration. grinder_calibration_* is
                # the dedicated signal for that.
                pass
            else:
                self._fire_event("notification", event_type, attrs)
        elif response == Response.ERROR_LACK_OF_WATER:
            # Bidirectional tank-state notification, not a one-shot error:
            # payload value 0 = empty, 1 = refilled — the firmware sends it
            # again on refill.
            value = struct.unpack_from("<I", payload, 0)[0] if len(payload) >= 4 else 0
            st.water_level_ok = value == 1
            _LOGGER.info(
                "RD_ErrorLackOfWater: value=%d (%s)",
                value,
                "restored" if value == 1 else "shortage",
            )
            if value == 1:
                self._fire_event("notification", "water_refilled")
            else:
                self._fire_event("error", "water_shortage")
        elif response in _ERROR_MAP:
            self._fire_event("error", _ERROR_MAP[response])
