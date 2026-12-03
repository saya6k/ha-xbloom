"""HA-side brew orchestration.

Cherry-picks BLE sequences from the upstream brAzzi64/xbloom-ble's
``python/xbloom.py`` (no upstream code is copied or vendored — see ADR-001).

Coffee brews go through ``_async_brew_coffee`` (inline sequence) rather
than the upstream PyBloom's ``XBloomClient.brew`` / ``brew_without_grinding``,
because we need two things that upstream API doesn't expose:
  - an 8022 (Back to Home) prelude — without it a coffee brew after a
    previous tea brew (4513) falls back to a center pour instead of the
    recipe's pattern
  - real bypass values in the 8102 packet — the vendored path always
    hardcodes ``set_bypass(0.0, 0.0, dose)`` which silently drops the
    YAML's ``bypass_volume`` / ``bypass_temperature``

Tea (``cup_type=4``) uses the firmware's dedicated tea commands
``4513``/``4512`` because the standard 8004 path does NOT trigger tea
mode (verified locally 2026-05-28 — no tea UI, no siphon). A coffee brew
after a tea brew grinds normally as long as ``_async_brew_coffee`` sends
ONLY 8022 before the standard sequence — an earlier QUIT prelude here
(RECIPE_STOP + BREWER_QUIT + GRINDER_QUIT + RECIPE_START_QUIT) was the
cause of the "grinder skips after tea" bug and has been removed
(confirmed 2026-05-29; see docs/en/brewing-notes.md).

Tea BLE sequence:

    8022  Back to Home          — reset machine UI state
    8102  Set Bypass            — bypass off, dose=0 (no beans)
    8104  Set Cup               — tea bounds (200, 0)
    4513  APP_TEA_RECIP_CODE    — tea recipe payload; see
                                  ``_build_tea_payload`` for the
                                  steep-separation/soak/siphon encoding
    4512  APP_TEA_RECIP_MAKE    — execute the queued tea recipe
"""
from __future__ import annotations

import asyncio
import logging
import math
import struct
import time

from .ble.client import ACK_TIMEOUT_RECIPE_SEND_S, ACK_TIMEOUT_S, XBloomClient
from .ble.constants import Command
from .ble.models import CupType, XBloomRecipe, build_recipe_payload

_LOGGER = logging.getLogger(__name__)

# Cherry-picked from the upstream xbloom-ble's python/xbloom.py CUP_TYPE_RANGES.
# Min is forced to 0.0 to match the safety-bypass pattern the upstream
# PyBloom uses for the coffee cup types (see its
# core/client.py ``brew_without_grinding`` cup_bounds — the upstream
# comment explains the 0 g telemetry issue that drives the bypass).
_TEA_CUP_BOUNDS = (200.0, 0.0)

# 8022 — RD_BackToHome. The upstream PyBloom kept this constant in
# XBloomResponse because the HCI capture only confirmed inbound use, but the
# brAzzi64 capture shows the official app sends it outbound at brew
# start. Hardcoded here as an int to avoid coupling to either enum.
_CMD_BACK_TO_HOME = 8022

# Minimum wall-clock spacing between recipe-chain steps, held IN ADDITION to
# waiting for each step's ACK. The two guard different failures and neither
# replaces the other: the ACK proves the command arrived, the delay gives the
# machine time to actually apply it before the next one lands. The same
# distinction is what the 8007/4506 back-to-back regression turned on — see
# ``coordinator.operations.async_pour``.
#
# These values are the spacing this integration shipped with before ACK
# gating was added (2026-07-19), restored rather than newly chosen. An
# intermediate version relied on the ACK alone and dropped them; that was
# reverted because "received" is not "applied", NOT because dropping them was
# shown to break anything.
#
# (A no-grind symptom initially blamed on dropping these floors turned out
# to be unrelated: it was the ratio footer byte truncating — see
# _build_coffee_recipe_payload. Restoring the floors did not change it;
# fixing the footer did, hardware-bisected 2026-07-19.)
_STEP_SETTLE_COFFEE_S = 1.0
_STEP_SETTLE_TEA_S = 2.0

# 8500 — Scale tare/zero. Cherry-picked from the upstream
# xbloom-ble's python/xbloom.py (CMD_TARE).
_CMD_TARE = 8500

# 8003/8014 — scale screen enter/exit. Raw literals in the official app
# (no CommandParams enum names): HomeActivity.onClickOperator3 sends 8003
# ACK-gated before opening its scale page, ScaleActivity.onBackPressed
# sends 8014 on leaving it (jadx 2026-07-19).
_CMD_SCALE_IN = 8003
_CMD_SCALE_QUIT = 8014

# 11510 — Easy Mode recipe send. Type-2 packet. See the upstream
# xbloom-ble's PROTOCOL.md "Easy Mode Slots — HCI Confirmed".
_CMD_EASY_RECIPE_SEND = 11510

