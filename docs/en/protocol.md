# xBloom Studio BLE protocol reference

> **This document covers xBloom Studio (BLE) only.** xBloom Original is a
> different machine on a Wi-Fi + cloud IoT protocol with no BLE control path —
> see [`protocol-original-j20.md`](./protocol-original-j20.md) for that
> (decompile-only, unverified) map.

> Source of truth — see [한국어](../ko/protocol.md) for the Korean translation
> (may lag). Written from this integration's own hardware captures and from
> statically decompiling the official Android app (`xbloom_coffee_release.apk`,
> via `androguard`/`jadx` — inspected as a zip/dex/source dump only, never
> published or redistributed). Supersedes reliance on the upstream
> `xbloom-ble/PROTOCOL.md` as the primary reference (that upstream was once
> vendored in-tree and has since been removed) — see
> [ADR-001](../../adr/001-clean-room-reimplementation-of-xbloom-ble.md) for
> why. Every claim below traces to either a live capture against real
> hardware or a specific decompiled class/method; anything not independently
> confirmed is marked as such rather than presented as fact.

## Packet framing

```
header(0x58 0x02) | dev_id | type | cmd(2, LE) | len(4, LE) | const(0x01) | payload | crc(2)
```

- **`type`** is `0x01` for the vast majority of outbound commands, and
  `0x02` for a specific family: mode switch (`11511`), Easy Mode slot writes
  (`11510`/`11512`), and pour-radius/vibration-amplitude GET/SET
  (`11506`–`11509`). Sending one of these as type-1 gets no response at all
  (hardware-confirmed 2026-07-17, standalone capture bypassing HA).
- **Response marker byte**, immediately after the length field (offset+9):
  `0xC1` for a type-1 command's response, `0xC2` for a type-2 command's
  response. Empirically `0xC0 | type_code` — every command this integration
  sent before 2026-07-17 happened to be type-1, so the type-2 marker went
  unnoticed until the 115xx family above needed it. A parser that only
  checks `0xC1` silently drops every type-2 response.
- **Max realistic packet length**: bounded at 256 bytes when parsing. The
  telemetry stream (weight/water-volume) floods at multi-Hz, and a
  false-positive header-byte match inside that noise can read a garbage
  4-byte length field — bounding it turns a would-be corrupted-buffer abort
  into a simple resync-and-skip.
- **Outbound writes are chunked to ≤100 bytes** (`min(100, mtu_size - 3)`,
  floor 20), matching the official app's fastble `setSplitWriteNum(100)`.
  The firmware reassembles a command from multiple BLE writes — write
  boundaries mid-packet are fine, since framing is header+length driven, not
  write-boundary driven. This matters for long payloads (`8001`/`8004`
  recipe sends, `11510` Easy Slot writes) on low-MTU paths (e.g. ESPHome BLE
  proxies) where a single unfragmented write could be truncated.