# 11512 — Easy Mode slot order. Type-2 packet, hex-string payload.
# Confirmed as real (not a third-party embellishment) by decompiling the
# official app 2026-07-16: `com/xbloom/util/BleCodeFactory$Companion
# .easyModeRecipesOrder(String)` — see the command table in
# docs/en/protocol.md for the full validation sweep.
_CMD_EASY_RECIPE_ORDER = 11512

# Easy Mode slot flag byte. Cherry-picked from the upstream
# xbloom-ble's python/xbloom.py (slot_flags / SLOT_GRINDER_*).
# Bit 4 (0x10) = scale ON; lower nibble = grinder (0x02 ON / 0x04 OFF).
_SLOT_GRINDER_OFF = 0x04
_SLOT_GRINDER_ON = 0x02
_SLOT_SCALE_BIT = 0x10

_SLOT_INDEX_BY_LETTER = {"A": 0, "B": 1, "C": 2}


def slot_flags(scale_on: bool, grinder_on: bool) -> int:
    """Mirrors the upstream xbloom-ble's python/xbloom.py:slot_flags()."""
    flags = _SLOT_GRINDER_ON if grinder_on else _SLOT_GRINDER_OFF
    if scale_on:
        flags |= _SLOT_SCALE_BIT
    return flags


# Pattern byte for tea substeps. The official iOS app uses pattern 1
# (circular) for tea steeps — the same enum as coffee — NOT the 3 we
# previously borrowed from AML225's cloud-API JSON. Confirmed by a
# PacketLogger capture of the official app (2026-05-28); the old
# pattern=3 hack did NOT prevent flattening. See docs/en/brewing-notes.md
# "Open — tea multi-steep flattens into one pour".
_TEA_PATTERN_BYTE = 1

# Sub-threshold cap (ml) for the tea pour volume sent over the wire. The Omni
# Tea Brewer's siphon fires at ~120 ml (160 ml capacity − leaf), draining
# instantly with no real soak. The official app sends a sub-threshold pour
# and the firmware auto-tops-up past the threshold AFTER the soak to trigger
# the drain (observed 2026-05-29: 90 ml pour → soak → ~34 ml auto top-up →
# drain). So we cap the wire pour below the threshold and let the firmware do
# the top-up; the recipe keeps its authored volume. 90 ml is safely below the
# ~100-110 ml threshold for 5 g leaf. Heuristic — not the app's exact
# per-steep value (see docs/en/brewing-notes.md).
_TEA_SIPHON_CAP = 90


def _build_tea_payload(recipe: XBloomRecipe) -> bytes:
    """Tea recipe payload aligned to the official app's 4513 encoding.

    Per the 2026-05-28 PacketLogger capture a tea steep is a
    ``[substep][timing]`` pair (same layout as coffee's
    ``build_recipe_payload``) with three tea-specific differences that
    keep the firmware from flattening multi-steep recipes into one pour
    (``316 ml = 120 + 76 + 120`` — without a recognised steep boundary the
    firmware misreads the timing pause byte as another volume):

      - the pour volume is capped at ``_TEA_SIPHON_CAP`` (90 ml) so the
        firmware soaks then auto-tops-up to drain; the recipe keeps its
        authored volume
      - substep pattern byte = 1 (circular), not the old pattern=3 hack
      - the timing block carries the soak time in byte[1] (nonzero) —
        coffee leaves byte[1] = 0; this nonzero byte is the apparent
        steep-separation marker. byte[0] (inter-pour wait) is 0.
      - footer is ``[grind_size, ratio×10]`` (mirrors ``encode_recipe``),
        not ``[grind_size, total_water×10]``

    Steep separation is confirmed working on hardware (2026-05-29) — the
    pattern 3→1 change was the fix. The soak time is written to byte[1]
    as a positive value scaled by 0.6: the firmware runs the idle wait at
    ~1.67× the byte, so 0.6×`pausing` makes the actual wait ≈ the recipe's
    seconds. The 0.6 scale is approximate (two coarse stopwatch points) —
    see brewing-notes.
    """
    parts: list[bytes] = []
    for i, pour in enumerate(recipe.pours):
        # Cap the wire pour below the siphon threshold; the firmware tops up
        # to drain after the soak. The recipe keeps its authored volume.
        remaining = min(pour.volume, _TEA_SIPHON_CAP)
        while remaining > 127:
            parts.append(struct.pack(
                "BBBB", 127, pour.temperature,
                _TEA_PATTERN_BYTE, int(pour.vibration),
            ))
            remaining -= 127
        if remaining > 0:
            parts.append(struct.pack(
                "BBBB", remaining, pour.temperature,
                _TEA_PATTERN_BYTE, int(pour.vibration),
            ))
        # Timing block: [inter_pour_wait, soak, rpm, flow]. The soak goes
        # in byte[1] (nonzero = steep boundary); byte[0] stays 0 — our
        # recipes have no separate inter-pour wait. Hardware calibration
        # (2026-05-29): the firmware reads byte[1] as a POSITIVE value and
        # runs the idle wait at ~1.67× it (byte 180 → ~300 s, 120 → ~180 s),
        # so scale `pausing` by 0.6 to make the actual wait ≈ the recipe's
        # seconds. Kept ≥1 so the byte stays nonzero (steep marker) and
        # clamped to 255. Scale is approximate — see brewing-notes.
        soak_byte = max(1, min(round(pour.pausing * 0.6), 255))
        flow_byte = int(pour.flow_rate * 10) & 0xFF
        rpm_byte = (recipe.rpm & 0xFF) if i == 0 else 0
        parts.append(struct.pack("BBBB", 0, soak_byte, rpm_byte, flow_byte))

    body = b"".join(parts)
    grind_byte = recipe.grind_size & 0xFF
    dose = int(recipe.bean_weight)
    ratio_byte = (int(recipe.total_water / dose * 10) & 0xFF) if dose > 0 else 0
    footer = struct.pack("BB", grind_byte, ratio_byte)
    return struct.pack("B", len(body)) + body + footer


def _build_coffee_recipe_payload(recipe: XBloomRecipe) -> bytes:
    """Build a recipe blob whose footer matches brAzzi64's ``encode_recipe``.

    The vendored ``build_recipe_payload`` writes ``total_water * 10`` as
    footer byte 2, but the machine expects ``ratio * 10`` (ratio =
    total_water / dose).  This is confirmed by the decompiled official app
    (``RecipeDetailActivity`` line 670: ``dose × grandWater ==
    totalPourVolume``) and every HCI capture in brAzzi64's PROTOCOL.md.

    In live brew the dose arrives via the separate ``8102`` command, so
    the wrong footer byte is sometimes tolerated.  In Easy Mode the
    machine must derive the dose from the stored recipe blob — if the
    footer encodes ``total_water * 10`` instead of ``ratio * 10`` the
    machine computes the wrong dose and may skip grinding entirely (hot
    water only).

    Body encoding (substep chunking, timing blocks, length byte) is
    identical to the vendored builder — only the footer byte 2 correction
    is applied.
    """
    # Reuse the vendored builder for the body; only the footer needs
    # correcting.
    vendored = build_recipe_payload(recipe)
    body_content = vendored[1:-2]  # strip length byte + [grind_byte, water_byte]

    grind_byte = recipe.grind_size & 0xFF
    total_water = sum(p.volume for p in recipe.pours)
    # The whole grams 8102 sends (_async_arm_coffee): 8001 carries no dose,
    # so the firmware checks this byte against int(dose), not the float.
    dose = int(recipe.bean_weight)
    ratio = (total_water / dose) if dose > 0 else 0
    # CEIL, never truncate (root-caused on hardware 2026-07-19): the firmware
    # reconstructs the expected total as dose × ratio_byte/10, and if that
    # lands BELOW the pours' actual sum it silently downgrades the whole brew
    # to no-grind — 8001 is ACKed, the pours run, the grinder never starts,
    # no error is reported. 18g/250ml truncated to 138 (18×13.8 = 248.4 <
    # 250) and never ground; the same recipe with 139 (250.2) or 140 (252)
    # grinds, so a small overshoot is tolerated while any undershoot is
    # fatal. ceil keeps the overshoot under 0.1×dose ≤ 1.8ml. App-made
    # recipes can't hit this because the app UI forces dose × grandWater to
    # equal the pour sum exactly (Water_Powder_Error otherwise).
    # min(…, 255) clamps instead of wrapping: a ratio over 25.5 (e.g. a
    # 10g/300ml brew) used to alias to a tiny byte via & 0xFF, guaranteeing
    # the downgrade above. 255 is the closest the wire format can express.
    ratio_byte = min(math.ceil(ratio * 10), 0xFF)

    body_len = len(body_content)
    footer = struct.pack("BB", grind_byte, ratio_byte)
    return struct.pack("B", body_len) + body_content + footer


def _cup_value(recipe: XBloomRecipe) -> int:
    cup = recipe.cup_type
    return int(cup.value if hasattr(cup, "value") else cup)


def is_tea_recipe(recipe: XBloomRecipe) -> bool:
    return _cup_value(recipe) == int(CupType.TEA)


# Cup bounds for coffee brews. Two tables match the vendored
# ``XBloomClient.brew`` / ``brew_without_grinding`` values — the no-grind
# variant uses min=0 to bypass the 0 g telemetry safety check that the
# upstream PyBloom comment documents.
_COFFEE_CUP_BOUNDS_GRIND = {1: (80.0, 40.0), 2: (90.0, 40.0), 3: (90.0, 40.0)}
_COFFEE_CUP_BOUNDS_NO_GRIND = {1: (80.0, 0.0), 2: (90.0, 0.0), 3: (90.0, 0.0)}
_COFFEE_CUP_BOUNDS_DEFAULT = (90.0, 40.0)