- **The `8100` MTU handshake gates everything.** The machine silently
  ignores every other command — no display wake, no LED, no `RD_MachineInfo`
  — until `8100` (payload `[185, 1]`) has been sent and acknowledged.
  Independently confirmed by a second, unrelated reverse-engineering effort
  (`cryptofishbug/xbloom-recipe-cli`'s firmware-switcher APK, inspected
  statically) — same command id, same "session primer" role, same
  power-cycle recovery advice. A follow-on `8101` puts the machine into
  YMODEM firmware-receive mode for OTA updates — out of scope for this
  integration, which never flashes firmware. See
  [Firmware update (OTA)](#firmware-update-ota).
- **Back-to-back type-2 commands need spacing.** A gap under ~0.5s between
  two type-2 sends (GET-then-GET, GET-then-SET, or two Easy Slot writes)
  reliably drops the *second* command's response — the machine appears to
  still be busy replying to the first. Hardware-confirmed at 0.3s (fails)
  vs. 0.8s/1.0s/1.5s (succeeds) across repeated trials; every type-2
  call site in this integration uses an 0.8s gap for margin.
- **CRC errors are deliberately ignored.** The official app's handler for a
  machine-reported CRC error (`ErrorCRCBleModel.excute()`) is an empty
  method — no resend, no user-facing surface, no reset. Do not "fix" this
  with a retransmit loop: resending on CRC error would be a divergence from
  the vendor client, not an improvement.

## Command table

Status legend: **Active** — this integration sends/handles it today, with a
confirmed payload shape. **Telemetry** — inbound, high-frequency, feeds a
sensor directly. **Present, unconfirmed** — a real command id (from the
vendored enum or the official app's own constant table) with no confirmed
payload semantics or call site in this integration; do not assume behavior
from the name alone.

### Outbound (`APP_*` and unprefixed setters)

| id | name | payload | status | notes |
| ---: | --- | --- | --- | --- |
| 3500 | `APP_GRINDER_START` | 3× LE u32 `(1000, size, speed)` | Active | manual + recipe grind; runs in Easy Mode too (hardware 2026-07-19 — see the 8001 note on the absent mode gate). The app's grind page sends `CodeModule(3500, "磨豆挡位调节开始", 1000, size, speed)` (jadx 2026-10-15) — the machine moves the burrs to `size`, then grinds. This integration sent it bare until 2026-10-15 (the size drifted before the grind began). 8006 alone reports no gear position over BLE while the page is armed (hardware 2026-10-15) |
| 3502 | `CMD_CALIBRATE_GRINDER` | `[1000]` fixed | Active | fire-and-forget; machine runs ~120s sweep autonomously |
| 3505 | `APP_GRINDER_STOP` | — | Active | manual-grind stop only, not whole-recipe |
| 4506 | `APP_BREWER_START` | volume, temp, flow, pattern | Active | manual pour |
| 4507 | `APP_BREWER_STOP` | — | Active | manual-pour stop only |
| 4508 | water-source set | LE u32 (0=tank,1=direct) | Active | `WaterSourceType.ordinal()`; J20-only values (8/50) don't apply to Studio |
| 4510 | `APP_BREWER_SET_TEMPERATURE` | LE u32 `round(temp_c × 10)` | Active | jadx 2026-07-19: `BrewerActivity.checkAndSetTemperature` sends it live from the pour page whenever the temperature slider changes; the app disables the slider while a pour is actually running. Hardware-confirmed same day: sending 880 (88.0 °C) gets an ACK whose payload echoes the parsed value as a float32 (`00005c44` = 880.0). RT/BP endpoints (jadx 2026-07-20): the app's pour-page slider spans 39–96 °C (`CoffeeConstantUtil.getTemperatureJ15RTBP`; 103–204 °F); at the min it transmits `TemperatureConstant.RT` = 20.0 °C, at the max `BP` = 98.0 °C, literal in between — the same branch feeds 4506's temperature field |
| 4512 | `APP_TEA_RECIP_MAKE` | — | Active | execute queued tea recipe |
| 4513 | `APP_TEA_RECIP_CODE` | tea recipe blob | Active | queues a tea recipe; **not** 8004 — see brewing-notes.md |
| 8001 | `APP_RECIPE_SEND_AUTO` | recipe blob | Active | coffee recipe, with grinding; the app picks 8001 vs 8004 on `recipe.isSetGrinderSize` (1 → 8001, else 8004). Its execute chain (`8102` bypass → `8104` cup → `8001`/`8004` → `8002`) has **no mode gate** — and hardware confirms none is needed (live 2026-07-19: the full chain ACKed and the grind stage began with the machine in Easy Mode; an earlier "Easy Mode ignores brew commands, water only" observation was a misattribution of the ratio-footer bug) |
| 8002 | `APP_RECIPE_EXECUTE` | — | Active | commits/starts the queued recipe |
| 8003 | *(no enum name — raw literal in the app)* | — | Active | "电子秤功能进入指令" — show the scale screen on the machine; the app sends it ACK-gated before opening its own scale page (`HomeActivity.onClickOperator3`). Hardware-confirmed live 2026-07-19: ACKed, machine's status code walks home `0x01` → `0x04` → `0x05` (scale screens); note the knob-entry reports 9002/9008 did NOT fire on this BLE-commanded path |
| 8004 | `APP_RECIPE_SEND_MANUAL` | recipe blob | Active | coffee recipe, no grinding (bypass) — see 8001 for how the app chooses between them |
| 8005 | weight display unit | LE u32 (0=ml, 1=g, 2=oz) | Active | `WeightUnitType`, sent by the app's g/ml/oz buttons. Must be a full u32 like every int `CodeModule`: a 1-byte payload is ACKed but ignored (hardware 2026-10-15, on 8010) |
| 8006 | `APP_GRINDER_IN` | size, speed | Active | "enter grind screen"; sent internally before manual/recipe grind. The app also **re-sends it as the live adjuster** (`GrinderActivity.adjustGrinder`, best-effort/no-fail-dialog) whenever the grind-size/RPM sliders change while on the grind page and not running — the re-send ACKs cleanly on hardware (live 2026-07-19), and the grind page opens in Easy Mode too (reported via 8023 index `0x02`) |
| 8007 | `APP_BREWER_IN` (enum name `RD_BREWER_IN`) | — | Active | "enter pour screen"; sent for app parity before manual pour, not required. Opens the pour screen (status/8023 code `0x03`) — though one live run showed no code emission after it, so the report is not fully consistent |
| 8010 | temperature display unit | LE u32 (0=°F, 1=°C) | Active | the app's °C button sends 1, °F sends 0. Hardware 2026-10-15: `[0]` switched the Studio to °F (solo pour page RT 104 / 203 BP), `[1]` back to °C; a 1-byte payload was ACKed and changed nothing |
| 8012 | `APP_GRINDER_QUIT` | — | Active | leave the grind page — cancel from an armed manual grind |
| 8013 | `APP_BREWER_QUIT` | — | Active | leave the pour page — cancel from an armed manual pour |
| 8014 | *(no enum name — raw literal in the app)* | — | Active | "退出称重页面" — leave the scale screen; the app sends it from its scale page's back handler (`ScaleActivity.onBackPressed`). Hardware-confirmed live 2026-07-19: ACKed, status returns to home `0x01` |
| 8016 | `APP_BREWER_SET_PATTERN` | LE u32 pattern code | Active | jadx 2026-07-19: `BrewerActivity.checkAndSetSpiral` sends it live from the pour page whenever a pattern is tapped; disabled while a pour is running. Hardware: ACKed same day (empty-payload echo) |
| 8017 | `APP_RECIPE_START_QUIT` | — | Active | dismiss the machine's own "insert pod" prompt, and cancel from an armed recipe |
| 8018 | `APP_GRINDER_PAUSE` | — | Active | manual-grind pause only, not whole-recipe |
| 8019 | `APP_BREWER_PAUSE` | — | Active | manual-pour pause only |
| 8020 | `APP_GRINDER_RESTART` | — | Active | manual-grind resume |
| 8021 | `APP_BREWER_RESTART` | — | Active | manual-pour resume |
| 8022 | `RD_BackToHome` (outbound despite the name) | — | Active | UI-state reset, sent at the start of every recipe |
| 8100 | MTU handshake | `[185, 1]` | Active | see Packet framing above; blocks all other commands until sent |
| 8101 | firmware update start (`开始固件升级`) | — | Decompile-confirmed, never sent | see [Firmware update (OTA)](#firmware-update-ota) |
| 8102 | `APP_SET_BYPASS` | (max, min) cup-weight floats | Active | confirmed against the official app's `setCup`, not "preheat stage temps" as a third-party capture once claimed |
| 8103 | display brightness (`RD_LetType`) | one of `{1, 8, 15}` | Active | 3 fixed levels (L1/L2/L3); no GET counterpart |
| 8104 | `APP_SET_CUP` | (max, min) cup-weight floats | Active | same shape as 8102; used for the coffee/tea cup-bounds set |
| 11506 | pour-radius GET | — | Active | type-2; response is LE u32 at payload offset 0 |
| 11507 | pour-radius SET | LE u32 | Active | type-2; 5 discrete levels, ±80 around a per-device center from the cloud API |
| 11508 | vibration-amplitude GET | — | Active | type-2 |
| 11509 | vibration-amplitude SET | LE u32 | Active | type-2; 6 discrete levels |
| 11510 | `RD_EASYMODE_RECIPE_SEND` (outbound) | slot recipe blob | Active | type-2; all three slots (A/B/C) must be sent per batch, no single-slot write |
| 11511 | `RD_EASYMODE_TYPE` (outbound: mode switch) | mode code | Active | type-2; retries on ACK timeout while the machine reports sleeping |
| 11512 | `RD_EASYMODE_RECIPE_ORDER` (outbound) | hex-string `[3,0,1,2]` | Active | type-2; sent after an Easy Slot batch write |
| 40518 | whole-recipe pause | — | Active | `AppJ15AutoManager.pause()`; only for recipe-mode brews, not manual grind/pour |
| 40519 | `APP_RECIPE_STOP` | — | Active | whole-recipe stop |
| 40524 | whole-recipe restart/resume | — | Active | pairs with 40518 |
| 8500 | scale tare | — | Active | `CMD_TARE`, cherry-picked from `xbloom-ble`. Works from ANY screen, not just the scale page (hardware 2026-07-20: sent from the home screen with ~100 g on the scale — ACKed, weight snapped to 0.0 immediately) — but the machine then switches its own display to the scale page (`0x04` → `0x05`) as a side effect |

### Inbound (`RD_*`)

| id | name | payload | status | notes |
| ---: | --- | --- | --- | --- |
| 8009 | `RD_MachineSleeping` | — | Active | sets sleep flag; gates the wake-retry of every user action and settings push. While it is set, 20501 carries a fixed 50.0 (see 20501) |
| 8011 | `RD_MachineNotSleeping` | — | Active | clears sleep flag |
| 8015 | `RD_UNIT_CHANGE` | 3× LE u32 (weight/temp/water-source unit) | Active | pushed when units are changed on the machine's own touchscreen; same codes as 8005/8010/4508 (the app stores them as-is in `DeviceUnitBleModel`). Not sent back after an app-side 8005/8010 SET (hardware 2026-10-15) |
| 8023 | `RD_MachineActivity` | LE u32 `index` | Active | clears sleep flag unconditionally. `index` mirrors the raw status-heartbeat state code (live-confirmed 2026-07-19: `0x01` home, `0x1F` recipe loaded, `0x1E` awaiting confirm, `0x22` starting arrived in lock-step on both channels) — but not always as a strict pair: opening the grind page in Easy Mode produced 8023 `index=0x02` with **no** matching raw heartbeat frame, so 8023 is the more complete page-change channel. This integration reads state from the heartbeat frames and leaves `index` unused. App-side consumption (jadx): `index == 1` (home) is re-posted as a bus event that `AppJ15AutoManager` treats as end-of-session for its auto-brew tracking; `TeaAutoFragment` refreshes its pour list on `index == 35` |
| 8105 | `RD_GRINDER_SIZE` | LE u32, `-30` offset | Telemetry | live grind-size knob |
| 8106 | `RD_GRINDER_SPEED` | LE u32 | Telemetry | live RPM; zeroed explicitly on grind-stop (0 is a real reading, not "unknown") |
| 8107 | `RD_BREWER_MODE` | LE u32, 0/1/2 | Telemetry | live pour-pattern knob |
| 8108 | `RD_BREWER_TEMPERATURE` | LE u32 | Telemetry | live brewer temperature |
| 8111 | `RD_EASYMODE_BEGIN` | LE u32, 0–2 | Active | Easy Mode brew started from the machine's own dial; maps to slot A/B/C |
| 8113 | `RD_TEA_RECIP_CHANGE_SOAK_TIME` | — | Active | mapped to `"tea_soak_time_changed"` notification |
| 8203 | `RD_AbnormalGearPosition` | — | Active | error event |
| 8204 | `RD_AbnormalDoseOrWater` | — | Active | error event |
| 9000 / 9001 / 9002 | `RD_IN_GRINDER`/`RD_IN_BREWER`/`RD_IN_SCALE` | 9000: 2× LE u32 `(grind_size, rpm)`; 9001: 4× LE u32 `(volume, temp_c, pattern, temp_c again)`; 9002: — | Active | fire on knob-driven page entry (hardware 2026-07-20, T2 capture): 9000/9001 carry the page's current settings snapshot — 9000's size is in user units (matches 8105's raw−30), 9001's volume default is 250 ml. No handler in this integration yet |
| 9003 | `RD_GRINDER_BEGIN` | 2× LE u32 `(grind_size, rpm)` | Active, context-dependent | fires for **knob-started** grinds (hardware 2026-07-20: consistently, ~1s before 40506, with the settings snapshot as payload) but has never been seen firing during an app/recipe-started grind on this firmware — 40506 (below) is the begin signal that fires in every context |
| 9004 / 9006 / 9008 | `RD_OUT_GRINDER`/`RD_OUT_BREWER`/`RD_OUT_SCALE` | — | Active, near-reliable | fire on knob-driven page exit (hardware 2026-07-20); one pour-page exit out of three emitted no 9006, while the 8023 home code (`0x01`) fired every time — treat 8023 as primary, these as auxiliary. No handler yet |
| 9005 | `RD_BREWER_BEGIN` | 4× LE u32 `(volume, temp_c, pattern, temp_c again)` on knob starts | Active, early-firing | fires immediately after commit, well before real pour starts. Knob-started pours fire it with the page's settings snapshot as payload (hardware 2026-07-20: it echoed the values our 4510/8016 entry push had just set) |
| 9009 | `RD_GRINDER_PAUSE` | — | Present, unconfirmed | no handler |
| 9010 | `RD_BREWER_PAUSE` | — | Active | mapped to `"paused"` notification |
| 9011 | `RD_TEA_RECIP_RESTART` | — | Active | steep resumed after a between-steep pause |
| 9012 | `RD_TEA_RECIP_SOAK` | — | Active | mapped to `"tea_soaking"` |
| 10507 | `RD_CURRENT_WEIGHT` | float32 | Telemetry | same layout as 20501 |
| 11512 (see outbound) | | | | |
| 11518 | `RD_EASYMODE_RECIPE_STATE` | — | Present, unconfirmed | decompile-confirmed to be a redundant mode-display echo, not slot/progress-related despite the name |
| 20501 | `RD_CURRENT_WEIGHT2` | float32 | Telemetry | scale weight, primary channel. Always grams, whatever the machine's display unit: the app converts for display only (`weightChangeValue`: oz = g × 0.035274, ml = g). Keeps streaming while the machine sleeps, but then carries a fixed **50.0** with nothing on the scale (live 2026-10-28, in g and oz mode alike), so this integration reports the weight as unknown while asleep |
| 40501 | `RD_Pods` | 6 raw bytes → ASCII | Active | NFC pod detected; app hex-decodes 12 hex chars = 6 bytes, not 12 raw bytes |
| 40502 | `RD_BREWER_COFFEE_START` | — | Active | alternate "brewing started" signal |
| 40505 | `RD_GearReport` | LE u32 gear position | Active | streams the live gear position during a grinder-calibration sweep (hardware 2026-07-20: counted `0x40` down to `0x02` then back up at ~5 Hz through the whole sweep). No handler |
| 40506 | *(not in the APK's constant table — "grinder begin")* | — | Active | fires at the exact instant the grinder starts, hopper-independent (three live 2026-07-19 captures: recipe grinds with an empty hopper ×2 and a full one ×1, plus a **manual** 3500-started grind), with 40507 (`RD_Grinder_Stop`) answering every stop/cancel — a general grinder begin/stop pair. This is the reliable grinder-begin signal 9003 `RD_GRINDER_BEGIN` never was. Not in the app's own constant table (firmware newer than app). Handled since 2026-07-19 (`Response.GRINDER_RUN_BEGIN`): drives the `grinding_started` event and `grinder.is_running`, live-verified same day; the calibration-sweep suppression applies to it like the 9003/40507 pair |
| 40507 | `RD_Grinder_Stop` | — | Active | grind end; zeroes live RPM; **not** a valid calibration-complete signal despite firing during calibration's homing move |
| 40510 | `RD_BLOOM` | — | Active | bloom notification |
| 40511 | `RD_Brewer_Stop` | — | Active, completion-only | pour end — **not sent after a 4507 stop** (hardware 2026-07-20: 4507 ACKed, water stopped, machine returned to the pour page, no 40511 ever came; the client clears its run flags from the page-report instead) |
| 40512 / 40513 | `RD_ENJOY` / `RD_ENJOY2` | — | Active | recipe complete |
| 40515 | `RD_TEA_RECIP_PAUSE` | — | Active | steep paused/ended between-steep |
| 40517 | `RD_ErrorIdling` | — | Active | mapped to `"no_beans"` error. A one-shot, like the app's toast: the state sensor follows the machine's own `0x0F` screen code (live-confirmed 2026-10-28) and clears when the machine leaves it |
| 40520 | `RD_BYPASS` | — | Present, confirmed payload-less | decompile-confirmed a payload-less UI pulse, no state to expose |
| 40521 | `RD_MachineInfo` | fixed-offset struct | Active | connect-time snapshot: serial, firmware, mode, water-level-ok bit, grind-size/voltage; may never arrive on some firmwares — the coordinator retries and falls back |
| 40522 | `RD_ErrorLackOfWater` | LE u32 (0=empty, 1=refilled) | Active | bidirectional — not a one-shot error, see `water-level` handling |
| 40523 | `RD_WATER_VOLUME` | float32 (÷1000 → mL) | Telemetry | cumulative water dispensed (brewer flowmeter, in thousandths of a mL/g — e.g. 35000.0 → 35.0 mL). Streams at ~5–10 Hz while awake and stops while sleeping (unlike 20501); reported as unknown while sleeping or disconnected |
| 40525 | `RD_EASYMODE_RECIPE_NUM` | — | Present, unconfirmed | no handler |
| 40526 | `RD_CurrentGrinder` | LE u32, `-30` offset | Active | parity with 8105; `raw == 85` while `is_calibrating_grinder` is the real calibration-complete signal |
| 40527 | `RD_BeforeVibration` | — | Present, confirmed payload-less | decompile-confirmed payload-less pulse |
| 50038 / 50039 | `RD_CalibrateStart` / `RD_Calibrating` | — | Active, best-effort | grinder gear-zeroing notifications ("The machine gear is being reset to zero, please try again later" — jadx 2026-07-20: both toast `Device_GrindSize_Reset_Zero` and flush the app's pending command queue via `clearAllCode()`); candidate machine-entered-calibration detection signals, firing timing unverified on hardware. Not reliably sent on every unit — `async_calibrate_grinder()` doesn't depend on 50038 to start tracking |
| 65534 (`0xFFFE`) | machine alarm channel (`ErrorBle1Model`) | LE u32 alarm code (first 4 payload bytes) | Decompile-confirmed; code 6148 seen on hardware 2026-12-26, after a firmware update | requires marker byte `0xCD` (same offset as the usual `0xC1` response marker; `0xC1` on this id and all of `0xFFFD` are explicitly ignored by the app). Alarm code → category (jadx 2026-07-20, `ErrorBle1Model` code lists + `Alarm_*` strings): **mismatched power** 8449, 8450, 4355–4362; **brewing error** 513, 4610, 5633, 5637, 6148, 6401–6405, 9730, 9732, 10241–10243, 10245, 13827, 14342, 14598–14603; **dock moving error** 8961–8963, 4868, 4869, 4871, 4873–4875, 13062, 13064; **grinding error** 1025, 5123, 5124, 5379, 9218, 9473, 9474, 9477, 9478, 13317, 13572; **scale overload** 1793, 1795, 1796, 5890; **firmware upgrade failed** 7169, 7170 (posts the app's `FwUpgradeFailEvent`); **silent** (no dialog) 2562, 2563, 2820, 2821, 6657, 6913–6915, and 9479 (also skipped from the app's cloud error log). The app's own troubleshooting rows "Grinder Overload", "Water Intake Alert", and "Overflow Trigger" have **no distinct wire id** — they're machine-display-only distinctions inside the grinder/brewer categories |
| Raw status-heartbeat frame | (no cmd id — separate framing, `type` byte `0x57`) | state byte | Active | the only reliable `starting`/`brewing`/`ready` signal; the cmd-tagged path above (9003/9005/40507) is known-unreliable for that specific transition. (Note the `0x57` type byte is the low byte of cmd 8023 = `0x1F57` — these frames parse as `RD_MachineActivity` too.) Screen/state codes observed live 2026-07-19 beyond the mapped set: `0x01` home (PRO), `0x41` home (Easy Mode), `0x02` grind screen, `0x03` pour screen, `0x04` → `0x05` scale screens, `0x1D` brief connect-time transient before home — all currently unmapped in `_RAW_STATE_LABEL_MAP` (they fall through to `idle`). A manual pour walks `0x03` → `0x23` (brewing) → back to `0x03` on 4507 stop; 4506/4507 ACKs echo the volume as a float32. **T2 capture 2026-07-20** added: `0x03` fired on all four knob-driven pour-page entries (the 2026-07-19 inconsistency did not recur); adjust sub-screens `0x06` (grind size, 8105 push follows), `0x07` (RPM, 8106), `0x08` (pour pattern, 8107), `0x09` (temperature, 8108); knob-triple-press maintenance screens `0x2F` descale-confirm (→ `0x32` when the selection is moved to cancel) and `0x39` scale-calibration-confirm (→ `0x3A` on cancel selection); grinder calibration (triple-press on the grind page — it started immediately, no separate confirm screen observed) runs `0x22` + 40506 spin-up → `0x26` → `0x27` sweep phases → `0x25` complete screen (40526 raw = 85 fired at completion, consistent with the known signal); `0x0A` observed once at home with weight on the scale, unreproduced on a deliberate re-test — unexplained. **2026-10-28:** `0x45` during each tea steep, sent with 9012 and replaced by `0x23` as the steep drains (twice in a two-steep brew); mapped to `brewing`. The app keys its soak display off 9012 and does not map this code |

Two ids appear in both directions with different meanings depending on
context and are **not** the same command: `4508` is a plain outbound
water-source setter (see table above); `8103` is used both as the outbound
brightness setter and appears in the vendored enum as `RD_LedType` — no
separate inbound handler exists for it as a response, only as the outbound
command id.

## Firmware update (OTA)

**This integration never does this.** The section describes what the official
app sends (jadx 2026-12-26, Android app 2.2.5: `FwUpgradeActivity`,
`AppBleManager.initYModem`, `YModem`, `YModemUtil`, `FileStreamThread`). The
successful path was checked against one real update, `.500` → `.530` from the
iOS app (PacketLogger, 2026-12-26). The failure handling comes from the code
only, and whether the machine recovers from an interrupted transfer is
unknown.

**Sequence**

1. Download `resourceLinks` from `tUpToDateFirmwareVersion.thtml` and compare
   the file's MD5 with `md5_string`. A mismatch stops here.
2. Send `8101` as a normal framed command and wait for its ACK. If the
   machine answers with a command id above 50001 (`_50000BleModel`), the app
   asks the user to switch it to the standby screen first.
3. On the ACK, change the split-write size from 100 to 64 bytes and start the
   transfer. From here both directions carry raw YMODEM bytes on the usual
   characteristics (write `ffe1`, notify `ffe2`), without the `0x58` framing.
   The one exception is an alarm frame (`0xFFFE`, marker `0xCD`) with code
   7169 or 7170, which still means "upgrade failed".

**Transfer**

| step | app sends | machine answers to continue |
| --- | --- | --- |
| file header | `SOH`, block 0, 128 bytes: `name\0size\0`, zero-filled | `ACK` `C` (`06 43`) |
| file body | `STX`, block *n*, 1024 bytes; the last block is filled with `0xFF` | `ACK` (`06`) per block |
| end of file | `EOT` (`04`) | `NAK` (`15`) → the app sends `EOT` again; then `ACK` `C` → next step |
| end of session | `SOH`, block 0, 128 zero bytes | `ACK`, or the text `MD5_OK` |

`size` is decimal ASCII. Every block is `type, n, ~n, data, CRC`.

**Captured update** (`FW_J15V12.0D.530.bin`, 107,284 bytes): 105 body blocks,
no resends, and the reassembled body matched the published file byte for byte.
The iOS app wrote 16 bytes at a time, not 64. The transfer took 2 min 4 s from
the `8101` ACK to the final `ACK`, which was a bare `06`; `MD5_OK` never
appeared. The phone was connected again 38 s later, and `RD_MachineInfo` then
reported `V12.0D.530`. The machine then asked for a "CHECK" on its own screen.
The user pressed it with the tank empty and got "NO WATER", then "CHECK"
again; the second press, with water in the tank, passed. On the wire this was
alarm 6148 and screens `0x0E`, `0x48`, `0x46` and `0x47`, then the units push
(8015) and home. So 6148 here meant no water, and no 40522 was sent. Which
code belongs to which screen is not confirmed.

**Differences from standard YMODEM** — a stock library will not match:

- The app sends the header right after the `8101` ACK, without waiting for an
  initial `C`. (`HELLO BOOTLOADER` exists in the code but is never sent.)
- Body blocks start at **0**, not 1, and wrap at 256.
- The CRC is the same one the framed commands use (reflected `0x8408`, initial
  value 0), not CRC-16/XMODEM. It is sent high byte first.
- The last block is filled with `0xFF`, not `0x1A`.
- The header has an MD5 field, but the app always passes an empty string. The
  file's MD5 therefore never reaches the machine; the block CRC is the only
  integrity check visible in the transfer.

**Failure handling**

- No answer for 6 s, or a bare `C` where an `ACK` was due, resends the current
  block. The sixth failure in a row aborts. `EOT` and the final block have no
  6 s timer.
- 60 s without any notification aborts.
- `CAN` (`18`), a single `W` (`57`, logged as a checksum error), `MD5_ERR` or a
  failed BLE write aborts. A `NAK` (`15`) makes the app send `EOT`, whatever
  the step.
- On abort the app sends the machine nothing, not even `CAN`. "Try again"
  starts over from the beginning; there is no resume.
- Success is the answer to the final block. The app then shows "Restarting…"
  for a fixed 20 s and does not check the new version on that screen.

The app tells users to keep the phone next to the machine, leave the machine
alone, and allow up to 10 minutes. It offers no recovery steps beyond trying
again.

The `.500` and `.530` images are plain Cortex-M binaries. Both have the reset
vector `0x00020209`, so the application appears to be linked at `0x20000`. That
leaves room for a separate bootloader below it, but does not prove that one
exists or that it survives a failed update.

## Known transport quirks

- `8100` handshake must be (re-)sent before `RD_MachineInfo` or any other
  request/response command can succeed — including the pour-radius/
  vibration-amplitude GETs, which were silently dropped in an early version
  of this integration because they were fired before a *second*, retried
  handshake had completed.
- Type-2 commands (`115xx` family) need `type_code=2` on the request *and*
  accept `0xC2` (not `0xC1`) on the response, and need ≥0.8s between
  back-to-back type-2 sends.
- `MachineInfo` string fields (model, etc.) are `0xFF`-padded, not
  NUL-padded — always decode through `strict_ascii()` (printable
  0x20–0x7E only), never a naive UTF-8 decode.
- Easy Mode slot writes (`11510`) must be sent as a full A/B/C batch with no
  commit frame, from PRO mode — a single-slot write hangs the machine at a
  "saving" status.
- No-grind (bypass) coffee recipes need a real, nonzero `dose` in the `8102`
  payload — `dose=0` silently hangs the arm with no error notification.
- Descaling and scale calibration have **no BLE command family** (jadx
  2026-07-20): the app's `DescaleActivity` and `CalibrateScaleJ15Activity` are
  pure instruction slideshows — both procedures are driven entirely from the
  machine's own knobs, so any HA-side visibility must come from passive
  telemetry (heartbeat/8023 codes), not from commands.
- **A scale-calibration run reuses the brewing code, and its step codes vary
  between runs** (two hardware captures 2026-08-24):
  `0x39` confirm → `0x3A` NO LOAD → `0x3B` measuring → `0x3F` "+100 g" →
  `0x3B` → (`0x3C`, second run only) → `0x3B` → `0x25` DONE → `0x01` home.
  `0x3B` is also brewing, so the run is only distinguishable by context:
  `client._scale_calibrating` latches on the confirm screen and drops at
  `0x25` or at the first code with a known non-calibration meaning (a page,
  or a state other than the ambiguous `0x3B`). Unmapped codes count as
  further calibration steps — enumerating the run's own codes instead broke
  on the second run's `0x3C`, dropping the latch mid-run. Without this the
  state sensor reports `brewing` for most of a calibration. Descaling's run
  codes are still uncaptured (that session was cancelled at its confirm
  screen).
- **Connecting into a calibration already in progress** (hardware-reported
  2026-08-24) misses the confirm screen that arms that latch, so the run's
  `0x3B` stretches surfaced as `brewing` again. Two-part fix: `0x3C`/`0x3F`
  (seen only inside a calibration run) arm the latch as well, and `0x3B` is
  reported as brewing **only with a brew in context** — one of
  `0x1E`/`0x1F`/`0x22`/`0x10`/`0x23` since the last page/ready/maintenance
  code, or a grinder/brewer run flag already set by the cmd-tagged path.
  With neither, no label is claimed (the state falls through to the
  cmd-tagged one) rather than announcing a brew that isn't happening.
- **Settings pages `0x17`/`0x18`/`0x19`** (maintainer log 2026-08-24):
  reported while the user walked the machine's own unit-settings pages —
  the ones the `8005`/`8010`/`4508` SET commands open — ending with the new
  values pushed back on `8015` and a return to `0x01` home. Which page is
  which isn't pinned down; all three map to one `settings` screen label.
- **Start-transition drop window** (hardware 2026-07-20): a command landing
  between a knob start's begin report (9003/9005) and its run-begin (40506)
  can be silently dropped — a 3505 sent ~1.9s after 9003 was ignored (no ACK,
  grinder ran on) while the identical send after 40506 stops instantly. Not
  deterministic (a 0.2s-after-9003 send later worked); treat stops as
  unconfirmed until the run flag actually clears and retry once
  (`coordinator._async_verify_component_stop`).
- **Back-to-back sends can drop the second command**: 4510 and 8016 fired
  1ms apart — 4510 ACKed, 8016 never did and the machine kept its remembered
  pattern. Same shape hit `8005`/`8010`/`4508` (hardware-reported
  2026-08-24): all three left within 5 ms of each other, only `8005` was
  ever echoed, and the water-source change never reached the machine — they
  are ACK-gated one at a time now (`_apply_unit_preferences`), and only the
  setting the user actually changed is sent at all, since each SET opens its
  own page on the machine's screen.
- **A settings SET leaves the machine on that setting's page** and it waits
  there (hardware-reported 2026-08-24: after `4508` the machine sat on its
  TAP/TANK check screen until the user confirmed by hand). The official app
  answers this by chaining `backToHome()` = **`8022`** off the SET's own
  success callback — `WaterSourceActivity.saveWaterTypeForJ15` and
  `MachineDisplayActivity.saveDisplay` (brightness `8103`) both do, while the
  pour-radius / vibration-amplitude screens send no such follow-up (jadx
  2026-08-24). This integration sends one `8022` after a settings push
  (`_async_return_machine_home`), best-effort.
  **The 8022 must not follow the ACK immediately** — the page opens *after*
  the SET is acknowledged. Measured natively 2026-08-24: `4508` ACKed 0.38 s
  after the send, the TAP/TANK page (`0x19`) appeared 0.46 s after that; an
  `8022` sent on the ACK was itself ACKed and did nothing (the machine stayed
  on `0x19` for the remaining 16 s of the capture), while the same command
  2.5 s later returned it to `0x01` home within 0.5 s. 2.5 s is also the
  app's own `MachineJ15Fragment.backToHomeIn` default (2500 ms).
  Side note from the same capture: `4508` is followed ~90 ms later by a
  `40522` (`RD_ErrorLackOfWater`) value 0 when the tank is empty — expected
  on a TAP machine, and the app suppresses that warning entirely while
  `waterFeed != 0`. The official app never hits this because its `sendMessage` queue
  is ACK-gated (~370–380ms measured); leave ≥0.5s (or ACK-gate) between
  consecutive sends in one flow.
- **The scale reports a fixed 50.0 while the machine sleeps** (live
  2026-10-28). Over 8 hours of history the weight jumped to exactly 50.0 in
  the same second `8009` arrived, every time, and back to 0.0 on wake, with
  nothing on the scale. The value is the same in oz mode (the wire is always
  grams). The official app never shows it: its home screen drops weight
  events, and the scale/grinder/brewer pages that show them are only open
  while the machine is awake. This integration reports the weight as
  unknown while asleep, and while the link is down.
- **A settings SET sent to a sleeping machine wakes it but is not applied**
  (live 2026-10-28): an `8005` sent while asleep woke the machine, but the
  send and an immediate resend both went unacknowledged. A settings command
  sent while asleep now gets the same wake-retry as every other action: up
  to 3 sends, 1.5 s apart (`_async_send_unit_command`).
- **Resending does not reliably wake a sleeping machine over a held link**
  (live 2026-10-28): three `8022`s 1.5 s apart all went unacknowledged while
  20501 kept streaming; a reconnect woke it (`8100`, then `8011` 0.9 s
  later). The official app sends `8100` only right after connecting
  (`AppBleManager.mtuSuccess`). Before a user action on a sleeping machine,
  this integration now sends `8100` on the held link, and reconnects if the
  machine is still asleep 3 s later, except while something is armed, since
  connecting sends the cleanup commands that would clear it
  (`_async_wake_machine`). Whether `8100` alone wakes it over a held link is
  not yet confirmed.