async def async_execute_recipe(
    client: XBloomClient,
    recipe: XBloomRecipe,
    *,
    bypass_volume: float = 0.0,
    bypass_temperature: float = 0.0,
) -> None:
    """Route a recipe to the correct BLE flow.

    Tea recipes take the cherry-picked sequence in ``_async_brew_tea``.
    Coffee recipes go through ``_async_brew_coffee``, which mirrors the
    vendored ``XBloomClient.brew`` sequence but adds an 8022 reset prelude
    (matches brAzzi64/xbloom-ble) and threads ``bypass_volume`` /
    ``bypass_temperature`` from the YAML into the 8102 packet — the
    vendored path always hardcoded those to zero.
    """
    if is_tea_recipe(recipe):
        await _async_brew_tea(client, recipe)
        return
    await _async_brew_coffee(
        client, recipe,
        bypass_volume=bypass_volume,
        bypass_temperature=bypass_temperature,
    )


class BrewStartUnconfirmed(Exception):
    """8002 was sent but the machine never confirmed the brew started."""


_BREW_START_TIMEOUT_S = 8.0
_BREW_STARTED_LABELS = frozenset({"starting", "brewing"})
_BREW_REFUSED_LABELS = frozenset({"water_shortage", "no_beans"})


async def _async_verify_brew_started(
    client: XBloomClient, *, timeout: float = _BREW_START_TIMEOUT_S
) -> str:
    """Confirm a committed coffee brew actually started, from machine state.

    The 8002 echo ACK is not the signal — the machine's own raw status
    heartbeat is. Watches ``client.status.raw_state_label`` for:

    - ``starting``/``brewing`` → the brew is underway; return the label.
      (The normal case: our brews auto-proceed within ~1-4s of 8002.)
    - ``water_shortage``/``no_beans`` → the machine refused; raise, so the
      caller reports a real reason instead of pretending the brew runs.
    - nothing within ``timeout`` → raise. Fail closed: previously the code
      just assumed the brew had started, which a real stall (observed
      2026-07-19: the machine sat in ``awaiting_confirm`` on its own
      screen) turned into silent wrongness.

    Deliberately sends NO follow-up command on a stall. Third-party notes
    (HomoLand/Janczykkkko) claim 40518 acts as "start" from
    awaiting-confirm on their unit; tried live on this machine 2026-07-19
    and it bounced the state back to ``recipe_loaded`` instead of starting
    — consistent with this project's earlier refutation of the
    40518-as-start claim. The machine's own confirm screen wants a human,
    and the error message says so.
    """
    deadline = asyncio.get_running_loop().time() + timeout
    label = None
    while asyncio.get_running_loop().time() < deadline:
        label = client.status.raw_state_label
        if label in _BREW_STARTED_LABELS:
            return label
        if label in _BREW_REFUSED_LABELS:
            raise BrewStartUnconfirmed(f"machine refused the brew: {label}")
        await asyncio.sleep(0.1)
    if label == "awaiting_confirm":
        raise BrewStartUnconfirmed(
            "machine is waiting for confirmation on its own screen"
        )
    raise BrewStartUnconfirmed(f"no start confirmation within {timeout:.0f}s")


async def _ack_step(
    client: XBloomClient,
    command: int,
    data: list | None = None,
    *,
    raw: bytes | None = None,
    timeout: float = ACK_TIMEOUT_S,
    settle: float,
) -> None:
    """Send one recipe-chain step: wait for its ACK, then hold the floor.

    Raises ``AckTimeout`` if the machine never echoes the command, which
    aborts the caller's whole chain. The ACK wait counts toward ``settle``
    rather than adding to it, so a fast ACK does not make the sequence any
    slower than the fixed-delay version it replaced — see
    ``_STEP_SETTLE_COFFEE_S`` for why the floor exists at all.
    """
    started = time.monotonic()
    await client.send_and_wait(command, data, raw=raw, timeout=timeout)
    remaining = settle - (time.monotonic() - started)
    if remaining > 0:
        await asyncio.sleep(remaining)


async def _async_arm_coffee(
    client: XBloomClient,
    recipe: XBloomRecipe,
    *,
    bypass_volume: float = 0.0,
    bypass_temperature: float = 0.0,
) -> None:
    """Queue a coffee recipe on the machine without starting it.

    Everything ``_async_brew_coffee`` sends up to and including the
    recipe-send command (8001/8004) — the "arm" half of the two-stage
    manual execute-recipe button flow (2026-07-18). The matching "go"
    step is a bare ``client.execute_coffee_recipe()`` (8002), with no
    payload to carry over — see ``async_confirm_recipe``.

    Mirrors ``send_brew_packets`` from brAzzi64/xbloom-ble plus the
    grind/no-grind cup-bound split from the vendored ``XBloomClient``.
    Bypass values come from the YAML's ``bypass_volume`` /
    ``bypass_temperature`` (0 = bypass disabled).

    **Every step is ACK-gated AND floor-spaced** (2026-07-19, see
    ``_ack_step``). Each command waits for the machine to echo it before
    the next is sent — an ``AckTimeout`` aborts the whole chain — and the
    step additionally holds ``_STEP_SETTLE_COFFEE_S`` of wall clock.

    The ACK was added because fixed spacing alone could not tell a
    delivered step from a dropped one: a missed 8102 still ran on to the
    8002 execute, starting a brew against a recipe the machine never
    received. The official app chains these same commands from each
    other's success callbacks for the same reason
    (``RecipeDetailActivity.sendBypassJ15`` → ``sendCupJ15`` →
    ``sendCodeJ15`` → ``readyToGo``).

    The floor was kept because the ACK alone is **not** sufficient — it
    means "received", not "applied" — and because it is the spacing this
    integration already shipped with. See ``_STEP_SETTLE_COFFEE_S``,
    including the unresolved no-grind observation recorded there.
    """
    if not client.is_connected:
        raise ConnectionError("xBloom not connected")

    grinding = recipe.grind_size > 0 and recipe.bean_weight > 0
    # dose (sent via 8102) must track the recipe's actual weighed dose
    # regardless of whether the grinder runs -- `grinding` only decides the
    # opcode (8001 vs 8004) and cup-bounds table below. Hardware-confirmed
    # 2026-07-15: sending dose=0 to 8102 (the old `if grinding else 0`
    # behavior) makes the machine silently never arm the 8004 (no-grind)
    # recipe -- no refusal notification, just permanent silence -- even
    # when the 8004 payload's own footer ratio byte is healthy. This broke
    # every no-grind ("pre-ground coffee") recipe, the entire point of the
    # grind_size=0 feature.
    dose = int(recipe.bean_weight) if recipe.bean_weight > 0 else 0

    _LOGGER.info(
        "Coffee brew arm: %s (grind=%s, dose=%dg, bypass=%.0fml@%.0f°C)",
        recipe.name, grinding, dose, bypass_volume, bypass_temperature,
    )

    # Each step waits for the machine's own ACK before the next is sent,
    # rather than guessing a delay — see ``_ack`` below.

    # ── Reset prelude ───────────────────────────────────────────────────
    # 8022 (Back to Home) only. A PacketLogger capture of the official app
    # going tea→coffee (2026-05-28) showed it sends NO mode-exit commands —
    # just BYPASS/CUP/AUTO/EXECUTE — and grinds fine on the first coffee after
    # a tea brew. An earlier QUIT prelude here (RECIPE_STOP + BREWER_QUIT +
    # GRINDER_QUIT + RECIPE_START_QUIT) turned out to be the CAUSE of the
    # "grinder skips after tea" bug, not a cure; removing it restored grinding
    # after tea (confirmed 2026-05-29: grind + spiral pour + temperature +
    # vibration all correct). 8022 is kept — it independently restores
    # pour-pattern interpretation, so it stays.
    await _ack_step(client, _CMD_BACK_TO_HOME, settle=_STEP_SETTLE_COFFEE_S)

    # 8102 — Bypass + dose. The dose byte is REQUIRED for the grinder
    # (vendored comment: "Even when bypass water is disabled, dose MUST
    # be set!"). Non-zero ``bypass_volume`` / ``bypass_temperature``
    # enable the post-brew bypass dispense.
    await _ack_step(
        client, Command.SET_BYPASS,
        client._bypass_args(bypass_volume, bypass_temperature, dose),
        settle=_STEP_SETTLE_COFFEE_S,
    )

    # 8104 — Cup bounds. Grind path uses min=40; no-grind path uses
    # min=0 to bypass the 0 g telemetry safety check.
    #
    # Unconfirmed alternative theory (Janczykkkko/xbloom-ble): this same
    # payload shape (01 + f32×2) is "stage preheat temps" (default
    # 110.0/90.0), not cup weight bounds. Deliberately NOT adopted:
    # hardware-tested 2026-07-15, no observable difference in behavior or
    # RD_BREWER_TEMPERATURE telemetry across 4 separate brews regardless of
    # the value sent (BLE telemetry can't confirm or refute either theory
    # on this unit), and — more importantly — the values below already
    # brew correctly in practice, so there's no working code to fix. Two
    # other Janczykkkko semantic/behavioral claims tested this same session
    # (an 18g dose cap, cmd 40518 = "start") both turned out to be wrong on
    # direct hardware test, even though their lower-level protocol
    # structure (CRC, command IDs, footer encoding) checked out — so this
    # one isn't trusted on cross-claim credibility alone either.
    bounds_table = _COFFEE_CUP_BOUNDS_GRIND if grinding else _COFFEE_CUP_BOUNDS_NO_GRIND
    cup_max, cup_min = bounds_table.get(_cup_value(recipe), _COFFEE_CUP_BOUNDS_DEFAULT)
    await _ack_step(
        client, Command.SET_CUP, client._cup_args(cup_max, cup_min),
        settle=_STEP_SETTLE_COFFEE_S,
    )

    # Recipe: 8001 (APP_RECIPE_SEND_AUTO, with grinding) or 8004
    # (APP_RECIPE_SEND_MANUAL, no grinding). Longer deadline — the app
    # raises this one step to 3000 ms because the machine legitimately
    # takes longer to accept a full recipe payload.
    payload = _build_coffee_recipe_payload(recipe)
    recipe_cmd = (
        Command.RECIPE_SEND_AUTO if grinding
        else Command.RECIPE_SEND_MANUAL
    )
    await _ack_step(
        client, recipe_cmd, raw=payload,
        timeout=ACK_TIMEOUT_RECIPE_SEND_S, settle=_STEP_SETTLE_COFFEE_S,
    )


async def _async_brew_coffee(
    client: XBloomClient,
    recipe: XBloomRecipe,
    *,
    bypass_volume: float = 0.0,
    bypass_temperature: float = 0.0,
) -> None:
    """Coffee brew sequence with optional bypass support.

    Single-shot form: ``_async_arm_coffee`` followed by the same 1.0s
    spacing and the 8002 execute, unchanged from before the arm/confirm
    split (2026-07-18) — used by ``async_execute_recipe`` (the
    execute_recipe service), which always brews in one call. See
    ``async_arm_recipe``/``async_confirm_recipe`` for the two-stage form
    (HA button and LLM tool).
    """
    await _async_arm_coffee(
        client, recipe,
        bypass_volume=bypass_volume, bypass_temperature=bypass_temperature,
    )
    # Kept as a fixed gap, unlike the arm chain above: in the app the
    # equivalent pause is the user reading its start dialog before
    # pressing Go, so there is no ACK to chain on here. The two-stage
    # button flow gets that gap for free from the real second press.
    await asyncio.sleep(1.0)

    # 8002 — Execute. Not ACK-gated (the echo says nothing about whether
    # the brew started); verified from the machine's own state heartbeat
    # instead, which is the real signal — see _async_verify_brew_started.
    await client.execute_coffee_recipe()
    await _async_verify_brew_started(client)


async def _async_arm_tea(client: XBloomClient, recipe: XBloomRecipe) -> bytes:
    """Queue a tea recipe on the machine without starting it.

    Everything ``_async_brew_tea`` sends up to and including 4513
    (APP_TEA_RECIP_CODE) — the "arm" half of the two-stage manual
    execute-recipe button flow (2026-07-18). Returns the built payload:
    unlike coffee's bare 8002, tea's "go" step (4512) must re-send these
    exact bytes (matches the firmware's expected sequence — see below),
    so the caller needs them back to hand to ``async_confirm_recipe``.

    **ACK-gated like the coffee chain** (2026-07-19), on top of the
    existing 2.0 s spacing rather than instead of it — see
    ``_STEP_SETTLE_TEA_S`` and the coffee chain's docstring for why the
    delay could not simply be dropped. The 2.0 s value is unchanged from
    when it was chosen after a 0.3 s attempt saw the firmware ACK only
    the first command and silently drop the rest (2026-05-13).

    Hardware-probed 2026-07-19: the tea steps ACK in 379/420/418/481 ms,
    so 4513 does acknowledge and the gating is real rather than a no-op.
    That probe sent 8022/8102/8104/4513 and deliberately never sent 4512,
    so nothing brewed — the full tea path is still unverified end to end.
    """
    if not client.is_connected:
        raise ConnectionError("xBloom not connected")

    _LOGGER.info(
        "Tea brew arm: %s — %d steep(s)", recipe.name, len(recipe.pours),
    )

    # 8022 — Back to Home. Cleanly resets any lingering recipe / scale
    # screen state on the machine before we start a new sequence.
    await _ack_step(client, _CMD_BACK_TO_HOME, settle=_STEP_SETTLE_TEA_S)

    # 8102 — Bypass off, dose=0. Tea has no weighed bean dose; sending
    # this still tells the firmware "no grinder, no bypass".
    await _ack_step(
        client, Command.SET_BYPASS, client._bypass_args(0.0, 0.0, 0),
        settle=_STEP_SETTLE_TEA_S,
    )

    # 8104 — Cup bounds for tea (200, 0). brAzzi64 reports the firmware
    # tolerates any value here, but matching the cloud-API tea defaults
    # avoids any chance of a scale-overflow guard tripping.
    cup_max, cup_min = _TEA_CUP_BOUNDS
    await _ack_step(
        client, Command.SET_CUP, client._cup_args(cup_max, cup_min),
        settle=_STEP_SETTLE_TEA_S,
    )

    # 4513 — APP_TEA_RECIP_CODE. The ONLY known way to actually trigger
    # tea mode on the firmware (tea-cup UI icon, soak timer, internal
    # siphon-drain). Verified 2026-05-28: the standard 8004 path with
    # tea cup bounds (200, 0) was tested and the firmware did NOT enter
    # tea mode — it just brewed as no-grind multi-pour coffee. So
    # 4513/4512 is mandatory for real tea behavior.
    #
    # A coffee brew after this grinds normally as long as
    # ``_async_brew_coffee`` sends only its 8022 prelude — no tea-mode
    # exit command is needed (see its module docstring).
    #
    # ``_build_tea_payload`` encodes steep separation / soak / siphon
    # handling; see its docstring for the current (pattern=1) encoding.
    payload = _build_tea_payload(recipe)
    await _ack_step(
        client, Command.TEA_RECIPE_CODE, raw=payload,
        timeout=ACK_TIMEOUT_RECIPE_SEND_S, settle=_STEP_SETTLE_TEA_S,
    )
    return payload


async def _async_brew_tea(client: XBloomClient, recipe: XBloomRecipe) -> None:
    """Send the tea brew sequence over an already-connected client.

    Single-shot form: ``_async_arm_tea`` followed by the same 2.0s
    spacing and re-sending the payload as 4512, unchanged from before the
    arm/confirm split (2026-07-18) — used by ``async_execute_recipe``
    (the execute_recipe / execute_tea_recipe services and every LLM
    tool), which always brews in one call. See
    ``async_arm_recipe``/``async_confirm_recipe`` for the two-stage
    manual-button form.
    """
    payload = await _async_arm_tea(client, recipe)
    # Fixed gap for the same reason as the coffee path — see
    # ``_async_brew_coffee``.
    await asyncio.sleep(2.0)

    # 4512 — APP_TEA_RECIP_MAKE. Execute. Re-sends the payload here rather
    # than an empty execute (matches the firmware's expected sequence).
    # ACK-gated on the plain command echo — unlike coffee's 8002, that is
    # how the hardware-verified third-party implementations confirm this
    # one (HomoLand start_tea: _drain_for_command(CMD_TEA_RECIPE_MAKE)).
    await client.send_and_wait(
        Command.TEA_RECIPE_MAKE, raw=payload, timeout=ACK_TIMEOUT_RECIPE_SEND_S,
    )


async def async_arm_recipe(
    client: XBloomClient,
    recipe: XBloomRecipe,
    *,
    bypass_volume: float = 0.0,
    bypass_temperature: float = 0.0,
) -> bytes | None:
    """Queue a recipe (coffee or tea) on the machine without starting it —
    the "arm" half of the two-stage execute-recipe flow (the HA button
    and the xbloom__execute_recipe LLM tool; the execute_recipe /
    execute_tea_recipe services call ``async_execute_recipe`` directly
    and always brew in one call).

    Returns whatever ``async_confirm_recipe`` needs to send the matching
    "go" command: ``None`` for coffee (confirm sends a bare 8002) or the
    built tea payload for tea (confirm re-sends those exact bytes).
    """
    if is_tea_recipe(recipe):
        return await _async_arm_tea(client, recipe)
    await _async_arm_coffee(
        client, recipe,
        bypass_volume=bypass_volume, bypass_temperature=bypass_temperature,
    )
    return None


async def async_confirm_recipe(
    client: XBloomClient, *, is_tea: bool, tea_payload: bytes | None = None
) -> None:
    """Send the "go" command for a recipe previously queued by
    ``async_arm_recipe`` — the second half of the two-stage manual
    execute-recipe button flow.
    """
    if is_tea:
        if tea_payload is None:
            raise ValueError("tea_payload is required to confirm a tea recipe")
        await client.send_and_wait(
            Command.TEA_RECIPE_MAKE, raw=tea_payload,
            timeout=ACK_TIMEOUT_RECIPE_SEND_S,
        )
    else:
        await client.execute_coffee_recipe()
        await _async_verify_brew_started(client)


async def async_tare(client: XBloomClient) -> None:
    """Zero the scale (cmd 8500).

    Mirrors ``send_command.py tare`` in the upstream xbloom-ble. No payload.
    """
    if not client.is_connected:
        raise ConnectionError("xBloom not connected")
    _LOGGER.info("Scale tare")
    await client._send_command(_CMD_TARE)


async def async_enter_scale(client: XBloomClient) -> None:
    """Show the scale screen on the machine (cmd 8003). No payload."""
    if not client.is_connected:
        raise ConnectionError("xBloom not connected")
    _LOGGER.info("Scale screen enter")
    await client._send_command(_CMD_SCALE_IN)


async def async_exit_scale(client: XBloomClient) -> None:
    """Leave the scale screen on the machine (cmd 8014). No payload."""
    if not client.is_connected:
        raise ConnectionError("xBloom not connected")
    _LOGGER.info("Scale screen exit")
    await client._send_command(_CMD_SCALE_QUIT)


async def async_write_easy_slots(
    client: XBloomClient,
    slot_recipes: dict,
    *,
    scale_on: bool = True,
) -> None:
    """Write all three Easy Mode slots A/B/C in one batch (cmd 11510, type-2).

    ``slot_recipes`` must have all three keys — ``{"A": XBloomRecipe, "B":
    XBloomRecipe, "C": XBloomRecipe}``.

    Live-verified on real hardware (2026-07-15, cross-referenced against
    Janczykkkko/xbloom-ble's independent HCI capture): the machine only
    *persists* an Easy Mode slot batch when all three are written
    back-to-back in one session. Writing a single slot gets ACKed but
    leaves the machine hung at status ``0x43`` (saving) showing RETRY —
    it never reaches ``0x25`` (saved) / idle. Completing the other two
    slots immediately unsticks it (an ``0xf8`` notification, then
    ``0x43`` → ``0x25`` → idle). There is no way to read a slot's current
    contents back from the machine, so callers must always supply all
    three — coordinator.async_write_easy_slot fills in the two the caller
    didn't ask to change from its own local record of what HA last wrote.

    Mirrors ``send_command.py slot`` plus ``build_slot_packet`` /
    ``slot_flags`` in the upstream xbloom-ble. The ``grinder_on`` flag is derived
    per-recipe (any positive grind_size + bean_weight implies the slot
    should grind).

    Payload layout per slot (after the header / type / cmd / len / 0x01
    prefix that build_command_raw applies): ``[slot_index][flags][recipe_hex]``.

    After all three slots, sends cmd 11512 (Easy Mode slot order) once —
    confirmed as a real official-app call, not a third-party embellishment
    (decompiled `BleCodeFactory$Companion.easyModeRecipesOrder()`
    2026-07-16). Our A/B/C batch write already reaches idle without it
    (2026-07-15 hardware confirmation, above), so its effect here is
    untested — sent to match official-app behavior now that it's known to
    be real, not because we've observed it change anything.
    """
    if not client.is_connected:
        raise ConnectionError("xBloom not connected")
    missing = [letter for letter in _SLOT_INDEX_BY_LETTER if letter not in slot_recipes]
    if missing:
        raise ValueError(f"slot_recipes missing entries for: {missing}")

    for letter, slot_index in _SLOT_INDEX_BY_LETTER.items():
        recipe = slot_recipes[letter]
        grinder_on = recipe.grind_size > 0 and recipe.bean_weight > 0
        flags = slot_flags(scale_on, grinder_on)
        recipe_blob = _build_coffee_recipe_payload(recipe)
        payload = bytes([slot_index, flags]) + recipe_blob

        _LOGGER.info(
            "Easy slot write: %s ← %s (grinder=%s scale=%s, %d-byte recipe)",
            letter, recipe.name, grinder_on, scale_on, len(recipe_blob),
        )
        # Type-2 packet: brAzzi64 build_packet_type2(11510, hex_data). Our
        # vendored build_command_raw produces the same bytes when type_code=2.
        await client._send_command_raw(
            _CMD_EASY_RECIPE_SEND, payload, type_code=2,
        )
        # 0.8s, not 0.3s -- hardware-confirmed 2026-07-17 on the
        # pour_radius/vibration_amplitude GET *and* SET pairs (same 115xx
        # type-2 command family as 11510/11512 here): a 0.3s gap between
        # two back-to-back type-2 commands consistently drops the second
        # one's ACK; 0.8s consistently succeeds. Not independently
        # verified against 11510 itself (that would mean overwriting a
        # real Easy Mode slot to test), but the mechanism -- the machine
        # still busy replying to the previous type-2 command -- is a
        # transport-layer property of the command family, not specific to
        # which command it is.
        await asyncio.sleep(0.8)

    # [slot_count, then each slot's index in canonical A/B/C order] —
    # mirrors Mel0day/xbloom-ai-brew's default order payload ('03000102'),
    # the only concrete value observed for this frame. We always write all
    # three slots in fixed A/B/C order, so this is constant, not derived
    # per-call.
    order_payload = bytes([len(_SLOT_INDEX_BY_LETTER), *_SLOT_INDEX_BY_LETTER.values()])
    _LOGGER.info("Easy slot order: %s", order_payload.hex())
    await client._send_command_raw(_CMD_EASY_RECIPE_ORDER, order_payload, type_code=2)
    await asyncio.sleep(0.8)
