/*
 * XBloom sidebar panel — a self-contained management UI modeled on the
 * official XBloom app (Brew / Recipes / Manual / Settings).
 *
 * Build-free on purpose: one vanilla web component, no dependencies, so
 * HACS ships it as-is. Live state comes from the entities (the `hass`
 * object the frontend hands every panel); actions go through the same
 * entities and services everything else uses. The backend calls are
 * `xbloom/machines` (panel.py) for the entity map and the full recipe
 * store, and `xbloom/cloud_search` for the paged hub search.
 *
 * The look follows the official app (dark surfaces, gold accent,
 * dot-matrix glyphs, serif numerals) using only original CSS/SVG and the
 * integration's own brand images; no app assets are bundled.
 */

const STRINGS = {
  en: {
    tab_home: "Brew", tab_recipes: "Recipes", tab_manual: "Manual", tab_settings: "Settings",
    no_machines: "No xBloom machine is configured.",
    loading: "Loading…",
    offline: "Disconnected", connect: "Connect", disconnect: "Disconnect",
    selected_recipe: "Selected recipe", no_recipe: "No recipe selected",
    choose_recipe: "Choose a recipe",
    load_recipe: "Load recipe", start_brew: "Start brewing",
    pause: "Pause", resume: "Resume", cancel: "Cancel",
    armed_hint: "The recipe is loaded on the machine. Place your cup, then start.",
    armed_hint_local: "Ready to go. Add the beans, place the dripper with a filter and your cup, then start.",
    pour_armed_hint: "The pour page is open on the machine. Place your cup, then start.",
    grind_armed_hint: "The grind page is open on the machine. Add your beans, then start.",
    busy_hint: "Finish or cancel the current operation first.",
    water_low: "Water tank is low", problem: "The machine reports a problem",
    weight: "Weight", water_poured: "Water poured", coffee_yield: "Cup yield", brew_curve: "Brew curve", pour_stage: "P{n}", brewer_temp: "Water temp", flow: "Flow",
    target: "Target",
    search: "Search recipes", all: "All", coffee: "Coffee", tea: "Tea",
    new_recipe: "New recipe", empty_recipes: "No recipes match.",
    dose: "Dose", ratio: "Ratio", water: "Water", grind: "Grind", rpm: "RPM",
    temp: "Temp", pours: "Pours", pour: "Pour", bypass: "Bypass",
    cup_type: "Cup", brew_this: "Brew this", edit: "Edit", duplicate: "Duplicate",
    delete: "Delete", confirm_delete: "Tap again to delete", back: "Back",
    write_slot: "Write to Easy slot", source: "Source",
    flow_rate: "Flow rate", pause_s: "Pause", pattern: "Pattern", vibration: "Vibration",
    center: "Center", circular: "Circular", spiral: "Spiral",
    vib_none: "None", vib_before: "Before", vib_after: "After", vib_both: "Both",
    cup_omni_dripper: "Omni Dripper", cup_x_pod: "X-Pod", cup_xpod: "X-Pod",
    cup_other: "Other", cup_tea: "Tea",
    name: "Name", save: "Save", add_pour: "Add pour", remove: "Remove",
    move_up: "Move up", move_down: "Move down",
    bypass_volume: "Bypass water", bypass_temperature: "Bypass temp",
    total_mismatch: "Pours + bypass ({sum} ml) differ from dose × ratio ({total} ml).",
    name_required: "A name is required.", pours_required: "Add at least one pour.",
    saved: "Recipe saved", deleted: "Recipe deleted", slot_written: "Written to slot {slot}",
    grinder: "Grinder", grind_size: "Grind size", grind_btn: "Grind", start_grind: "Start grinding",
    choose: "Choose…",
    brewer: "Pour", volume: "Volume", temperature: "Temperature", start_pour: "Start pouring",
    scale: "Scale", tare: "Tare", scale_mode: "Scale mode", exit_scale: "Exit scale mode",
    arm_hint: "First tap opens the page on the machine, second tap starts it.",
    connection: "Connection", mode: "Machine mode", pro: "PRO", easy: "Easy",
    easy_slots: "Easy Mode slots", slot: "Slot", empty_slot: "Empty", write: "Write",
    status_only: "Home Assistant shows this machine's status only. Controls come once an owner has confirmed them on a real machine.",
    advanced: "Advanced", pour_radius: "Pour radius", vibration_amp: "Vibration strength",
    brightness: "Display brightness", apply: "Apply",
    maintenance: "Maintenance", calibrate_grinder: "Calibrate grinder",
    confirm_calibrate: "Tap again to calibrate", device: "Device",
    calibrate_scale: "Calibrate scale", descale: "Descale", how_to: "How to", hide: "Hide",
    on_machine_now: "In progress on the machine",
    on_machine_only: "This runs on the machine itself — xBloom offers no way to start it remotely, in its app either. The panel shows when the machine reports it in progress.",
    scale_cal_steps: [
      "Have a 100 g and a 500 g weight ready, and clear the scale.",
      "Open the scale page on the machine, then quickly press the middle knob three times.",
      "When the screen shows NO LOAD, press the right knob to start.",
      "Place the 100 g weight in the centre of the scale and wait.",
      "When asked, place the 500 g weight and wait until the screen shows DONE.",
      "If calibration fails, start again from step 2.",
    ],
    descale_steps_j20: [
      "Descale about every 3 months or 300 brews, with a descaler made for household coffee machines (no vinegar). Keep the solution away from eyes, skin and children.",
      "Put a container of at least 300 ml under the water outlet and make sure the machine is on.",
      "Fill the tank with 250 ml of water plus 60–65 ml of descaler and put it back.",
      "Hold the button above the power cord on the back for about 10 seconds; release at two beeps. About 200 ml runs into the container — empty it.",
      "Wait about 1 hour. Don't use the machine or add water meanwhile.",
      "Hold the button for 10 seconds again and release at two beeps; the rest runs out. Empty the container.",
      "Rinse the tank, fill it to the max line, put it back, then hold the button 10 seconds (release at two beeps) to run 200 ml of water. Repeat 4 times until the tank is empty.",
    ],
    descale_steps: [
      "Mix descaler with water in the tank, about 1:20 (e.g. 25 g in 500 ml) or as the descaler says. Put a large container (about 1 L) under the dispenser.",
      "Press the middle knob to open the brew page, then quickly press it three more times to open descaling, and start it.",
      "Wait about 30 minutes while the solution works. Don't use the machine or add water meanwhile, and don't drink the solution.",
      "When the screen shows + WATER, empty the container and fill the tank with clean water.",
      "Press start for RINSE-1, then empty the container.",
      "Press start for RINSE-2, then empty the container. The screen shows DONE when it's finished.",
    ],
    serial: "Serial number", firmware: "Firmware", mac: "Address",
    status: "Status", warning: "Warning", brew_progress: "Brew progress", pod: "Pod",
    panel_mcu: "Panel firmware", power_mcu: "Power board firmware",
    unavailable: "Unavailable",
    my_recipes: "My recipes", cloud: "Cloud",
    cloud_search: "Search the xBloom community", search_btn: "Search",
    official: "Official", community: "Community",
    sort_likes: "Most liked", sort_downloads: "Most downloaded", sort_date: "Newest",
    import: "Import", imported: "Imported", importing: "Importing…",
    import_done: "Imported “{name}”", load_more: "Load more",
    share_link: "Share link or recipe id", import_link: "Import link",
    cloud_hint: "Search xBloom's public recipe hub and import a copy into My recipes, which Home Assistant keeps for this machine — nothing is written to the xBloom machine itself. No account needed.",
    cloud_empty: "No recipes found.", results: "{n} results", by: "by {name}",
    buy_beans: "Buy the beans", uploaded: "Uploaded {date}",
    store: "Store", store_region: "Region",
    region_auto: "Auto", region_global: "Global", region_kr: "Korea", region_cn: "China",
    region_auto_hint: "From Home Assistant's country: {region}",
    store_global: "xBloom store", store_kr: "xBloom Korea store", store_cn: "xBloom Tmall store",
    cloud_detail_failed: "Couldn't load the full details — showing the search summary.",
    pods: "Pods", pods_empty: "Insert a pod or recipe card into the machine — it shows up here.",
    last_scanned: "Last scanned {when}", scans: "{n}× scanned",
    save_to_mine: "Save to my recipes", saved_as: "Saved as “{name}”",
    already_saved: "Already in my recipes as “{name}”",
    bean_info: "Bean info", roast: "Roast", notes: "Notes", process: "Process",
    variety: "Variety", type: "Type", origin: "Origin",
    pod_no_info: "Couldn't load this pod's info from the xBloom cloud.", pod_retry: "Retry",
    pod_loaded: "Pod info loaded", pod_still_unavailable: "Still unavailable — try again later.",
    stage_beans: "Ready", stage_grind: "Grinding", stage_pour: "Pouring", stage_enjoy: "Enjoy",
    color: "Color", color_unknown: "Unknown (serial code not mapped yet)",
    color_midnight_black: "Midnight Black", color_moonlight_white: "Moonlight White",
    color_sage_green_green: "Sage Green · Green Knob", color_sage_green_gold: "Sage Green · Gold Knob",
    color_twilight: "Twilight", color_offline_blue: "Offline Blue",
    integration: "Integration", show_in_sidebar: "Show in sidebar",
    show_in_sidebar_hint: "For every user. Off, xBloom opens from Settings → Devices & services → xBloom.",
    machine_options: "Machine options",
    machine_options_hint: "Connection timing, display units, cloud account and YAML recipes for this machine.",
    open: "Open", submit: "Submit", options_saved: "Options saved",
    step_time: "Step time", step_clock: "Starts {t}", pour_est: "pour ~{pour}s", vib_est: "vib {vib}s",
    micron_approx: "≈ {um} µm", rinse_filter: "Rinse filter",
    rinse_applied: "Filter rinse preset set ({vol} · {temp} · Spiral)",
  },
  ko: {
    tab_home: "브루", tab_recipes: "레시피", tab_manual: "수동", tab_settings: "설정",
    no_machines: "설정된 xBloom 머신이 없습니다.",
    loading: "불러오는 중…",
    offline: "연결 끊김", connect: "연결", disconnect: "연결 해제",
    selected_recipe: "선택한 레시피", no_recipe: "선택된 레시피 없음",
    choose_recipe: "레시피 선택",
    load_recipe: "레시피 불러오기", start_brew: "추출 시작",
    pause: "일시정지", resume: "재개", cancel: "취소",
    armed_hint: "머신에 레시피가 준비되었습니다. 컵을 놓은 뒤 시작하세요.",
    armed_hint_local: "준비되었습니다. 원두를 넣고 필터를 끼운 드리퍼와 컵을 놓은 뒤 시작하세요.",
    pour_armed_hint: "머신에 추출 화면이 열렸습니다. 컵을 놓은 뒤 시작하세요.",
    grind_armed_hint: "머신에 분쇄 화면이 열렸습니다. 원두를 넣은 뒤 시작하세요.",
    busy_hint: "진행 중인 작업을 끝내거나 취소한 뒤 사용하세요.",
    water_low: "물통의 물이 부족합니다", problem: "머신이 문제를 보고했습니다",
    weight: "무게", water_poured: "물 투입량", coffee_yield: "컵 추출액", brew_curve: "추출 그래프", pour_stage: "{n}차", brewer_temp: "물 온도", flow: "유속",
    target: "목표",
    search: "레시피 검색", all: "전체", coffee: "커피", tea: "차",
    new_recipe: "새 레시피", empty_recipes: "일치하는 레시피가 없습니다.",
    dose: "원두량", ratio: "비율", water: "물", grind: "분쇄 굵기", rpm: "RPM",
    temp: "온도", pours: "추출", pour: "추출", bypass: "바이패스",
    cup_type: "컵", brew_this: "이 레시피로 추출", edit: "편집", duplicate: "복제",
    delete: "삭제", confirm_delete: "한 번 더 누르면 삭제", back: "뒤로",
    write_slot: "Easy 슬롯에 쓰기", source: "출처",
    flow_rate: "유속", pause_s: "대기", pattern: "패턴", vibration: "진동",
    center: "센터", circular: "원형", spiral: "나선",
    vib_none: "없음", vib_before: "전", vib_after: "후", vib_both: "전후",
    cup_omni_dripper: "Omni 드리퍼", cup_x_pod: "X-Pod", cup_xpod: "X-Pod",
    cup_other: "기타", cup_tea: "차",
    name: "이름", save: "저장", add_pour: "추출 추가", remove: "삭제",
    move_up: "위로", move_down: "아래로",
    bypass_volume: "바이패스 물", bypass_temperature: "바이패스 온도",
    total_mismatch: "추출 + 바이패스({sum} ml)가 원두량 × 비율({total} ml)과 다릅니다.",
    name_required: "이름을 입력하세요.", pours_required: "추출 단계를 하나 이상 추가하세요.",
    saved: "레시피를 저장했습니다", deleted: "레시피를 삭제했습니다", slot_written: "슬롯 {slot}에 썼습니다",
    grinder: "그라인더", grind_size: "분쇄 굵기", grind_btn: "분쇄", start_grind: "분쇄 시작",
    choose: "선택…",
    brewer: "추출", volume: "토출량", temperature: "온도", start_pour: "추출 시작",
    scale: "저울", tare: "영점", scale_mode: "저울 모드", exit_scale: "저울 모드 종료",
    arm_hint: "첫 번째 탭은 머신의 화면을 열고, 두 번째 탭에 시작합니다.",
    connection: "연결", mode: "머신 모드", pro: "PRO", easy: "Easy",
    easy_slots: "Easy 모드 슬롯", slot: "슬롯", empty_slot: "비어 있음", write: "쓰기",
    status_only: "이 기기는 Home Assistant에서 상태만 볼 수 있습니다. 조작 기능은 실제 기기 사용자의 확인을 거친 뒤 추가됩니다.",
    advanced: "고급", pour_radius: "추출 반경", vibration_amp: "진동 진폭",
    brightness: "화면 밝기", apply: "적용",
    maintenance: "유지보수", calibrate_grinder: "그라인더 캘리브레이션",
    confirm_calibrate: "한 번 더 누르면 캘리브레이션", device: "기기",
    calibrate_scale: "저울 캘리브레이션", descale: "디스케일링", how_to: "방법 보기", hide: "닫기",
    on_machine_now: "기기에서 진행 중",
    on_machine_only: "기기에서 직접 진행하는 작업입니다. xBloom 앱도 원격으로 시작할 수 없습니다. 기기가 진행 중이라고 알리면 패널에 표시됩니다.",
    scale_cal_steps: [
      "100 g, 500 g 추를 준비하고 저울을 비워 두세요.",
      "기기에서 저울 화면을 연 뒤, 가운데 노브를 빠르게 세 번 누르세요.",
      "화면에 NO LOAD가 나오면 오른쪽 노브를 눌러 시작하세요.",
      "100 g 추를 저울 가운데에 올리고 기다리세요.",
      "안내가 나오면 500 g 추를 올리고, 화면에 DONE이 나올 때까지 기다리세요.",
      "캘리브레이션에 실패하면 2단계부터 다시 하세요.",
    ],
    descale_steps_j20: [
      "약 3개월 또는 300회 추출마다, 가정용 커피머신 전용 디스케일러로 하세요(식초 금지). 용액이 눈·피부·아이에게 닿지 않게 하세요.",
      "물 나오는 곳 아래에 300 ml 이상 들어가는 용기를 두고 기기가 켜져 있는지 확인하세요.",
      "물통에 물 250 ml와 디스케일러 60–65 ml를 넣고 다시 끼우세요.",
      "뒷면 전원선 위 버튼을 약 10초 누르고, 삐 소리가 두 번 나면 떼세요. 약 200 ml가 용기로 나오면 비우세요.",
      "약 1시간 기다리세요. 그동안 기기를 쓰거나 물을 넣지 마세요.",
      "다시 버튼을 10초 누르고 삐 소리 두 번에 떼면 남은 용액이 나옵니다. 용기를 비우세요.",
      "물통을 헹구고 최대선까지 채워 끼운 뒤, 버튼을 10초 눌러(삐 두 번에 뗌) 물 200 ml를 내보내세요. 물통이 빌 때까지 4번 반복하세요.",
    ],
    descale_steps: [
      "물통에 디스케일러를 물과 약 1:20(예: 물 500 ml에 25 g)으로, 또는 제품 설명대로 섞으세요. 추출구 아래에 큰 용기(약 1 L)를 두세요.",
      "가운데 노브를 눌러 추출 화면을 연 뒤, 다시 빠르게 세 번 눌러 디스케일링을 열고 시작하세요.",
      "용액이 작용하도록 약 30분 기다리세요. 그동안 기기를 쓰거나 물을 보충하지 말고, 용액은 마시지 마세요.",
      "화면에 + WATER가 나오면 용기를 비우고 물통을 깨끗한 물로 채우세요.",
      "시작을 눌러 RINSE-1을 진행한 뒤 용기를 비우세요.",
      "시작을 눌러 RINSE-2를 진행한 뒤 용기를 비우세요. 끝나면 화면에 DONE이 나옵니다.",
    ],
    serial: "일련 번호", firmware: "펌웨어", mac: "주소",
    status: "상태", warning: "경고", brew_progress: "추출 진행", pod: "팟",
    panel_mcu: "패널 펌웨어", power_mcu: "전원 보드 펌웨어",
    unavailable: "사용 불가",
    my_recipes: "내 레시피", cloud: "클라우드",
    cloud_search: "xBloom 커뮤니티 검색", search_btn: "검색",
    official: "공식", community: "커뮤니티",
    sort_likes: "좋아요순", sort_downloads: "다운로드순", sort_date: "최신순",
    import: "가져오기", imported: "가져옴", importing: "가져오는 중…",
    import_done: "“{name}” 레시피를 가져왔습니다", load_more: "더 보기",
    share_link: "공유 링크 또는 레시피 ID", import_link: "링크로 가져오기",
    cloud_hint: "xBloom 공개 레시피 허브에서 검색해 내 레시피로 복사해 옵니다. 레시피는 Home Assistant에 이 기기용으로 저장되며, xBloom 기기 자체에는 저장되지 않습니다. 계정이 필요 없습니다.",
    cloud_empty: "검색 결과가 없습니다.", results: "{n}개 결과", by: "작성자 {name}",
    buy_beans: "원두 구매", uploaded: "{date} 업로드",
    store: "스토어", store_region: "지역",
    region_auto: "자동", region_global: "글로벌", region_kr: "한국", region_cn: "중국",
    region_auto_hint: "Home Assistant 국가 설정 기준: {region}",
    store_global: "xBloom 스토어", store_kr: "xBloom 코리아 스토어", store_cn: "xBloom 티몰 스토어",
    cloud_detail_failed: "상세 정보를 불러오지 못해 검색 요약만 표시합니다.",
    pods: "팟", pods_empty: "기기에 팟이나 레시피 카드를 꽂으면 여기에 나타납니다.",
    last_scanned: "마지막 스캔 {when}", scans: "{n}회 스캔",
    save_to_mine: "내 레시피로 저장", saved_as: "“{name}”(으)로 저장했습니다",
    already_saved: "이미 내 레시피에 “{name}”(으)로 있습니다",
    bean_info: "원두 정보", roast: "로스팅", notes: "노트", process: "가공",
    variety: "품종", type: "유형", origin: "원산지",
    pod_no_info: "xBloom 클라우드에서 이 팟 정보를 불러오지 못했습니다.", pod_retry: "다시 불러오기",
    pod_loaded: "팟 정보를 불러왔습니다", pod_still_unavailable: "아직 불러올 수 없습니다. 잠시 후 다시 시도하세요.",
    stage_beans: "준비", stage_grind: "분쇄", stage_pour: "추출", stage_enjoy: "완성",
    color: "색상", color_unknown: "알 수 없음 (일련 번호 코드 미등록)",
    color_midnight_black: "미드나이트 블랙", color_moonlight_white: "문라이트 화이트",
    color_sage_green_green: "세이지 그린 · 그린 노브", color_sage_green_gold: "세이지 그린 · 골드 노브",
    color_twilight: "트와일라이트", color_offline_blue: "오프라인 블루",
    integration: "통합 구성요소", show_in_sidebar: "사이드바에 표시",
    show_in_sidebar_hint: "모든 사용자에게 적용됩니다. 끄면 설정 → 기기 및 서비스 → xBloom에서 열 수 있습니다.",
    machine_options: "기기 옵션",
    machine_options_hint: "이 기기의 연결 주기, 표시 단위, 클라우드 계정, YAML 레시피를 설정합니다.",
    open: "열기", submit: "확인", options_saved: "옵션을 저장했습니다",
    step_time: "구간 시간", step_clock: "{t} 시작", pour_est: "추출 ~{pour}초", vib_est: "교반 {vib}초",
    micron_approx: "≈ {um} µm", rinse_filter: "필터 린싱",
    rinse_applied: "필터 린싱 프리셋 적용 ({vol} · {temp} · 나선)",
  },
};

// sensor.state values, grouped the way the panel acts on them.
const BUSY_STATES = new Set([
  "starting", "grinding", "brewing", "paused", "calibrating_grinder",
  "descaling", "calibrating_scale",
]);
const PAUSABLE_STATES = new Set(["starting", "grinding", "brewing", "paused"]);
const ARMED_STATES = new Set(["armed_recipe", "recipe_loaded", "awaiting_confirm"]);
const IDLE_STATES = new Set(["idle", "ready", "sleeping", "unknown", "unavailable"]);
const RING_PROGRESS_STATES = new Set(["brewing", "paused", "ready", "complete"]);
const CHART_RECORD_STATES = new Set(["brewing"]);
const CHART_PAUSE_STATES = new Set(["paused", "water_shortage"]);
const CHART_DONE_STATES = new Set(["ready", "complete"]);
// Fast-moving telemetry — updated in place, never triggers a re-render.
const LIVE_KEYS = [
  "sensor.weight", "sensor.water_poured", "sensor.brewer_temperature", "sensor.flow_rate",
  "sensor.live_grind_size", "sensor.live_grind_speed", "sensor.voltage_raw",
];

const PATTERNS = ["center", "circular", "spiral"];
const VIBRATIONS = ["none", "before", "after", "both"];
const CUP_TYPES = ["omni_dripper", "x_pod", "other", "tea"];

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);

const num = (v, digits = 0) => {
  const n = Number(v);
  if (!Number.isFinite(n)) return "–";
  return digits ? n.toFixed(digits).replace(/\.0+$/, "") : String(Math.round(n));
};

const isTea = (r) => String(r?.cup_type || "").toLowerCase() === "tea";

const AGITATION_S = 8;
const grindMicron = (click, spec) => {
  if (!Array.isArray(spec) || spec.length < 2) return null;
  const c = Number(click);
  if (!Number.isFinite(c) || c < 1) return null;
  return Math.round(spec[0] + (c - 1) * spec[1]);
};
const fmtClock = (s) => {
  const sec = Math.max(0, Math.round(s));
  return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
};
const pourTiming = (pours, i) => {
  // 0:00 is first water-on-coffee, so pour 0's pre-wet agitation is excluded.
  const p = pours[i] || {};
  const flow = Math.max(0.5, Number(p.flow_rate) || 3);
  const pourS = Math.round(Math.max(0, Number(p.volume_ml) || 0) / flow);
  const vibAfter = ["after", "both"].includes(p.vibration) ? AGITATION_S : 0;
  const next = pours[i + 1];
  const nextVibBefore = next && ["before", "both"].includes(next.vibration) ? AGITATION_S : 0;
  const pauseS = Math.max(0, Math.round(Number(p.pause_seconds) || 0));
  const overheadS = pourS + vibAfter + nextVibBefore;
  return { pourS, vibS: vibAfter + nextVibBefore, pauseS, overheadS, stepS: overheadS + pauseS };
};

const pourSum = (r) => (r.pours || []).reduce((a, p) => a + Number(p.volume_ml || 0), 0);

// Mirrors schema.compute_total_water_ml.
const totalWater = (r) => {
  const dose = Number(r.dose_g || 0);
  return dose > 0 && r.ratio ? dose * Number(r.ratio) : pourSum(r);
};

// The app's temperature slider: 39-96, where the ends ARE RT (room
// temperature, 20 °C on the wire) and BP (boiling point, 98 °C) — the same
// mapping as the coordinator's _wire_temperature for the manual slider.
// Recipes store °C; shown in HA's own temperature unit (set in `set hass`).
let displayTempUnit = "°C";
const showTemp = (c) =>
  displayTempUnit === "°F" ? `${num((Number(c) * 9) / 5 + 32)}°F` : `${num(c)}°`;
const tempLabel = (t) => (Number(t) <= 20 ? "RT" : Number(t) >= 98 ? "BP" : showTemp(t));
// The manual temperature slider: its own ends are RT/BP (in any unit).
const endLabel = (v, min, max, unit) =>
  Number(v) <= Number(min) ? "RT" : Number(v) >= Number(max) ? "BP" : `${num(v)}${unit || "°"}`;
// An entity's temperature in °C, whatever unit HA shows it in (an
// imperial HA converts the °C entities to °F).
const toCelsius = (v, unit) => (unit === "°F" ? ((Number(v) - 32) * 5) / 9 : Number(v));
// Scale weight in grams, for comparing against a recipe's water (ml ≈ g).
const GRAMS_PER = { g: 1, kg: 1000, mg: 0.001, oz: 28.3495, lb: 453.592 };
const ML_PER = { mL: 1, ml: 1, L: 1000, l: 1000, "fl. oz.": 29.5735, gal: 3785.41 };
const tempToSlider = (t) => (t <= 20 ? 39 : t >= 98 ? 96 : Math.min(95, Math.max(40, t)));
const sliderToTemp = (s) => (s <= 39 ? 20 : s >= 96 ? 98 : s);

const PATTERN_ICON = {
  center: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" fill="currentColor"/></svg>',
  circular: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="7" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  spiral: '<svg viewBox="0 0 24 24"><path d="M12 12m0 0a1.5 1.5 0 0 1 3 0a3 3 0 0 1-6 0a4.5 4.5 0 0 1 9 0a6 6 0 0 1-12 0" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
};

// Dot-matrix glyphs in the spirit of the app's icon set ("#" = dot).
const dotIcon = (rows, cls = "dots", r = 0.36) => {
  const w = Math.max(...rows.map((row) => row.length));
  const circles = rows
    .flatMap((row, y) => [...row].map((c, x) => (c === "#" ? `<circle cx="${x + 0.5}" cy="${y + 0.5}" r="${r}"/>` : "")))
    .join("");
  return `<svg class="${cls}" viewBox="0 0 ${w} ${rows.length}" fill="currentColor">${circles}</svg>`;
};
// Redrawn after the app's own icons (dot positions read off
// auto_icon_grinding/_pour/_enjoy and visitor_icon_scale): a 5×5 grid
// with dots at 0.3 of the pitch.
const appDots = (rows) => dotIcon(rows, "dots", 0.3);

const ICONS = {
  home: dotIcon(["...#...", "..###..", ".#####.", "#######", "#######", ".#####.", "..###.."]),
  recipes: dotIcon(["##.####", ".......", "##.####", ".......", "##.####", ".......", "##.####"]),
  manual: dotIcon(["#######", ".#####.", "..###..", "...#...", "...#...", "..###..", ".#####."]),
  settings: dotIcon(["..#....", "#######", "..#....", ".......", "....#..", "#######", "....#.."]),
  // The app's bean (auto_icon_beans) is a solid silhouette, not dots: a
  // tilted bean with an S-shaped split.
  beans: '<svg class="dots" viewBox="0 0 24 24" fill="currentColor" fill-rule="evenodd"><g transform="rotate(-38 12 12)"><path d="M12 2.6c3.9 0 6.6 4.2 6.6 9.4S15.9 21.4 12 21.4 5.4 17.2 5.4 12 8.1 2.6 12 2.6z M11.4 3.4C9 6.4 9 9.2 11.4 12s2.4 5.6 0 8.6h1.3c2.4-3 2.4-5.8 0-8.6S10.3 6.4 12.7 3.4z"/></g></svg>',
  grind: appDots(["#.#.#", ".#.#.", "#.#.#", ".#.#.", "#.#.#"]),
  pour: appDots(["..#..", ".###.", "#####", "#####", ".###."]),
  enjoy: appDots(["..#.#.", ".#.#..", "#####.", "#...##", "#...##", ".###.."]),
  scale: appDots(["#####", ".###.", "#####", "#####", "#####"]),
  tea: dotIcon(["....###", "..#####", ".######", ".#####.", "#####..", "#.#....", "#......"]),
};

// The brew stages the app's autopilot screen walks through.
const STAGES = ["beans", "grind", "pour", "enjoy"];
const STAGE_OF_STATE = {
  armed_recipe: 0, recipe_loaded: 0, awaiting_confirm: 0, starting: 0,
  grinding: 1, brewing: 2, paused: 2, ready: 3, complete: 3,
};

// Per-browser convenience only (which machine was last open); storage can
// be unavailable (private mode, blocked site data), so failures are ignored.
const loadPref = (key) => {
  try {
    return localStorage.getItem(`xbloom-panel:${key}`);
  } catch (_err) {
    return null;
  }
};
const savePref = (key, value) => {
  try {
    localStorage.setItem(`xbloom-panel:${key}`, value);
  } catch (_err) {
    // ignore
  }
};

const SAFE_IMAGE = /^https:\/\/[^\s"'()<>\\]+$/;
// Only XBloom's own store pages are offered as "buy the beans" links.
const SAFE_STORE_LINK = /^https:\/\/xbloom\.com\/products\/[a-z0-9-]+$/;
// A pod's own colour (PodsModel.theColor) — only plain hex goes into a style.
const POD_COLOR = /^#[0-9a-fA-F]{6}$/;

// The machine photo comes from HA itself (machine_photo.py caches XBloom's
// server cover or store photo for the serial), so it loads offline too;
// hidden if HA has none yet.
const machineImage = (m) => m?.photo_url || "";

// XBloom's server covers (tuMachineCover) are close-ups cut off at the
// bottom edge; the app hides the cut by pinning the photo to the bottom of
// its home screen. Here the photo floats, so a cut-off one fades out.
const cutAtBottom = (img) => {
  try {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 32;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0, 32, 32);
    const row = ctx.getImageData(0, 31, 32, 1).data;
    for (let i = 3; i < row.length; i += 4) if (row[i] > 200) return true;
  } catch (_err) { /* not decodable here: leave it as is */ }
  return false;
};

// A stable hue per recipe name, kept inside a warm (coffee) or green
// (tea) band, so generated card art is varied but consistent.
const nameHue = (name, tea) => {
  let h = 0;
  for (const ch of String(name)) h = (h * 31 + ch.codePointAt(0)) % 997;
  return tea ? 95 + (h % 50) : 18 + (h % 26);
};

const blankPour = () => ({
  volume_ml: 50, temperature_c: 93, flow_rate: 3.0, pause_seconds: 0,
  pattern: "spiral", vibration: "none",
});

const blankRecipe = () => ({
  name: "", cup_type: "omni_dripper", dose_g: 15, ratio: 16, grind_size: 50, rpm: 80,
  bypass_volume: 0, bypass_temperature: 0,
  pours: [
    { ...blankPour(), volume_ml: 40, pause_seconds: 30 },
    { ...blankPour(), volume_ml: 200 },
  ],
});

// Recipe fields the editor owns; everything else (uid/source/cloud ids)
// is store metadata the services refuse to take from user input anyway.
const EDIT_FIELDS = [
  "name", "cup_type", "dose_g", "ratio", "grind_size", "rpm",
  "bypass_volume", "bypass_temperature", "pours",
];

class XBloomPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "home";
    this._machines = null;
    this._entryId = null;
    this._machineMenu = false; // the header's machine switcher is open
    this._recipeView = null; // uid of the open recipe detail
    this._editor = null; // { uid|null, recipe }
    this._filter = { q: "", kind: "all" };
    this._confirm = null; // key of a destructive action awaiting its 2nd tap
    this._maintGuide = null; // maintenance task whose how-to is open
    this._sig = "";
    this._recipeSig = "";
    this._pendingRender = false;
    this._wired = false;
    this._recipesView = "mine"; // "mine" | "cloud"
    this._cloud = {
      q: "", category: "", src: "", sort: "likes",
      results: null, page: 0, totalPage: 0, total: null,
      loading: false, importing: null, imported: new Set(),
    };
    this._shareLink = "";
    // Pod library (see pods.py): list, the open pod, its selected recipe.
    this._pods = { list: null, open: null, recipe: 0, bean: false };
    this._podEventSig = "";
    this._photoCut = {}; // photo url -> cutAtBottom, so re-renders don't flash
    this._showInSidebar = false;
    // The integration's options flow, run here: each entry's cog on the
    // integration page opens this panel instead of the flow dialog.
    // { id, step, values, busy } while open.
    this._flow = null;
    this._brewChart = {
      entryId: null, startedAt: 0, lastAt: 0, pausedAt: 0, pausedMs: 0,
      points: [], markers: [], lastEventSig: "", flowing: false,
      lastRiseT: -1, lastRiseWater: 0, active: false,
    };
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    // Follow the user's light/dark choice; the palette is the app's either way.
    this.toggleAttribute("dark", !!hass.themes?.darkMode);
    displayTempUnit = hass.config?.unit_system?.temperature || "°C";
    if (first) this._loadMachines();
    this._onHassChanged();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    const btn = this.shadowRoot.querySelector("ha-menu-button");
    if (btn) btn.narrow = narrow;
  }

  set panel(_panel) {}
  set route(_route) {}

  connectedCallback() {
    if (this._wired) return;
    this._wired = true;
    const root = this.shadowRoot;
    root.addEventListener("click", (ev) => this._onClick(ev));
    root.addEventListener("change", (ev) => this._onChange(ev));
    root.addEventListener("input", (ev) => this._onInput(ev));
    root.addEventListener("keydown", (ev) => {
      if (ev.key !== "Enter") return;
      if (ev.target.dataset.cloudQ !== undefined) this._cloudSearch();
      else if (ev.target.dataset.shareLink !== undefined) this._importCloud(this._shareLink.trim());
    });
    root.addEventListener("pointerdown", () => { this._pointerDown = true; });
    window.addEventListener("pointerup", () => {
      this._pointerDown = false;
      setTimeout(() => {
        if (this._pendingRender && !this._hasFocus()) this._render();
      }, 0);
    });
    // A render deferred while a control had focus lands once it lets go.
    // error doesn't bubble — capture it to drop a product shot that can't load.
    root.addEventListener("error", (ev) => {
      if (ev.target.classList?.contains("machine-img") || ev.target.classList?.contains("device-img")) {
        ev.target.remove();
      }
    }, true);
    root.addEventListener("load", (ev) => {
      const img = ev.target;
      if (!img.classList?.contains("machine-img") && !img.classList?.contains("device-img")) return;
      const src = img.getAttribute("src");
      if (!(src in this._photoCut)) this._photoCut[src] = cutAtBottom(img);
      img.classList.toggle("cut", this._photoCut[src]);
    }, true);
    root.addEventListener("focusout", () => {
      setTimeout(() => {
        if (this._pendingRender && !this._hasFocus()) this._render();
      }, 0);
    });
    this._render();
  }

  // ---------------------------------------------------------------- i18n

  _t(key, vars) {
    const lang = (this._hass?.locale?.language || this._hass?.language || "en").split("-")[0];
    let s = (STRINGS[lang] || STRINGS.en)[key] ?? STRINGS.en[key] ?? key;
    if (vars) for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
    return s;
  }

  // ---------------------------------------------------------------- data

  get _machine() {
    return this._machines?.find((m) => m.entry_id === this._entryId) || null;
  }

  _eid(key) {
    return this._machine?.entities?.[key];
  }

  // Whether the current machine has a capability (see machine.py).
  _has(capability) {
    return (this._machine?.capabilities || []).includes(capability);
  }

  _st(key) {
    const id = this._eid(key);
    return id ? this._hass?.states[id] : undefined;
  }

  _val(key) {
    const s = this._st(key);
    return s && s.state !== "unavailable" ? s.state : undefined;
  }

  _fmt(key) {
    const s = this._st(key);
    if (!s || s.state === "unavailable" || s.state === "unknown") return "–";
    return this._hass.formatEntityState ? this._hass.formatEntityState(s) : s.state;
  }

  get _state() {
    return this._val("sensor.state") || "unavailable";
  }

  get _connected() {
    // BLE models expose a connection switch; cloud models an online sensor.
    if (this._eid("switch.connection")) return this._val("switch.connection") === "on";
    return this._val("binary_sensor.online") === "on";
  }

  async _loadMachines() {
    try {
      const res = await this._hass.callWS({ type: "xbloom/machines" });
      this._machines = res.machines || [];
      this._showInSidebar = !!res.show_in_sidebar;
      // An entry's cog on the integration page links here with
      // ?config_entry=<id>: open that machine's Settings, once.
      const linked = new URLSearchParams(window.location.search).get("config_entry");
      if (linked && !this._linkedEntryHandled) {
        this._linkedEntryHandled = true;
        if (this._machines.some((m) => m.entry_id === linked)) {
          this._entryId = linked;
          this._tab = "settings";
        }
      }
      if (!this._machines.some((m) => m.entry_id === this._entryId)) {
        // Reopen on the machine this viewer last picked, if it still exists.
        const saved = loadPref("machine");
        this._entryId = this._machines.some((m) => m.entry_id === saved)
          ? saved
          : this._machines[0]?.entry_id || null;
      }
    } catch (err) {
      this._machines = [];
      this._toast(err.message || String(err));
    }
    this._recipeSig = this._computeRecipeSig();
    this._render();
  }

  // Changes on these entities mean the recipe store or the slots moved —
  // refetch, since the store itself isn't in any entity's state.
  _computeRecipeSig() {
    return (this._machines || [])
      .map((m) =>
        ["select.recipe", "sensor.easy_slot_a", "sensor.easy_slot_b", "sensor.easy_slot_c"]
          .map((k) => {
            const s = this._hass.states[m.entities?.[k]];
            return s ? `${s.state}|${(s.attributes.options || []).length}` : "";
          })
          .join(";"))
      .join("#");
  }

  // Everything the current screen renders, except the fast telemetry.
  _computeSig() {
    const m = this._machine;
    if (!m) return "";
    return Object.entries(m.entities)
      .filter(([k]) => !LIVE_KEYS.includes(k) && !k.startsWith("event."))
      .map(([, id]) => {
        const s = this._hass.states[id];
        if (!s) return "";
        const a = s.attributes;
        return `${s.state}|${a.min ?? ""}|${a.max ?? ""}|${a.installed_version ?? ""}|${a.operation ?? ""}`;
      })
      .join(";");
  }

  _onHassChanged() {
    if (!this._machines) return;
    // pod_detected fires after the scan was recorded in the pod library,
    // so a new notification event is the cue to refresh an open pod list.
    const podEventSig = this._val("event.notification_event") || "";
    if (podEventSig !== this._podEventSig) {
      this._podEventSig = podEventSig;
      if (this._tab === "recipes" && this._recipesView === "pods") this._loadPods();
    }
    const recipeSig = this._computeRecipeSig();
    if (recipeSig !== this._recipeSig) {
      this._recipeSig = recipeSig;
      this._loadMachines();
      return;
    }
    const sig = this._computeSig();
    if (sig !== this._sig) {
      this._render();
    } else {
      this._updateLive();
    }
  }

  // Re-rendering replaces the DOM, which would eat a half-typed value or a
  // slider mid-drag. Sliders and selects keep focus after they commit, so
  // they only count while actually being dragged / when editing a recipe or
  // an options form. A checkbox has nothing half-typed to lose.
  _hasFocus() {
    const a = this.shadowRoot.activeElement;
    if (!a) return false;
    if (a.type === "range") return this._pointerDown;
    if (a.type === "checkbox") return false;
    if (a.tagName === "SELECT") return !!this._editor || !!this._flow;
    return ["INPUT", "TEXTAREA"].includes(a.tagName);
  }

  // ---------------------------------------------------------------- actions

  _toast(message) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true })
    );
  }

  async _call(domain, service, data = {}, withResponse = false) {
    try {
      if (withResponse) {
        const res = await this._hass.callWS({
          type: "call_service", domain, service, service_data: data, return_response: true,
        });
        return res?.response ?? true;
      }
      await this._hass.callService(domain, service, data);
      return true;
    } catch (err) {
      this._toast(err.message || String(err));
      return false;
    }
  }

  _press(key) {
    const id = this._eid(key);
    return id ? this._call("button", "press", { entity_id: id }) : false;
  }

  _xb(service, data = {}) {
    return this._call("xb", service, { ...data, config_entry_id: this._entryId }, true);
  }

  async _brewRecipe(recipe) {
    const sel = this._eid("select.recipe");
    if (!sel) return;
    if (!(await this._call("select", "select_option", { entity_id: sel, option: recipe.name }))) return;
    if (await this._press("button.execute_recipe")) {
      this._recipeView = null;
      this._tab = "home";
      this._render();
    }
  }

  async _saveEditor() {
    const { uid, recipe } = this._editor;
    const r = { ...recipe, name: String(recipe.name || "").trim() };
    if (!r.name) return this._toast(this._t("name_required"));
    if (!r.pours?.length) return this._toast(this._t("pours_required"));
    if (isTea(r)) {
      r.dose_g = 0;
      r.ratio = null;
    }
    const body = {};
    for (const k of EDIT_FIELDS) body[k] = r[k];
    // JSON is valid YAML — the services parse it with yaml.safe_load.
    const res = uid
      ? await this._xb("edit_recipe", { recipe: uid, changes: JSON.stringify(body) })
      : await this._xb("create_recipe", { recipe_yaml: JSON.stringify(body) });
    if (!res) return;
    this._toast(this._t("saved"));
    this._editor = null;
    this._recipeView = res.uid || uid || null;
    await this._loadMachines();
  }

  async _deleteRecipe(uid) {
    if (this._confirm !== `delete:${uid}`) {
      this._confirm = `delete:${uid}`;
      return this._render();
    }
    this._confirm = null;
    if (await this._xb("delete_recipe", { recipe: uid })) {
      this._toast(this._t("deleted"));
      this._recipeView = null;
      await this._loadMachines();
    }
  }

  async _duplicateRecipe(recipe) {
    const body = {};
    for (const k of EDIT_FIELDS) body[k] = recipe[k];
    // create_recipe dedupes the name with a " (2)" suffix.
    const res = await this._xb("create_recipe", { recipe_yaml: JSON.stringify(body) });
    if (res) {
      this._recipeView = res.uid;
      await this._loadMachines();
    }
  }

  async _writeSlot(slot, uid) {
    if (!uid) return;
    if (await this._xb("write_recipe_to_easy_slot", { slot, recipe: uid })) {
      this._toast(this._t("slot_written", { slot }));
      await this._loadMachines();
    }
  }

  // page 1 replaces the results, later pages append ("load more").
  async _cloudSearch(page = 1) {
    const c = this._cloud;
    if (c.loading) return;
    c.loading = true;
    // The focused search box would otherwise hold the re-render back.
    this.shadowRoot.activeElement?.blur();
    this._render();
    try {
      const res = await this._hass.callWS({
        type: "xbloom/cloud_search",
        entry_id: this._entryId,
        sort: c.sort,
        page,
        ...(c.q.trim() ? { keyword: c.q.trim() } : {}),
        ...(c.category ? { category: c.category } : {}),
        ...(c.src ? { src: c.src } : {}),
      });
      c.results = page > 1 ? [...(c.results || []), ...res.recipes] : res.recipes;
      c.page = res.page;
      c.totalPage = res.total_page;
      c.total = res.total;
    } catch (err) {
      this._toast(err.message || String(err));
      if (c.results === null) c.results = [];
    }
    c.loading = false;
    this._render();
  }

  async _importCloud(identifier, item) {
    if (!identifier) return;
    const key = item ? this._cloudKey(item) : identifier;
    this._cloud.importing = key;
    this._render();
    const data = identifier.includes("://") ? { share_url: identifier } : { recipe_id: identifier };
    const res = await this._xb("cloud_import_recipe", data);
    this._cloud.importing = null;
    if (res) {
      this._cloud.imported.add(key);
      if (!item) this._shareLink = "";
      this._toast(this._t("import_done", { name: res.name }));
      await this._loadMachines();
    } else {
      this._render();
    }
  }

  async _loadPods() {
    try {
      const res = await this._hass.callWS({ type: "xbloom/pods", entry_id: this._entryId });
      this._pods.list = res.pods || [];
    } catch (err) {
      this._toast(err.message || String(err));
      if (this._pods.list === null) this._pods.list = [];
    }
    this._render();
  }

  get _openPod() {
    return this._pods.list?.find((p) => p.xid === this._pods.open) || null;
  }

  async _savePodRecipe() {
    const pod = this._openPod;
    if (!pod) return;
    try {
      const res = await this._hass.callWS({
        type: "xbloom/pods/save_recipe", entry_id: this._entryId, xid: pod.xid, index: this._pods.recipe,
      });
      this._toast(this._t(res.added ? "saved_as" : "already_saved", { name: res.name }));
      await this._loadMachines();
    } catch (err) {
      this._toast(err.message || String(err));
    }
  }

  // "auto" follows Home Assistant's country (the app's own region rule).
  async _setStoreRegion(region) {
    try {
      await this._hass.callWS({ type: "xbloom/set_store_region", entry_id: this._entryId, region });
    } catch (err) {
      return this._toast(err.message || String(err));
    }
    this._cloud.detail = null;
    this._cloud.open = null;
    return this._loadMachines();
  }

  async _setShowInSidebar(show) {
    try {
      const res = await this._hass.callWS({ type: "xbloom/set_show_in_sidebar", show_in_sidebar: show });
      this._showInSidebar = !!res.show_in_sidebar;
    } catch (err) {
      this._toast(err.message || String(err));
    }
    this._render();
  }

  // ---- Options flow (HA's own config_entries/options/flow REST API)

  // The flow's text lives in the integration's backend translations.
  _fl(key, placeholders) {
    return (this._flowLocalize || this._hass.localize)(`component.xb.${key}`, placeholders) || "";
  }

  // hass.callApi rejects with { error, status_code, body }, not an Error.
  _apiError(err) {
    return err?.body?.message || err?.error || err?.message || String(err);
  }

  async _startFlow() {
    const flow = { id: null, step: null, values: {}, busy: true };
    this._flow = flow;
    this._render();
    try {
      // One after the other: each resolves to a localize holding what was
      // loaded so far, so only the last one is sure to have both.
      await this._hass.loadBackendTranslation("options", "xb");
      const localize = await this._hass.loadBackendTranslation("selector", "xb");
      if (typeof localize === "function") this._flowLocalize = localize;
      const step = await this._hass.callApi("POST", "config/config_entries/options/flow", {
        handler: this._entryId,
        show_advanced_options: false,
      });
      this._onFlowStep(flow, step);
    } catch (err) {
      if (this._flow !== flow) return;
      this._flow = null;
      this._toast(this._apiError(err));
      this._render();
    }
  }

  async _submitFlow(data) {
    const flow = this._flow;
    if (!flow?.id || flow.busy) return;
    flow.busy = true;
    this._render();
    try {
      this._onFlowStep(flow, await this._hass.callApi("POST", `config/config_entries/options/flow/${flow.id}`, data));
    } catch (err) {
      if (this._flow !== flow) return;
      flow.busy = false;
      // A schema rejection (HTTP 400) names the fields: show it on them.
      const errors = err?.body?.errors;
      if (errors && typeof errors === "object") flow.step = { ...flow.step, errors };
      else this._toast(this._apiError(err));
      this._render();
    }
  }

  // Drop an open flow (leaving it for another machine or tab), and tell HA.
  _abandonFlow() {
    const id = this._flow?.id;
    this._flow = null;
    if (id) this._hass.callApi("DELETE", `config/config_entries/options/flow/${id}`).catch(() => {});
  }

  _closeFlow() {
    this._abandonFlow();
    this._render();
  }

  // `flow` is the flow the request was made for: abandoned meanwhile
  // (cancel, another machine or tab), its answer is dropped, and a flow HA
  // opened for it is closed.
  _onFlowStep(flow, step) {
    if (this._flow !== flow) {
      if (step.flow_id && (step.type === "form" || step.type === "menu")) {
        this._hass.callApi("DELETE", `config/config_entries/options/flow/${step.flow_id}`).catch(() => {});
      }
      return;
    }
    if (step.type === "form" || step.type === "menu") {
      // A new step starts from its own defaults; a re-shown one (errors)
      // keeps what was typed.
      const same = flow.step?.step_id === step.step_id;
      this._flow = { id: step.flow_id, step, values: same ? flow.values : {}, busy: false };
    } else {
      const entryId = this._entryId;
      this._flow = null;
      if (step.type === "create_entry") this._toast(this._t("options_saved"));
      else if (step.type === "abort") this._toast(this._fl(`options.abort.${step.reason}`, step.description_placeholders) || step.reason);
      this._reloadAfterOptions(entryId);
    }
    this._render();
  }

  // Most option changes reload the entry, and a reloading machine is
  // missing from xbloom/machines for a moment: ask again until it is back,
  // or the panel would stay on "no machines".
  async _reloadAfterOptions(entryId, tries = 10) {
    for (let i = 0; i < tries; i++) {
      await this._loadMachines();
      if (this._machines?.some((m) => m.entry_id === entryId)) {
        // While it was missing, _loadMachines fell back to another machine.
        if (this._entryId !== entryId) {
          this._entryId = entryId;
          this._render();
        }
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
  }

  // What the form's fields hold now, typed for the flow's schema.
  _flowFormData() {
    const data = {};
    for (const item of this._flow.step.data_schema || []) {
      const el = this.shadowRoot.querySelector(`[data-flow-field="${CSS.escape(item.name)}"]`);
      if (!el) continue;
      if (el.type === "checkbox") data[item.name] = el.checked;
      else if (el.type === "number") {
        if (el.value !== "") data[item.name] = Number(el.value);
      } else if (el.type === "password") {
        if (el.value !== "") data[item.name] = el.value;
      } else data[item.name] = el.value;
    }
    return data;
  }

  // Retry the cloud lookup for a pod scanned while it failed.
  async _refreshPod() {
    const pod = this._openPod;
    if (!pod || this._pods.refreshing) return;
    this._pods.refreshing = true;
    this._render();
    try {
      const res = await this._hass.callWS({ type: "xbloom/pods/refresh", entry_id: this._entryId, xid: pod.xid });
      this._toast(this._t(res.updated ? "pod_loaded" : "pod_still_unavailable"));
    } catch (err) {
      this._toast(err.message || String(err));
    }
    this._pods.refreshing = false;
    await this._loadPods();
  }

  async _forgetPod() {
    const pod = this._openPod;
    if (!pod) return;
    if (this._confirm !== `forget:${pod.xid}`) {
      this._confirm = `forget:${pod.xid}`;
      return this._render();
    }
    this._confirm = null;
    try {
      await this._hass.callWS({ type: "xbloom/pods/delete", entry_id: this._entryId, xid: pod.xid });
    } catch (err) {
      return this._toast(err.message || String(err));
    }
    this._pods.open = null;
    return this._loadPods();
  }

  _cloudKey(item) {
    return String(item.community_recipe_id ?? item.share_url);
  }

  _onClick(ev) {
    const el = ev.target.closest("[data-action]");
    // Any click outside the open machine menu closes it.
    if (this._machineMenu && el?.dataset.action !== "machine-menu" && el?.dataset.action !== "pick-machine") {
      this._machineMenu = false;
      this._render();
    }
    if (!el || el.disabled) return;
    const a = el.dataset.action;
    const arg = el.dataset.arg;
    const recipe = this._findRecipe(arg);
    switch (a) {
      case "machine-menu":
        this._machineMenu = !this._machineMenu;
        return this._render();
      case "pick-machine":
        this._machineMenu = false;
        if (arg === this._entryId) return this._render();
        this._entryId = arg;
        savePref("machine", arg);
        this._abandonFlow();
        this._recipeView = null;
        this._editor = null;
        return this._render();
      case "tab":
        this._tab = arg;
        this._abandonFlow();
        this._recipeView = null;
        this._editor = null;
        this._confirm = null;
        this._render();
        // Machine-side settings (display units, store region) can change
        // without any entity changing — refresh them on every tab switch.
        return this._loadMachines();
      case "press":
        return this._press(arg);
      // Segmented buttons standing in for a select entity.
      case "set-pattern":
        return this._call("select", "select_option", { entity_id: this._eid("select.pour_pattern"), option: arg });
      case "set-mode":
        return this._call("select", "select_option", { entity_id: this._eid("select.mode"), option: arg });
      case "toggle-connection":
        return this._call("switch", this._connected ? "turn_off" : "turn_on", {
          entity_id: this._eid("switch.connection"),
        });
      case "recipes-view":
        this._recipesView = arg;
        this._recipeView = null;
        this._editor = null;
        this._pods.open = null;
        this._render();
        if (arg === "cloud" && this._cloud.results === null) this._cloudSearch();
        if (arg === "pods") this._loadPods();
        return undefined;
      case "open-pod":
        this._pods = { ...this._pods, open: arg, recipe: 0, bean: false };
        this._confirm = null;
        return this._render();
      case "close-pod":
        this._pods.open = null;
        this._confirm = null;
        return this._render();
      case "pod-recipe":
        this._pods.recipe = Number(arg);
        return this._render();
      case "toggle-bean":
        this._pods.bean = !this._pods.bean;
        return this._render();
      case "save-pod-recipe":
        return this._savePodRecipe();
      case "forget-pod":
        return this._forgetPod();
      case "refresh-pod":
        return this._refreshPod();
      case "cloud-filter": {
        const [key, value] = arg.split(":");
        this._cloud[key] = value;
        return this._cloudSearch();
      }
      case "open-cloud":
        return this._openCloudDetail(Number(arg));
      case "close-cloud":
        this._cloud.open = null;
        this._cloud.detail = null;
        return this._render();
      case "cloud-search":
        return this._cloudSearch();
      case "cloud-more":
        return this._cloudSearch(this._cloud.page + 1);
      case "cloud-import": {
        const item = this._cloud.results?.[Number(arg)];
        return item && this._importCloud(item.share_url || String(item.community_recipe_id), item);
      }
      case "import-link":
        return this._importCloud(this._shareLink.trim());
      case "filter":
        this._filter.kind = arg;
        return this._render();
      case "open-recipe":
        this._recipeView = arg;
        this._confirm = null;
        return this._render();
      case "close-recipe":
        this._recipeView = null;
        this._editor = null;
        this._confirm = null;
        return this._render();
      case "brew":
        return recipe && this._brewRecipe(recipe);
      case "new-recipe":
        this._editor = { uid: null, recipe: blankRecipe() };
        return this._render();
      case "edit-recipe":
        if (recipe) this._editor = { uid: recipe.uid, recipe: structuredClone(recipe) };
        return this._render();
      case "duplicate-recipe":
        return recipe && this._duplicateRecipe(recipe);
      case "delete-recipe":
        return this._deleteRecipe(arg);
      case "write-slot":
        return this._writeSlot(arg, this._recipeView);
      case "write-slot-from":
        return this._writeSlot(arg, this.shadowRoot.querySelector(`#slot-${arg}`)?.value);
      case "add-pour":
        this._editor.recipe.pours.push(blankPour());
        return this._render();
      case "remove-pour":
        this._editor.recipe.pours.splice(Number(arg), 1);
        return this._render();
      case "move-pour": {
        const [i, d] = arg.split(":").map(Number);
        const p = this._editor.recipe.pours;
        if (i + d < 0 || i + d >= p.length) return;
        [p[i], p[i + d]] = [p[i + d], p[i]];
        return this._render();
      }
      case "save-recipe":
        return this._saveEditor();
      case "cancel-edit":
        this._editor = null;
        return this._render();
      case "advanced": {
        const v = Number(this.shadowRoot.querySelector(`#adv-${arg}`)?.value);
        return this._xb("advanced_settings", { [arg]: v });
      }
      case "set-store-region":
        return this._setStoreRegion(arg);
      case "open-flow":
        return this._startFlow();
      case "flow-menu":
        return this._submitFlow({ next_step_id: arg });
      case "flow-submit":
        return this._submitFlow(this._flowFormData());
      case "flow-cancel":
        return this._closeFlow();
      case "maint-guide":
        this._maintGuide = this._maintGuide === arg ? null : arg;
        return this._render();
      case "calibrate":
        if (this._confirm !== "calibrate") {
          this._confirm = "calibrate";
          return this._render();
        }
        this._confirm = null;
        this._render();
        return this._press("button.calibrate_grinder");
      case "cancel-confirm":
        this._confirm = null;
        return this._render();
      case "rinse-preset":
        return this._applyRinsePreset();
      default:
        return undefined;
    }
  }

  _onChange(ev) {
    const el = ev.target;
    const d = el.dataset;
    if (d.number) {
      return this._call("number", "set_value", { entity_id: this._eid(d.number), value: Number(el.value) });
    }
    if (d.select) {
      return this._call("select", "select_option", { entity_id: this._eid(d.select), option: el.value });
    }
    if (d.cloudSort !== undefined) {
      this._cloud.sort = el.value;
      return this._cloudSearch();
    }
    if (d.sidebarToggle !== undefined) return this._setShowInSidebar(el.checked);
    if (d.flowField) return this._onInput(ev, true);
    if (d.field || d.pour || d.stepTime !== undefined) this._onInput(ev, true);
    return undefined;
  }

  _onInput(ev, committed = false) {
    const el = ev.target;
    const d = el.dataset;
    if (d.cloudQ !== undefined) {
      this._cloud.q = el.value;
      return;
    }
    if (d.shareLink !== undefined) {
      this._shareLink = el.value;
      return;
    }
    // Kept so a re-render (live telemetry) doesn't wipe what was typed.
    if (d.flowField && this._flow) {
      this._flow.values[d.flowField] = el.type === "checkbox" ? el.checked : el.value;
      return;
    }
    if (d.search !== undefined) {
      this._filter.q = el.value;
      this._renderRecipeGrid();
      return;
    }
    if (d.rangeLabel) {
      const out = this.shadowRoot.querySelector(`[data-range-out="${d.rangeLabel}"]`);
      if (out) out.textContent = d.rangeFmt === "temp" ? endLabel(el.value, el.min, el.max, d.unit) : el.value;
      if (d.rangeLabel === "number.grind_size") {
        const umOut = this.shadowRoot.querySelector('[data-range-micron="number.grind_size"]');
        const um = grindMicron(el.value, this._machine?.grind_micron);
        if (umOut) umOut.textContent = um ? ` (${this._t("micron_approx", { um })})` : "";
      }
    }
    if (!this._editor) return;
    const r = this._editor.recipe;
    const parse = (v, kind) => (kind === "text" ? v : kind === "temp" ? sliderToTemp(Number(v)) : v === "" ? null : Number(v));
    if (d.stepTime !== undefined) {
      const idx = Number(d.stepTime);
      const stepVal = el.value === "" ? null : Number(el.value);
      if (stepVal != null && Number.isFinite(stepVal) && r.pours[idx]) {
        const t = pourTiming(r.pours, idx);
        const newPause = Math.min(600, Math.max(0, Math.round(stepVal) - t.overheadS));
        r.pours[idx].pause_seconds = newPause;
        const pauseInput = this.shadowRoot.querySelector(`input[data-pour="${idx}:pause_seconds"]`);
        if (pauseInput) pauseInput.value = String(newPause);
        this._updatePourTimings(committed ? null : idx);
      } else if (committed) {
        this._updatePourTimings();
      }
      if (committed) this._updateEditorSummary();
      return;
    }
    if (d.field) {
      r[d.field] = parse(el.value, d.kind);
      if (d.field === "cup_type") return this._render();
      if (d.field === "grind_size") {
        const umEl = this.shadowRoot.querySelector("[data-grind-micron]");
        const um = grindMicron(r.grind_size, this._machine?.grind_micron);
        if (umEl) umEl.textContent = um ? this._t("micron_approx", { um }) : "";
      }
    } else if (d.pour) {
      const [i, f] = d.pour.split(":");
      r.pours[Number(i)][f] = parse(el.value, d.kind);
      if (d.kind === "temp") {
        const out = this.shadowRoot.querySelector(`[data-temp-out="${i}"]`);
        if (out) out.textContent = tempLabel(r.pours[Number(i)][f]);
      }
      if (["volume_ml", "flow_rate", "pause_seconds", "vibration"].includes(f)) {
        this._updatePourTimings();
      }
    }
    if (committed || d.kind !== "text") this._updateEditorSummary();
  }

  _findRecipe(uid) {
    return uid ? this._machine?.recipes.find((r) => r.uid === uid) : undefined;
  }

  // ---------------------------------------------------------------- render

  _render() {
    if (!this.shadowRoot) return;
    if (this._hasFocus()) {
      this._pendingRender = true;
      return;
    }
    this._pendingRender = false;
    this._sig = this._computeSig();
    const scrollEl = this.shadowRoot.querySelector(".content");
    const scroll = scrollEl ? scrollEl.scrollTop : 0;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>${this._renderShell()}`;
    const btn = this.shadowRoot.querySelector("ha-menu-button");
    if (btn) {
      btn.hass = this._hass;
      btn.narrow = this._narrow;
    }
    const content = this.shadowRoot.querySelector(".content");
    if (content) content.scrollTop = scroll;
    this._updateLive();
  }

  // The tabs this machine's capabilities fill (recipes need a recipe
  // store; the manual tab needs a grinder or a brewer to drive).
  get _tabs() {
    const tabs = [];
    if (this._has("recipes")) tabs.push("home", "recipes");
    if (this._has("grind") || this._has("pour")) tabs.push("manual");
    tabs.push("settings");
    return tabs;
  }

  _renderShell() {
    const m = this._machine;
    const tabs = this._tabs;
    if (m && !tabs.includes(this._tab)) this._tab = tabs[0];
    const name = (x) => x?.name || x?.title || "";
    // Several machines: the name becomes a button that opens a menu of the
    // others; one machine: just its name.
    const picker =
      (this._machines?.length || 0) > 1
        ? `<div class="machine-switch">
            <button class="machine-button" data-action="machine-menu" aria-haspopup="listbox"
              aria-expanded="${this._machineMenu}">${esc(name(m))}<svg class="caret" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
            ${this._machineMenu
              ? `<div class="machine-list" role="listbox">${this._machines
                  .map((x) => `<button role="option" aria-selected="${x.entry_id === this._entryId}"
                    class="machine-option ${x.entry_id === this._entryId ? "current" : ""}"
                    data-action="pick-machine" data-arg="${esc(x.entry_id)}">${esc(name(x))}</button>`)
                  .join("")}</div>`
              : ""}
          </div>`
        : `<div class="title">${esc(name(m))}</div>`;
    const chip = `<span class="dot"></span>${esc(this._connected ? this._fmt("sensor.state") : this._t("offline"))}`;
    // A machine without a connection switch (cloud models) can't be
    // connected from here — its chip only shows whether it is online.
    const conn = !m
      ? ""
      : this._eid("switch.connection")
        ? `<button class="chip ${this._connected ? "on" : ""}" data-action="toggle-connection">${chip}</button>`
        : `<span class="chip ${this._connected ? "on" : ""}">${chip}</span>`;
    // The bar sits under the header on wide screens and docks to the
    // bottom on phones, like the app's tab bar (CSS decides).
    return `
      <header class="toolbar">
        <ha-menu-button></ha-menu-button>
        <img class="logo light" src="/xbloom_brand/logo.png" alt="xbloom">
        <img class="logo dark" src="/xbloom_brand/dark_logo.png" alt="xbloom">
        ${picker}
        <div class="spacer"></div>
        ${conn}
      </header>
      ${m ? `<nav class="nav">${tabs
        .map((t) => `<button class="nav-item ${this._tab === t ? "active" : ""}" data-action="tab" data-arg="${t}">
            ${ICONS[t]}<span>${this._t(`tab_${t}`)}</span></button>`)
        .join("")}</nav>` : ""}
      <main class="content tab-${this._tab}">${this._renderBody()}</main>`;
  }

  _renderBody() {
    if (this._machines === null) return `<div class="empty">${this._t("loading")}</div>`;
    if (!this._machine) return `<div class="empty">${this._t("no_machines")}</div>`;
    switch (this._tab) {
      case "recipes":
        if (this._editor) return this._renderEditor();
        if (this._recipeView && this._findRecipe(this._recipeView)) return this._renderRecipeDetail();
        return this._renderRecipes();
      case "manual":
        return this._renderManual();
      case "settings":
        return this._renderSettings();
      default:
        return this._renderHome();
    }
  }

  // ---- Manual pour (shared by home and the manual tab)

  // The pour/grind page armed or open on the machine, or that manual run
  // going or paused — "brewing"/"paused" alone can't tell it from a recipe.
  _manualActive(kind) {
    return this._state === `standalone_${kind}`
      || this._st("sensor.state")?.attributes.operation === `manual_${kind}`
      // Without recipes a plain grinding/brewing state can only be manual.
      || (!this._has("recipes") && this._state === (kind === "pour" ? "brewing" : "grinding"));
  }

  get _pourActive() {
    return this._manualActive("pour");
  }

  // The live scale in a ring, filling toward `target` (ml ≈ g) when there
  // is one. The weight's unit follows the page, like the app's own pages
  // (see _weightLabel).
  _modeRing(target = 0) {
    return `
      <div class="ring" data-target="${target}">
        <svg viewBox="0 0 120 120">
          <circle class="track" cx="60" cy="60" r="54"/>
          <circle class="bar" cx="60" cy="60" r="54" data-live-ring
            stroke-dasharray="339.3" stroke-dashoffset="339.3"/>
        </svg>
        <div class="ring-center">
          <div class="big" data-live="sensor.weight" data-live-fmt="weight">–</div>
          <div class="sub">${esc(this._fmt("sensor.state"))}</div>
          ${target ? `<div class="sub dim">${this._t("target")} ${num(target)} ml</div>` : ""}
        </div>
      </div>`;
  }

  // Progress toward the volume set on the pour page.
  _pourRing() {
    const st = this._st("number.volume");
    const v = st && st.state !== "" ? Number(st.state) : NaN;
    const ml = Number.isFinite(v) ? v * (ML_PER[st.attributes.unit_of_measurement] ?? 1) : 0;
    return this._modeRing(ml);
  }

  // Home follows whatever the machine is doing: a pour, grind or scale page
  // (armed, running or paused) gets its own hero; null leaves the recipe one.
  _modeHero() {
    const state = this._state;
    const stat = (label, value, live) =>
      `<div><span class="label">${this._t(label)}</span><span class="stat" ${live ? `data-live="${live}"` : ""}>${esc(value)}</span></div>`;
    let body;
    // The same controls as the manual tab's card, so the page the machine
    // is on can be adjusted from home too.
    if (this._manualActive("pour")) {
      body = `
        ${this._pourRing()}
        <div class="stats">
          ${this._eid("sensor.water_poured") ? stat("water_poured", "–", "sensor.water_poured") : ""}
          ${stat("flow", "–", "sensor.flow_rate")}
        </div>
        <div class="mode-controls">
          ${this._numberControl("number.volume", "volume")}
          ${this._numberControl("number.temperature", "temperature")}
          ${this._patternControl()}
        </div>
        ${state === "standalone_pour" ? `<div class="hint on-dark">${this._t("pour_armed_hint")}</div>` : ""}
        ${this._manualActions("pour")}`;
    } else if (this._manualActive("grind")) {
      body = `
        ${this._modeRing()}
        <div class="stats">
          ${stat("grind", "–", "sensor.live_grind_size")}
          ${stat("rpm", "–", "sensor.live_grind_speed")}
        </div>
        <div class="mode-controls">
          ${this._numberControl("number.grind_size", "grind_size")}
          ${this._numberControl("number.rpm", "rpm")}
        </div>
        ${state === "standalone_grind" ? `<div class="hint on-dark">${this._t("grind_armed_hint")}</div>` : ""}
        ${this._manualActions("grind")}`;
    } else if (state === "standalone_scale") {
      body = `
        ${this._modeRing()}
        <div class="actions">
          <button class="btn go" data-action="press" data-arg="button.tare_scale">${this._t("tare")}</button>
          <button class="btn ghost" data-action="press" data-arg="button.scale_mode">${this._t("exit_scale")}</button>
        </div>`;
    } else {
      return null;
    }
    return `<section class="hero">${body}</section>`;
  }

  // One button that walks a manual pour/grind through its steps — arm,
  // start, pause, resume — with cancel beside it.
  _manualActions(kind, disabled = false) {
    const state = this._state;
    const active = this._manualActive(kind);
    const [go, start] = kind === "pour" ? ["pour", "start_pour"] : ["grind_btn", "start_grind"];
    const [arg, label] = active && PAUSABLE_STATES.has(state) && this._eid("button.pause")
      ? ["button.pause", state === "paused" ? "resume" : "pause"]
      : [`button.${kind === "pour" ? "pour" : "grind"}`, state === `standalone_${kind}` ? start : go];
    return `
      <div class="actions">
        <button class="btn go" data-action="press" data-arg="${arg}" ${disabled && !active ? "disabled" : ""}>${this._t(label)}</button>
        <button class="btn ghost" data-action="press" data-arg="button.cancel" ${active ? "" : "disabled"}>${this._t("cancel")}</button>
      </div>`;
  }

  // ---- Brew (home)

  _renderHome() {
    const m = this._machine;
    const state = this._state;
    const recipe = m.recipes.find((r) => r.name === this._val("select.recipe"));
    const armed = ARMED_STATES.has(state);
    const busy = BUSY_STATES.has(state);
    // Only a machine with a pause button can pause (the Original can't).
    const pausable = PAUSABLE_STATES.has(state) && !!this._eid("button.pause");
    const target = recipe ? totalWater(recipe) + Number(recipe.bypass_volume || 0) : 0;
    const alerts = [];
    if (this._val("binary_sensor.water_level") === "on" || state === "water_shortage"
      || ["water_low", "water_shortage"].includes(this._val("sensor.warning"))) alerts.push(this._t("water_low"));
    if (this._val("binary_sensor.problem") === "on") alerts.push(this._t("problem"));

    const options = (this._st("select.recipe")?.attributes.options || [])
      .filter((o) => m.recipes.some((r) => r.name === o));
    // The Studio reports "ready" after a brew; the Original before one.
    const stage = m.ready_is_idle && state === "ready" ? undefined : STAGE_OF_STATE[state];
    return `
      ${alerts.map((a) => `<div class="alert">${esc(a)}</div>`).join("")}
      <div class="brew-grid">
        ${this._modeHero() || `<section class="hero">
          ${stage === undefined
            // Idle: the machine itself, like the app's home screen.
            ? `<div class="machine">
                ${this._has("photo") ? `<img class="machine-img${this._photoCut[machineImage(m)] ? " cut" : ""}" src="${esc(machineImage(m))}" alt="xBloom Studio">` : ""}
                ${this._eid("sensor.weight") ? `<div class="big" data-live="sensor.weight" data-live-fmt="weight">–</div>` : ""}
                <div class="sub">${esc(this._fmt("sensor.state"))}</div>
              </div>`
            : `<div class="ring" data-target="${target}">
                <svg viewBox="0 0 120 120">
                  <circle class="track" cx="60" cy="60" r="54"/>
                  <circle class="bar" cx="60" cy="60" r="54" data-live-ring
                    stroke-dasharray="339.3" stroke-dashoffset="339.3"/>
                </svg>
                <div class="ring-center">
                  ${this._eid("sensor.weight") ? `<div class="big" data-live="sensor.weight" data-live-fmt="weight-brew">–</div>` : ""}
                  <div class="sub">${esc(this._fmt("sensor.state"))}</div>
                  ${target ? `<div class="sub dim">${this._t("target")} ${num(target)} ml</div>` : ""}
                </div>
              </div>`}
          <ol class="stages">${STAGES
            .map((s, i) => `<li class="${stage === i ? "active" : stage > i ? "done" : ""}">${ICONS[s]}<span>${this._t(`stage_${s}`)}</span></li>`)
            .join("")}</ol>
          ${stage !== undefined && this._eid("sensor.water_poured") ? `<div class="brew-chart" data-brew-chart data-target="${target}" data-pours="${recipe?.pours?.length || 0}" data-bypass="${Number(recipe?.bypass_volume || 0) > 0 ? 1 : 0}" hidden>
            <div class="brew-chart-head">
              <span class="label">${this._t("brew_curve")}</span>
              <span class="brew-legend">
                <span class="leg-water"><i></i>${this._t("water_poured")}</span>
                <span class="leg-yield"><i></i>${this._t("coffee_yield")}</span>
                <span class="leg-flow"><i></i>${this._t("flow")}</span>
                ${target > 0 ? `<span class="leg-target"><i></i>${this._t("target")}</span>` : ""}
              </span>
              <span class="brew-time" data-chart-time>0:00</span>
            </div>
            <div class="brew-chart-plot">
              <span class="chart-ymax" data-chart-ymax></span>
              <span class="chart-fmax" data-chart-fmax></span>
              <span class="chart-target-lbl" data-chart-target-lbl hidden></span>
              <svg viewBox="0 0 320 108" preserveAspectRatio="none" aria-hidden="true">
                <line class="grid" x1="0" y1="14" x2="320" y2="14"/>
                <line class="grid" x1="0" y1="54" x2="320" y2="54"/>
                <line class="grid" x1="0" y1="94" x2="320" y2="94"/>
                <g data-chart-markers></g>
                <line class="line-target" data-chart-target x1="0" x2="320" y1="0" y2="0" hidden/>
                <polyline class="line-flow" data-chart-flow points=""/>
                <polyline class="line-water" data-chart-water points=""/>
                <polyline class="line-yield" data-chart-yield points=""/>
              </svg>
              <div class="chart-marker-labels" data-chart-marker-labels></div>
            </div>
          </div>` : ""}
          ${this._eid("sensor.water_poured") || this._eid("sensor.brewer_temperature") || this._eid("sensor.flow_rate") ? `<div class="stats">
            ${this._eid("sensor.water_poured") ? `<div><span class="label">${this._t("water_poured")}</span><span class="stat" data-live="sensor.water_poured">–</span></div>` : ""}
            ${this._eid("sensor.brewer_temperature") ? `<div><span class="label">${this._t("brewer_temp")}</span><span class="stat" data-live="sensor.brewer_temperature" data-live-fmt="temp">–</span></div>` : ""}
            ${this._eid("sensor.flow_rate") ? `<div><span class="label">${this._t("flow")}</span><span class="stat" data-live="sensor.flow_rate">–</span></div>` : ""}
          </div>` : ""}
          ${armed ? `<div class="hint on-dark">${this._t(m.arm_buttons ? "armed_hint" : "armed_hint_local")}</div>` : ""}
          <div class="actions">
            ${pausable
              ? `<button class="btn go" data-action="press" data-arg="button.pause">${this._t(state === "paused" ? "resume" : "pause")}</button>`
              : `<button class="btn go" data-action="press" data-arg="button.execute_recipe" ${!recipe || busy || (armed && state !== "armed_recipe") ? "disabled" : ""}>
                   <svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>${this._t(state === "armed_recipe" ? "start_brew" : "load_recipe")}</button>`}
            <button class="btn ghost" data-action="press" data-arg="button.cancel" ${IDLE_STATES.has(state) ? "disabled" : ""}>${this._t("cancel")}</button>
          </div>
        </section>`}

        <section class="card recipe-panel">
          ${recipe ? this._recipeArt(recipe, "art-banner") : ""}
          <div class="card-head">
            <span class="label">${this._t("selected_recipe")}</span>
            <select data-select="select.recipe" ${busy || armed ? "disabled" : ""}>
              ${recipe ? "" : `<option selected disabled>${this._t("choose_recipe")}</option>`}
              ${options.map((o) => `<option ${recipe?.name === o ? "selected" : ""}>${esc(o)}</option>`).join("")}
            </select>
          </div>
          ${recipe ? this._renderRecipeMetrics(recipe) : `<div class="muted">${this._t("no_recipe")}</div>`}
          ${recipe ? this._renderPourTimeline(recipe, true) : ""}
        </section>
      </div>`;
  }

  // Card art: the hub's cover image when there is one, otherwise a
  // generated dot-matrix tile tinted per recipe.
  _recipeArt(r, cls = "art", image = null) {
    const tea = isTea(r) || /tea/i.test(String(r.cup_type || ""));
    if (image && SAFE_IMAGE.test(image)) {
      return `<div class="${cls} photo" style="background-image:url('${esc(image)}')"></div>`;
    }
    const h = nameHue(r.name, tea);
    const figure = tea ? `${num(totalWater(r))}<small>ml</small>` : `${num(r.dose_g, 1)}<small>g</small>`;
    return `<div class="${cls}" style="--h:${h}">
      ${tea ? ICONS.tea : ICONS.home}
      <div class="art-figure">${figure}</div>
    </div>`;
  }

  _renderRecipeMetrics(r) {
    const tea = isTea(r);
    const firstTemp = r.pours?.[0]?.temperature_c;
    const cells = tea
      ? [[this._t("water"), `${num(totalWater(r))}<small>ml</small>`],
         [this._t("temp"), tempLabel(firstTemp)],
         [this._t("pours"), num(r.pours?.length || 0)]]
      : [[this._t("dose"), `${num(r.dose_g, 1)}<small>g</small>`],
         [this._t("ratio"), `1:${num(r.ratio, 1)}`],
         [this._t("water"), `${num(totalWater(r))}<small>ml</small>`],
         [this._t("grind"), num(r.grind_size)],
         [this._t("temp"), tempLabel(firstTemp)]];
    return `<div class="metrics">${cells
      .map(([l, v]) => `<div class="metric"><div class="value">${v}</div><div class="label">${esc(l)}</div></div>`)
      .join("")}</div>`;
  }

  _renderPourTimeline(r, compact = false) {
    const pours = r.pours || [];
    let acc = 0;
    return `<ol class="timeline ${compact ? "compact" : ""}">${pours
      .map((p, i) => {
        acc += Number(p.volume_ml || 0);
        return `<li>
          <div class="step">${i + 1}</div>
          <div class="pour-main">
            <div class="pour-vol">${p.name ? `<span class="pour-name">${esc(p.name)}</span>` : ""}${num(p.volume_ml)} ml <span class="muted">→ ${num(acc)} ml</span></div>
            <div class="pour-meta">
              <span>${tempLabel(p.temperature_c)}</span>
              ${p.flow_rate != null ? `<span>${num(p.flow_rate, 1)} ml/s</span>` : ""}
              ${(PATTERNS[p.pattern] ?? p.pattern) ? `<span class="pat">${PATTERN_ICON[PATTERNS[p.pattern] ?? p.pattern] || ""}${this._t(PATTERNS[p.pattern] ?? p.pattern)}</span>` : ""}
              ${p.vibration && p.vibration !== "none" ? `<span>${this._t("vibration")}: ${this._t(`vib_${p.vibration}`)}</span>` : ""}
              ${Number(p.pause_seconds) ? `<span>⏱ ${num(p.pause_seconds)}s</span>` : ""}
            </div>
          </div>
        </li>`;
      })
      .join("")}
      ${Number(r.bypass_volume) ? `<li class="bypass"><div class="step">+</div><div class="pour-main"><div class="pour-vol">${this._t("bypass")} ${num(r.bypass_volume)} ml</div><div class="pour-meta"><span>${tempLabel(r.bypass_temperature)}</span></div></div></li>` : ""}
    </ol>`;
  }

  // ---- Recipes

  _renderRecipes() {
    const switcher = `<div class="segmented wide">${[["mine", "my_recipes"], ["pods", "pods"], ["cloud", "cloud"]]
      .map(([v, label]) => `<button class="${this._recipesView === v ? "active" : ""}" data-action="recipes-view" data-arg="${v}">${this._t(label)}</button>`)
      .join("")}</div>`;
    if (this._recipesView === "cloud") {
      return this._cloud.open != null ? this._renderCloudDetail() : switcher + this._renderCloud();
    }
    if (this._recipesView === "pods") {
      return this._openPod ? this._renderPodDetail(this._openPod) : switcher + this._renderPods();
    }
    const kinds = ["all", "coffee", "tea"];
    return `
      ${switcher}
      <div class="recipes-bar">
        <input class="search" type="search" data-search placeholder="${this._t("search")}" value="${esc(this._filter.q)}">
        <div class="segmented">${kinds
          .map((k) => `<button class="${this._filter.kind === k ? "active" : ""}" data-action="filter" data-arg="${k}">${this._t(k)}</button>`)
          .join("")}</div>
        <button class="btn primary small" data-action="new-recipe">+ ${this._t("new_recipe")}</button>
      </div>
      <div class="grid" id="recipe-grid">${this._recipeCards()}</div>`;
  }

  // ---- Pods (pod library — modeled on the app's PodsDetailActivity)

  _when(iso) {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    const lang = this._hass?.locale?.language || "en";
    return d.toLocaleString(lang, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  _podArt(pod, cls = "art") {
    const image = SAFE_IMAGE.test(pod.image || "") ? pod.image : null;
    // The app tints the pod screen with the pod's own colour (theColor).
    const tint = POD_COLOR.test(pod.color || "") ? pod.color : null;
    const style = [tint && `--pod:${tint}`, image && `background-image:url('${esc(image)}')`]
      .filter(Boolean).join(";");
    return image
      ? `<div class="${cls} photo pod-art" style="${style}"></div>`
      : `<div class="${cls} pod-art" style="${style}">${ICONS.home}<div class="art-figure">${esc(pod.xid)}</div></div>`;
  }

  _renderPods() {
    const list = this._pods.list;
    if (list === null) return `<div class="empty">${this._t("loading")}</div>`;
    if (!list.length) return `<div class="empty">${this._t("pods_empty")}</div>`;
    return `<div class="grid">${list
      .map((pod) => `<button class="recipe-card" data-action="open-pod" data-arg="${esc(pod.xid)}">
          ${this._podArt(pod)}
          <div class="rc-body">
            <div class="rc-top">
              ${pod.type ? `<span class="badge">${esc(pod.type)}</span>` : ""}
              <span class="badge gold">${esc(pod.xid)}</span>
              ${pod.recipes?.length ? "" : `<span class="badge warn-badge">!</span>`}
            </div>
            <div class="rc-name"><span class="muted">xbloom｜</span>${esc(pod.name || pod.xid)}</div>
            ${pod.roaster ? `<div class="muted small">${esc(pod.roaster)}</div>` : ""}
            ${pod.origin ? `<div class="rc-specs"><span>${esc(pod.origin)}</span></div>` : ""}
            <div class="muted small">${esc(this._t("last_scanned", { when: this._when(pod.last_scanned) }))} · ${esc(this._t("scans", { n: pod.scans || 1 }))}</div>
          </div>
        </button>`)
      .join("")}</div>`;
  }

  _renderPodDetail(pod) {
    const recipes = pod.recipes || [];
    const index = Math.min(this._pods.recipe, Math.max(0, recipes.length - 1));
    const recipe = recipes[index];
    const confirmForget = this._confirm === `forget:${pod.xid}`;
    const roast = Number(pod.roast) || 0;
    const bean = [
      ["notes", pod.flavor], ["process", pod.process], ["variety", pod.varietal],
      ["type", pod.type], ["origin", pod.origin],
    ].filter(([, v]) => v);
    return `
      <button class="link" data-action="close-pod">‹ ${this._t("back")}</button>
      <div class="detail-grid">
      <section class="card pod-card">
        ${this._podArt(pod, "art-hero")}
        ${recipes.length ? "" : `<div class="alert">${this._t("pod_no_info")}</div>
          <button class="btn go" data-action="refresh-pod" ${this._pods.refreshing ? "disabled" : ""}>
            ${this._t(this._pods.refreshing ? "loading" : "pod_retry")}</button>`}
        ${recipes.length > 1 ? `<div class="segmented wide">${recipes
          .map((r, i) => `<button class="${i === index ? "active" : ""}" data-action="pod-recipe" data-arg="${i}">${esc(r.name)}</button>`)
          .join("")}</div>` : ""}
        <button class="pod-row" data-action="toggle-bean" aria-expanded="${this._pods.bean}">
          ${SAFE_IMAGE.test(pod.image || "") ? `<img class="pod-thumb" src="${esc(pod.image)}" alt="">` : ""}
          <span class="pod-row-text">
            <b><span class="muted">xbloom｜</span>${esc(pod.name || pod.xid)}</b>
            <span class="muted small">${esc(pod.roaster || pod.origin || "")}</span>
          </span>
          <span class="pod-arrow">${this._pods.bean ? "▾" : "▸"}</span>
        </button>
        ${this._pods.bean ? `
        <div class="bean-sheet">
          <h2>${this._t("bean_info")}</h2>
          ${pod.introduce ? `<p class="small">${esc(pod.introduce)}</p>` : ""}
          ${roast ? `<div class="kv"><span>${this._t("roast")}</span>
            <span class="roast">${[1, 2, 3, 4, 5].map((n) => `<i class="${n <= roast ? "on" : ""}"></i>`).join("")}</span></div>` : ""}
          ${bean.map(([k, v]) => `<div class="kv"><span>${this._t(k)}</span><span>${esc(v)}</span></div>`).join("")}
        </div>` : ""}
        ${recipe ? this._renderRecipeMetrics(recipe) : ""}
      </section>
      ${recipe ? `<section class="card"><h2>${this._t("pours")}</h2>${this._renderPourTimeline(recipe)}</section>` : ""}
      </div>
      <div class="actions">
        <button class="btn go" data-action="save-pod-recipe" ${recipe ? "" : "disabled"}>${this._t("save_to_mine")}</button>
        <button class="btn danger" data-action="forget-pod">${this._t(confirmForget ? "confirm_delete" : "delete")}</button>
      </div>`;
  }

  _renderCloud() {
    const c = this._cloud;
    const chips = (key, values) => `<div class="segmented">${values
      .map(([v, label]) => `<button class="${c[key] === v ? "active" : ""}" data-action="cloud-filter" data-arg="${key}:${v}" ${c.loading ? "disabled" : ""}>${this._t(label)}</button>`)
      .join("")}</div>`;
    const localShares = new Set(this._machine.recipes.map((r) => r.share_url).filter(Boolean));
    let list = "";
    if (c.results === null) {
      list = c.loading ? `<div class="empty">${this._t("loading")}</div>` : "";
    } else if (!c.results.length) {
      list = `<div class="empty">${this._t("cloud_empty")}</div>`;
    } else {
      list = `<div class="grid">${c.results.map((item, i) => this._cloudCard(item, i, localShares)).join("")}</div>`;
    }
    return `
      <div class="hint">${this._t("cloud_hint")}</div>
      <section class="card">
        <div class="label">${this._t("share_link")}</div>
        <div class="slot-write">
          <input type="text" data-share-link value="${esc(this._shareLink)}" placeholder="https://share-h5.xbloom.com/?id=…">
          <button class="btn small" data-action="import-link" ${c.importing ? "disabled" : ""}>${this._t("import_link")}</button>
        </div>
      </section>
      <div class="recipes-bar">
        <input class="search" type="search" data-cloud-q placeholder="${this._t("cloud_search")}" value="${esc(c.q)}">
        <button class="btn primary small" data-action="cloud-search" ${c.loading ? "disabled" : ""}>${this._t("search_btn")}</button>
      </div>
      <div class="recipes-bar">
        ${chips("category", [["", "all"], ["coffee", "coffee"], ["tea", "tea"]])}
        ${chips("src", [["", "all"], ["official", "official"], ["user", "community"]])}
        <select data-cloud-sort ${c.loading ? "disabled" : ""}>${["likes", "downloads", "date"]
          .map((s) => `<option value="${s}" ${c.sort === s ? "selected" : ""}>${this._t(`sort_${s}`)}</option>`)
          .join("")}</select>
      </div>
      ${c.total != null && c.results?.length ? `<div class="muted small">${this._t("results", { n: num(c.total) })}</div>` : ""}
      ${list}
      ${c.results?.length && c.page < c.totalPage
        ? `<button class="btn dashed" data-action="cloud-more" ${c.loading ? "disabled" : ""}>${this._t(c.loading ? "loading" : "load_more")}</button>`
        : ""}`;
  }

  _cloudCard(item, i, localShares) {
    const key = this._cloudKey(item);
    const done = this._cloud.imported.has(key) || (item.share_url && localShares.has(item.share_url));
    const busy = this._cloud.importing === key;
    const tea = /tea/i.test(String(item.cup_type || ""));
    const tags = [...(item.origin || []), item.roast, ...(item.flavor || [])].filter(Boolean).slice(0, 4);
    // The card opens the recipe's detail page; its Import button keeps its
    // own action (the closest data-action wins).
    return `<div class="recipe-card clickable" data-action="open-cloud" data-arg="${i}" role="button" tabindex="0">
      ${this._recipeArt({ name: item.name, cup_type: item.cup_type, dose_g: item.dose_g, pours: [{ volume_ml: item.total_water_ml || 0 }] }, "art", item.image_url)}
      <div class="rc-body">
        <div class="rc-top">
          ${item.cup_type ? `<span class="badge ${tea ? "tea" : ""}">${esc(item.cup_type)}</span>` : ""}
          ${item.official ? `<span class="badge gold">${this._t("official")}</span>` : ""}
          ${item.likes_count != null ? `<span class="likes">♥ ${num(item.likes_count)}</span>` : ""}
        </div>
        <div class="rc-name">${esc(item.name)}</div>
        ${!item.official && item.user_name ? `<div class="muted small">${esc(this._t("by", { name: item.user_name }))}</div>` : ""}
        <div class="rc-specs">
          ${Number(item.dose_g) ? `<span>${num(item.dose_g, 1)}g</span>` : ""}
          ${Number(item.ratio) ? `<span>1:${num(item.ratio, 1)}</span>` : ""}
          ${Number(item.total_water_ml) ? `<span>${num(item.total_water_ml)}ml</span>` : ""}
          ${item.pour_count ? `<span>${this._t("pours")} ${num(item.pour_count)}</span>` : ""}
        </div>
        ${tags.length ? `<div class="rc-tags">${tags.map((t) => `<span>${esc(t)}</span>`).join("")}</div>` : ""}
        <button class="btn small ${done ? "" : "go"}" data-action="cloud-import" data-arg="${i}" ${done || busy || this._cloud.importing ? "disabled" : ""}>
          ${this._t(done ? "imported" : busy ? "importing" : "import")}</button>
      </div>
    </div>`;
  }

  // ---- Cloud recipe detail (what collective.xbloom.com/recipe/{id} shows)

  async _openCloudDetail(index) {
    const item = this._cloud.results?.[index];
    if (!item) return;
    this._cloud.open = index;
    this._cloud.detail = null;
    this._render();
    try {
      this._cloud.detail = await this._hass.callWS({
        type: "xbloom/cloud_detail", entry_id: this._entryId, community_recipe_id: item.community_recipe_id,
      });
    } catch (err) {
      this._toast(err.message || String(err));
      this._cloud.detail = { failed: true };
    }
    if (this._cloud.open === index) this._render();
  }

  _renderCloudDetail() {
    const item = this._cloud.results?.[this._cloud.open] || {};
    const d = this._cloud.detail;
    const back = `<button class="link" data-action="close-cloud">‹ ${this._t("back")}</button>`;
    if (!d) return `${back}<div class="empty">${this._t("loading")}</div>`;
    const r = d.failed ? item : d;
    const localShares = new Set(this._machine.recipes.map((x) => x.share_url).filter(Boolean));
    const key = this._cloudKey(item);
    const done = this._cloud.imported.has(key) || (item.share_url && localShares.has(item.share_url));
    const busy = this._cloud.importing === key;
    const tea = /tea/i.test(String(r.cup_type || ""));
    const roast = Number(r.roast) || 0;
    const rows = [["origin", r.origin], ["process", r.process], ["variety", r.varietal],
      ["type", r.type], ["notes", r.flavor]].filter(([, v]) => v && typeof v === "string");
    const product = SAFE_STORE_LINK.test(d.product_url || "") ? d.product_url : null;
    // Korea / China: the regional store's xPod page (only ever one of the
    // panel's own known store URLs).
    const regional = d.store_url && d.store_url === this._machine?.store?.pods ? d.store_url : null;
    const recipe = { name: r.name, cup_type: tea ? "tea" : r.cup_type, dose_g: r.dose_g, ratio: r.ratio,
      grind_size: r.grind_size, pours: r.pours || [] };
    return `${back}
      <div class="detail-grid">
      <section class="card detail">
        <div class="detail-hero">
          ${this._recipeArt({ name: r.name, cup_type: r.cup_type, dose_g: r.dose_g, pours: [] }, "art-hero", r.image_url)}
          <div class="detail-head">
            <div class="rc-top">
              ${r.cup_type ? `<span class="badge ${tea ? "tea" : ""}">${esc(r.cup_type)}</span>` : ""}
              ${r.official ? `<span class="badge gold">${this._t("official")}</span>` : ""}
              ${r.likes_count != null ? `<span class="likes">♥ ${num(r.likes_count)}</span>` : ""}
            </div>
            <h1>${esc(r.name)}</h1>
            <div class="dim small">${esc([!r.official && r.user_name ? this._t("by", { name: r.user_name }) : "",
              r.upload_date ? this._t("uploaded", { date: r.upload_date }) : ""].filter(Boolean).join(" · "))}</div>
          </div>
        </div>
        ${d.failed ? `<div class="alert">${this._t("cloud_detail_failed")}</div>` : ""}
        ${r.introduce ? `<p class="intro">${esc(r.introduce)}</p>` : ""}
        ${roast || rows.length ? `<div class="bean-sheet">
          ${roast ? `<div class="kv"><span>${this._t("roast")}</span>
            <span class="roast">${[1, 2, 3, 4, 5].map((n) => `<i class="${n <= roast ? "on" : ""}"></i>`).join("")}</span></div>` : ""}
          ${rows.map(([k, v]) => `<div class="kv"><span>${this._t(k)}</span><span>${esc(v)}</span></div>`).join("")}
        </div>` : ""}
        ${r.dose_g != null ? this._renderRecipeMetrics(recipe) : ""}
        ${r.rpm ? `<div class="kv"><span>${this._t("rpm")}</span><span>${num(r.rpm)}</span></div>` : ""}
      </section>
      ${(r.pours || []).length ? `<section class="card"><h2>${this._t("pours")}</h2>${this._renderPourTimeline(recipe)}</section>` : ""}
      </div>
      <div class="actions">
        <button class="btn ${done ? "" : "go"}" data-action="cloud-import" data-arg="${this._cloud.open}" ${done || busy || this._cloud.importing ? "disabled" : ""}>
          ${this._t(done ? "imported" : busy ? "importing" : "import")}</button>
        ${product ? `<a class="btn" href="${product}" target="_blank" rel="noopener noreferrer">${this._t("buy_beans")} ↗</a>` : ""}
        ${regional ? `<a class="btn" href="${regional}" target="_blank" rel="noopener noreferrer">${this._t(`store_${d.store_region}`)} ↗</a>` : ""}
      </div>`;
  }

  _renderRecipeGrid() {
    const grid = this.shadowRoot.querySelector("#recipe-grid");
    if (grid) grid.innerHTML = this._recipeCards();
  }

  _recipeCards() {
    const q = this._filter.q.trim().toLowerCase();
    const list = this._machine.recipes
      .filter((r) => !q || r.name.toLowerCase().includes(q))
      .filter((r) => this._filter.kind === "all" || (this._filter.kind === "tea") === isTea(r))
      .sort((a, b) => a.name.localeCompare(b.name));
    if (!list.length) return `<div class="empty">${this._t("empty_recipes")}</div>`;
    const selected = this._val("select.recipe");
    return list
      .map((r) => {
        const tea = isTea(r);
        return `<button class="recipe-card ${r.name === selected ? "selected" : ""}" data-action="open-recipe" data-arg="${esc(r.uid)}">
          ${this._recipeArt(r)}
          <div class="rc-body">
            <div class="rc-top"><span class="badge ${tea ? "tea" : ""}">${esc(this._t(`cup_${r.cup_type}`))}</span></div>
            <div class="rc-name">${esc(r.name)}</div>
            <div class="rc-specs">
              ${tea ? "" : `<span>1:${num(r.ratio, 1)}</span>`}
              <span>${num(totalWater(r))}ml</span>
              <span>${tempLabel(r.pours?.[0]?.temperature_c)}</span>
              ${tea ? "" : `<span>#${num(r.grind_size)}</span>`}
            </div>
          </div>
        </button>`;
      })
      .join("");
  }

  _renderRecipeDetail() {
    const r = this._findRecipe(this._recipeView);
    const state = this._state;
    const blocked = BUSY_STATES.has(state) || ARMED_STATES.has(state);
    const confirmDelete = this._confirm === `delete:${r.uid}`;
    return `
      <button class="link" data-action="close-recipe">‹ ${this._t("back")}</button>
      <div class="detail-grid">
      <section class="card detail">
        <div class="detail-hero">
          ${this._recipeArt(r, "art-hero")}
          <div class="detail-head">
            <span class="badge ${isTea(r) ? "tea" : ""}">${esc(this._t(`cup_${r.cup_type}`))}</span>
            <h1>${esc(r.name)}</h1>
            ${r.source ? `<div class="dim small">${this._t("source")}: ${esc(r.source)}</div>` : ""}
          </div>
        </div>
        ${this._renderRecipeMetrics(r)}
        ${isTea(r) ? "" : `<div class="kv"><span>${this._t("rpm")}</span><span>${num(r.rpm)}</span></div>`}
      </section>
      <section class="card">
        <h2>${this._t("pours")}</h2>
        ${this._renderPourTimeline(r)}
      </section>
      </div>
      ${blocked ? `<div class="hint">${this._t("busy_hint")}</div>` : ""}
      <div class="actions">
        <button class="btn go" data-action="brew" data-arg="${esc(r.uid)}" ${blocked ? "disabled" : ""}><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>${this._t("brew_this")}</button>
        <button class="btn" data-action="edit-recipe" data-arg="${esc(r.uid)}">${this._t("edit")}</button>
        <button class="btn" data-action="duplicate-recipe" data-arg="${esc(r.uid)}">${this._t("duplicate")}</button>
        <button class="btn danger" data-action="delete-recipe" data-arg="${esc(r.uid)}">${this._t(confirmDelete ? "confirm_delete" : "delete")}</button>
      </div>
      ${isTea(r) ? "" : `
      <section class="card">
        <div class="label">${this._t("write_slot")}</div>
        <div class="slot-row">${["A", "B", "C"]
          .map((s) => `<button class="btn small" data-action="write-slot" data-arg="${s}">${this._t("slot")} ${s}</button>`)
          .join("")}</div>
      </section>`}`;
  }

  // ---- Editor

  _renderEditor() {
    const { recipe: r } = this._editor;
    const tea = isTea(r);
    const um = grindMicron(r.grind_size, this._machine?.grind_micron);
    const grindHint = this._machine?.grind_micron
      ? `<small class="field-hint" data-grind-micron>${um ? esc(this._t("micron_approx", { um })) : ""}</small>`
      : "";
    const field = (key, label, attrs, unit = "", hint = "") => `
      <label class="field"><span>${this._t(label)}</span>
        <span class="input-unit"><input type="number" data-field="${key}" value="${esc(r[key] ?? "")}" ${attrs}>${unit ? `<em>${unit}</em>` : ""}</span>
        ${hint}
      </label>`;
    return `
      <button class="link" data-action="cancel-edit">‹ ${this._t("back")}</button>
      <section class="card">
        <label class="field wide"><span>${this._t("name")}</span>
          <input type="text" data-field="name" data-kind="text" value="${esc(r.name)}" maxlength="64">
        </label>
        <label class="field"><span>${this._t("cup_type")}</span>
          <select data-field="cup_type" data-kind="text">${CUP_TYPES
            .map((c) => `<option value="${c}" ${r.cup_type === c || (c === "x_pod" && r.cup_type === "xpod") ? "selected" : ""}>${this._t(`cup_${c}`)}</option>`)
            .join("")}</select>
        </label>
        <div class="field-grid">
          ${tea ? "" : field("dose_g", "dose", 'min="1" max="100" step="0.1"', "g")}
          ${tea ? "" : field("ratio", "ratio", 'min="1" max="50" step="0.1"', "1:x")}
          ${tea ? "" : field("grind_size", "grind", 'min="0" max="80" step="1"', "", grindHint)}
          ${tea ? "" : field("rpm", "rpm", 'min="60" max="120" step="10"')}
          ${field("bypass_volume", "bypass_volume", 'min="0" max="200" step="1"', "ml")}
          ${field("bypass_temperature", "bypass_temperature", 'min="0" max="100" step="1"', "°C")}
        </div>
        <div class="summary" id="editor-summary">${this._editorSummary()}</div>
      </section>
      <h2>${this._t("pours")}</h2>
      ${r.pours.map((p, i) => this._renderPourEditor(p, i, r.pours.length)).join("")}
      <button class="btn dashed" data-action="add-pour">+ ${this._t("add_pour")}</button>
      <div class="actions sticky">
        <button class="btn primary" data-action="save-recipe">${this._t("save")}</button>
        <button class="btn" data-action="cancel-edit">${this._t("cancel")}</button>
      </div>`;
  }

  _pourHintText(t) {
    const base = this._t("pour_est", { pour: t.pourS });
    return t.vibS > 0 ? `${base} · ${this._t("vib_est", { vib: t.vibS })}` : base;
  }

  _updatePourTimings(skipStepIdx = null) {
    if (!this._editor || isTea(this._editor.recipe)) return;
    const pours = this._editor.recipe.pours;
    let startS = 0;
    for (let i = 0; i < pours.length; i++) {
      const t = pourTiming(pours, i);
      const clock = this.shadowRoot.querySelector(`[data-pour-clock="${i}"]`);
      if (clock) clock.textContent = this._t("step_clock", { t: fmtClock(startS) });
      const hint = this.shadowRoot.querySelector(`[data-pour-hint="${i}"]`);
      if (hint) hint.textContent = this._pourHintText(t);
      if (i !== skipStepIdx) {
        const stepInput = this.shadowRoot.querySelector(`input[data-step-time="${i}"]`);
        if (stepInput) stepInput.value = String(t.stepS);
      }
      startS += t.stepS;
    }
  }

  _renderPourEditor(p, i, count) {
    const pattern = PATTERNS[p.pattern] ?? p.pattern;
    const t = Number(p.temperature_c);
    const tea = isTea(this._editor.recipe);
    const pours = this._editor.recipe.pours;
    let startS = 0;
    let timing = null;
    if (!tea) {
      for (let j = 0; j < i; j++) startS += pourTiming(pours, j).stepS;
      timing = pourTiming(pours, i);
    }
    return `
      <section class="card pour-edit">
        <div class="pour-head">
          <div class="step">${i + 1}</div>
          ${tea ? "" : `<span class="pour-clock" data-pour-clock="${i}">${esc(this._t("step_clock", { t: fmtClock(startS) }))}</span>`}
          <div class="spacer"></div>
          <button class="icon" title="${this._t("move_up")}" data-action="move-pour" data-arg="${i}:-1" ${i === 0 ? "disabled" : ""}>↑</button>
          <button class="icon" title="${this._t("move_down")}" data-action="move-pour" data-arg="${i}:1" ${i === count - 1 ? "disabled" : ""}>↓</button>
          <button class="icon danger" title="${this._t("remove")}" data-action="remove-pour" data-arg="${i}" ${count <= 1 ? "disabled" : ""}>✕</button>
        </div>
        <div class="field-grid">
          <label class="field"><span>${this._t("volume")}</span>
            <span class="input-unit"><input type="number" data-pour="${i}:volume_ml" value="${esc(p.volume_ml)}" min="1" max="500" step="1"><em>ml</em></span></label>
          <label class="field"><span>${this._t("flow_rate")}</span>
            <span class="input-unit"><input type="number" data-pour="${i}:flow_rate" value="${esc(p.flow_rate ?? 3)}" min="0.5" max="5" step="0.1"><em>ml/s</em></span></label>
          <label class="field"><span>${this._t("pause_s")}</span>
            <span class="input-unit"><input type="number" data-pour="${i}:pause_seconds" value="${esc(p.pause_seconds ?? 0)}" min="0" max="600" step="1"><em>s</em></span></label>
          ${tea ? "" : `<label class="field"><span>${this._t("step_time")}</span>
            <span class="input-unit"><input type="number" data-step-time="${i}" value="${timing.stepS}" min="0" max="900" step="1"><em>s</em></span></label>`}
        </div>
        ${tea ? "" : `<div class="pour-hint" data-pour-hint="${i}">${esc(this._pourHintText(timing))}</div>`}
        <label class="field wide"><span>${this._t("temperature")} <b data-temp-out="${i}">${tempLabel(t)}</b></span>
          <input type="range" data-pour="${i}:temperature_c" data-kind="temp" min="39" max="96" step="1" value="${tempToSlider(t)}">
        </label>
        <div class="field-grid">
          <label class="field"><span>${this._t("pattern")}</span>
            <select data-pour="${i}:pattern" data-kind="text">${PATTERNS
              .map((x) => `<option value="${x}" ${pattern === x ? "selected" : ""}>${this._t(x)}</option>`).join("")}</select></label>
          <label class="field"><span>${this._t("vibration")}</span>
            <select data-pour="${i}:vibration" data-kind="text">${VIBRATIONS
              .map((x) => `<option value="${x}" ${(p.vibration || "none") === x ? "selected" : ""}>${this._t(`vib_${x}`)}</option>`).join("")}</select></label>
        </div>
      </section>`;
  }

  _editorSummary() {
    const r = this._editor.recipe;
    const sum = pourSum(r) + Number(r.bypass_volume || 0);
    if (isTea(r)) return `${this._t("water")}: <b>${num(sum)} ml</b>`;
    const total = Number(r.dose_g || 0) * Number(r.ratio || 0);
    const mismatch = Math.abs(sum - total) >= 1;
    return `${this._t("water")}: <b>${num(total)} ml</b> · ${this._t("pours")}: ${num(sum)} ml
      ${mismatch ? `<div class="warn">${esc(this._t("total_mismatch", { sum: num(sum), total: num(total) }))}</div>` : ""}`;
  }

  _updateEditorSummary() {
    const el = this.shadowRoot.querySelector("#editor-summary");
    if (el && this._editor) el.innerHTML = this._editorSummary();
  }

  // ---- Manual

  _numberControl(key, label) {
    const s = this._st(key);
    if (!s) return "";
    const a = s.attributes;
    const v = Number(s.state);
    // The pour temperature slider's ends are RT/BP. Judged by the slider's
    // own min/max, not 39/96, so it holds when HA shows the entity in °F.
    const isTemp = key === "number.temperature";
    const unit = isTemp ? "" : a.unit_of_measurement || "";
    const shown = !Number.isFinite(v)
      ? "–"
      : isTemp
        ? endLabel(v, a.min, a.max, a.unit_of_measurement)
        : num(v);
    const grindUm = key === "number.grind_size" && this._machine?.grind_micron
      ? grindMicron(v, this._machine.grind_micron)
      : null;
    const grindSpan = key === "number.grind_size" && this._machine?.grind_micron
      ? `<span class="dim small" data-range-micron="number.grind_size">${grindUm ? ` (${esc(this._t("micron_approx", { um: grindUm }))})` : ""}</span>`
      : "";
    return `
      <label class="field wide"><span>${this._t(label)} <b><span data-range-out="${key}">${shown}</span> ${esc(unit)}${grindSpan}</b></span>
        <input type="range" data-number="${key}" data-range-label="${key}" ${isTemp ? `data-range-fmt="temp" data-unit="${esc(a.unit_of_measurement || "")}"` : ""} min="${a.min}" max="${a.max}"
          step="${isTemp && a.unit_of_measurement === "°F" ? "any" : a.step}"
          value="${Number.isFinite(v) ? v : a.min}" ${s.state === "unavailable" ? "disabled" : ""}>
      </label>`;
  }

  _patternControl() {
    const s = this._st("select.pour_pattern");
    if (!s) return "";
    return `
      <div class="segmented wide">${(s.attributes.options || PATTERNS)
        .map((o) => `<button class="${s.state === o ? "active" : ""}" data-action="set-pattern" data-arg="${esc(o)}">${PATTERN_ICON[o] || ""}${this._t(o)}</button>`)
        .join("")}</div>`;
  }

  // Configure the manual pour card for a spiral filter rinse (50 mL @ 93 °C)
  // without starting the pour — the user still presses Pour to begin.
  async _applyRinsePreset() {
    const snap = (val, st, isFahrenheit = false) => {
      const a = st?.attributes || {};
      let x = val;
      const step = Number(a.step);
      if (!isFahrenheit && Number.isFinite(step) && step > 0) x = Math.round(x / step) * step;
      x = Number(x.toFixed(2));
      const min = Number(a.min);
      const max = Number(a.max);
      if (Number.isFinite(min)) x = Math.max(min, x);
      if (Number.isFinite(max)) x = Math.min(max, x);
      return x;
    };
    const volSt = this._st("number.volume");
    const tempSt = this._st("number.temperature");
    const patSt = this._st("select.pour_pattern");
    if (!patSt || !(patSt.attributes.options || PATTERNS).includes("spiral")) return;

    const volUnit = volSt?.attributes.unit_of_measurement || "mL";
    const tempUnit = tempSt?.attributes.unit_of_measurement || "°C";
    const volVal = snap(50 / (ML_PER[volUnit] ?? 1), volSt);
    const tempIsF = tempUnit === "°F";
    const tempVal = snap(tempIsF ? (93 * 9) / 5 + 32 : 93, tempSt, tempIsF);

    let callsRan = 0;
    let allOk = true;
    // Sequential writes avoid racing on the GATT characteristic if armed.
    if (volSt) {
      callsRan++;
      allOk = (await this._call("number", "set_value", { entity_id: volSt.entity_id, value: volVal })) && allOk;
    }
    if (tempSt) {
      callsRan++;
      allOk = (await this._call("number", "set_value", { entity_id: tempSt.entity_id, value: tempVal })) && allOk;
    }
    callsRan++;
    allOk = (await this._call("select", "select_option", { entity_id: patSt.entity_id, option: "spiral" })) && allOk;

    if (callsRan > 0 && allOk) {
      const volDigits = volUnit === "mL" || volUnit === "ml" ? 0 : volUnit === "fl. oz." ? 1 : 2;
      this._toast(this._t("rinse_applied", {
        vol: `${num(volVal, volDigits)} ${volUnit}`,
        temp: `${num(tempVal)} ${tempUnit}`,
      }));
    }
  }

  _renderManual() {
    const state = this._state;
    const busy = BUSY_STATES.has(state) || ARMED_STATES.has(state);
    const patSt = this._st("select.pour_pattern");
    const canRinse = !!patSt && (patSt.attributes.options || PATTERNS).includes("spiral");
    const rinseDisabled = busy || state === "standalone_pour"
      || ["number.volume", "number.temperature", "select.pour_pattern"]
        .some((k) => this._st(k)?.state === "unavailable");
    const live = (key, label) => this._eid(key)
      ? `<div><span class="label">${this._t(label)}</span><span data-live="${key}">–</span></div>`
      : "";
    return `
      ${this._machine.arm_buttons ? `<div class="hint">${this._t("arm_hint")}</div>` : ""}
      <div class="cols">
      ${this._has("recipes") ? "" : this._statusCard()}
      ${this._has("grind") ? `
      <section class="card">
        <h2 class="with-icon">${ICONS.grind}${this._t("grinder")}</h2>
        ${this._numberControl("number.grind_size", "grind_size")}
        ${this._numberControl("number.rpm", "rpm")}
        <div class="stats inline">
          ${live("sensor.live_grind_size", "grind")}
          ${live("sensor.live_grind_speed", "rpm")}
        </div>
        ${this._manualActions("grind", busy)}
      </section>` : ""}

      ${this._has("pour") ? `
      <section class="card">
        <div class="card-head">
          <h2 class="with-icon">${ICONS.pour}${this._t("brewer")}</h2>
          ${canRinse ? `<button class="btn small" data-action="rinse-preset" ${rinseDisabled ? "disabled" : ""}>${this._t("rinse_filter")}</button>` : ""}
        </div>
        ${this._pourActive && this._eid("sensor.weight") ? this._pourRing() : ""}
        ${this._numberControl("number.volume", "volume")}
        ${this._numberControl("number.temperature", "temperature")}
        ${this._patternControl()}
        ${this._manualActions("pour", busy)}
      </section>` : ""}

      ${this._has("tare") ? `
      <section class="card">
        <h2 class="with-icon">${ICONS.scale}${this._t("scale")}</h2>
        <div class="big center" data-live="sensor.weight" data-live-fmt="weight">–</div>
        <div class="actions">
          <button class="btn" data-action="press" data-arg="button.tare_scale">${this._t("tare")}</button>
          <button class="btn" data-action="press" data-arg="button.scale_mode">${this._t(state === "standalone_scale" ? "exit_scale" : "scale_mode")}</button>
        </div>
      </section>` : ""}
      </div>`;
  }

  // A machine without the Brew tab (no recipes — the Original) gets its
  // status at the top of Manual instead, like the app's machine screen.
  _statusCard() {
    const row = (key, label) => this._eid(key)
      ? `<div class="kv"><span>${this._t(label)}</span><span>${esc(this._fmt(key))}</span></div>`
      : "";
    const warning = this._val("sensor.warning");
    return `
      <section class="card">
        <h2>${this._t("status")}</h2>
        ${row("sensor.state", "status")}
        ${warning && warning !== "none" ? row("sensor.warning", "warning") : ""}
        ${row("sensor.brew_progress", "brew_progress")}
        ${row("sensor.pod", "pod")}
      </section>`;
  }

  // ---- Settings

  // Scale calibration and descaling have no BLE command (the official app
  // only shows instructions), so the panel offers the steps and shows
  // when the machine reports the task running.
  _maintGuideRow(task, runningState, stepsKey) {
    const open = this._maintGuide === task;
    const running = this._state === runningState;
    return `<div class="row">
        <span>${this._t(task)}${running ? ` <span class="chip on"><span class="dot"></span>${this._t("on_machine_now")}</span>` : ""}</span>
        <button class="btn small" data-action="maint-guide" data-arg="${task}">${this._t(open ? "hide" : "how_to")}</button>
      </div>
      ${open ? `<div class="maint-guide">
        <ol>${this._t(stepsKey).map((s) => `<li>${esc(s)}</li>`).join("")}</ol>
        <div class="muted small">${this._t("on_machine_only")}</div>
      </div>` : ""}`;
  }

  _renderSettings() {
    if (this._flow) return this._renderFlow();
    const m = this._machine;
    const modeState = this._st("select.mode");
    const coffee = m.recipes.filter((r) => !isTea(r)).sort((a, b) => a.name.localeCompare(b.name));
    // toLevel maps the machine's reading to the slider's level scale; the
    // sensors report raw device values, not levels. A pour-radius level is
    // relative to a per-device center from the cloud, which the panel
    // doesn't have, so that slider starts in the middle.
    const level = (key, toLevel, min, max, label) => {
      const cur = toLevel();
      const v = Number.isFinite(cur) ? Math.min(max, Math.max(min, Math.round(cur))) : min;
      return `
        <div class="adv-row">
          <label class="field wide"><span>${this._t(label)} <b data-range-out="adv-${key}">${v}</b></span>
            <input type="range" id="adv-${key}" data-range-label="adv-${key}" min="${min}" max="${max}" step="1" value="${v}">
          </label>
          <button class="btn small" data-action="advanced" data-arg="${key}">${this._t("apply")}</button>
        </div>`;
    };
    const fw = this._st("update.firmware");
    // A status-only machine (no controls yet) has no Brew or Manual tab, so
    // its status leads Settings.
    const statusOnly = !this._tabs.some((t) => t !== "settings");
    return `
      ${statusOnly ? `<div class="hint">${this._t("status_only")}</div>` : ""}
      <div class="cols">
      ${statusOnly ? this._statusCard() : ""}
      ${this._eid("switch.connection") || modeState ? `
      <section class="card">
        ${this._eid("switch.connection") ? `
        <div class="row">
          <span>${this._t("connection")}</span>
          <button class="btn small ${this._connected ? "" : "primary"}" data-action="toggle-connection">
            ${this._t(this._connected ? "disconnect" : "connect")}</button>
        </div>` : ""}
        ${modeState ? `
        <div class="row">
          <span>${this._t("mode")}</span>
          <div class="segmented">${(modeState.attributes.options || ["pro", "easy"])
            .map((o) => `<button class="${modeState.state === o ? "active" : ""}" data-action="set-mode" data-arg="${esc(o)}">${this._t(o)}</button>`)
            .join("")}</div>
        </div>` : ""}
      </section>` : ""}

      ${this._has("easy_slots") ? `
      <section class="card">
        <h2>${this._t("easy_slots")}</h2>
        ${["A", "B", "C"].map((s) => {
          const cur = m.easy_slots?.[s];
          return `<div class="slot">
            <div class="slot-letter">${s}</div>
            <div class="slot-body">
              <div class="slot-name">${cur ? esc(cur.name) : `<span class="muted">${this._t("empty_slot")}</span>`}</div>
              <div class="slot-write">
                <select id="slot-${s}">${cur ? "" : `<option value="" selected disabled>${this._t("choose")}</option>`}${coffee
                  .map((r) => `<option value="${esc(r.uid)}" ${cur?.uid === r.uid ? "selected" : ""}>${esc(r.name)}</option>`)
                  .join("")}</select>
                <button class="btn small" data-action="write-slot-from" data-arg="${s}">${this._t("write")}</button>
              </div>
            </div>
          </div>`;
        }).join("")}
      </section>` : ""}

      ${this._has("advanced_settings") ? `
      <section class="card">
        <h2>${this._t("advanced")}</h2>
        ${level("pour_radius_level", () => 2, 0, 4, "pour_radius")}
        ${level("vibration_amplitude_level",
          () => (Number(this._val("sensor.vibration_amplitude")) - 1000) / 100, 0, 5, "vibration_amp")}
        ${level("display_brightness_level", () => NaN, 1, 3, "brightness")}
      </section>` : ""}

      ${this._has("calibrate_grinder") || this._has("tare") || m.descale_guide ? `
      <section class="card">
        <h2>${this._t("maintenance")}</h2>
        ${this._has("calibrate_grinder") ? `
        <div class="row">
          <span>${this._t("calibrate_grinder")}</span>
          <span class="row-actions">
            ${this._confirm === "calibrate" ? `<button class="btn small" data-action="cancel-confirm">${this._t("cancel")}</button>` : ""}
            <button class="btn small ${this._confirm === "calibrate" ? "danger" : ""}" data-action="calibrate"
              ${BUSY_STATES.has(this._state) || !this._connected ? "disabled" : ""}>
              ${this._t(this._confirm === "calibrate" ? "confirm_calibrate" : "calibrate_grinder")}</button>
          </span>
        </div>` : ""}
        ${this._has("tare") ? `
        ${this._maintGuideRow("calibrate_scale", "calibrating_scale", "scale_cal_steps")}
        ${this._maintGuideRow("descale", "descaling", "descale_steps")}` : ""}
        ${m.descale_guide ? this._maintGuideRow("descale", "descaling", m.descale_guide) : ""}
      </section>` : ""}

      <section class="card">
        <h2>${this._t("store")}</h2>
        <div class="row">
          <span>${this._t("store_region")}</span>
          <div class="segmented">${["auto", "global", "kr", "cn"]
            .map((r) => `<button class="${(m.store_region_setting || "auto") === r ? "active" : ""}" data-action="set-store-region" data-arg="${r}" ${this._hass?.user?.is_admin ? "" : "disabled"}>${this._t(`region_${r}`)}</button>`)
            .join("")}</div>
        </div>
        ${(m.store_region_setting || "auto") === "auto"
          ? `<div class="muted small">${esc(this._t("region_auto_hint", { region: this._t(`region_${m.store_auto_region || "global"}`) }))}</div>` : ""}
        ${m.store?.home ? `<a class="btn" href="${esc(m.store.home)}" target="_blank" rel="noopener noreferrer">${this._t(`store_${m.store_region}`)} ↗</a>` : ""}
      </section>

      ${this._hass?.user?.is_admin ? `
      <section class="card">
        <h2>${this._t("integration")}</h2>
        <label class="row">
          <span>${this._t("show_in_sidebar")}</span>
          <input type="checkbox" class="toggle" role="switch" data-sidebar-toggle ${this._showInSidebar ? "checked" : ""}>
        </label>
        <div class="muted small">${this._t("show_in_sidebar_hint")}</div>
        <div class="row">
          <span>${this._t("machine_options")}</span>
          <button class="btn small" data-action="open-flow">${this._t("open")}</button>
        </div>
        <div class="muted small">${this._t("machine_options_hint")}</div>
      </section>` : ""}

      <section class="card device-card">
        ${this._has("photo") ? `
        <div class="device-stage"><img class="device-img${this._photoCut[machineImage(m)] ? " cut" : ""}" src="${esc(machineImage(m))}" alt="xBloom Studio"></div>` : ""}
        <h2>${this._t("device")}</h2>
        ${this._has("photo") ? `
        <div class="kv"><span>${this._t("color")}</span>
          <span>${esc(this._t(m.detected_color ? `color_${m.detected_color}` : "color_unknown"))}</span></div>` : ""}
        ${this._eid("switch.connection") ? `<div class="kv"><span>${this._t("mac")}</span><span>${esc(m.mac)}</span></div>` : ""}
        <div class="kv"><span>${this._t("serial")}</span><span>${esc(this._eid("sensor.serial_number") ? this._fmt("sensor.serial_number") : m.serial || "–")}</span></div>
        ${this._eid("update.firmware") || !this._eid("sensor.panel_mcu") ? `
        <div class="kv"><span>${this._t("firmware")}</span><span>${esc(fw?.attributes.installed_version || "–")}</span></div>` : ""}
        ${["panel_mcu", "power_mcu"].map((k) => this._eid(`sensor.${k}`)
          ? `<div class="kv"><span>${this._t(k)}</span><span>${esc(this._fmt(`sensor.${k}`))}</span></div>` : "").join("")}
      </section>
      </div>`;
  }

  // One step of the options flow, drawn from the schema HA serializes —
  // only the field kinds config_flow.py's options steps use.
  _renderFlow() {
    const { step, values, busy } = this._flow;
    const back = `<button class="btn small" data-action="flow-cancel">${this._t("cancel")}</button>`;
    if (!step) return `<section class="card flow"><div class="empty">${this._t("loading")}</div>${back}</section>`;
    const k = `options.step.${step.step_id}`;
    const ph = step.description_placeholders || undefined;
    const title = this._fl(`${k}.title`, ph) || this._t("machine_options");
    const desc = this._fl(`${k}.description`, ph);
    const head = `<h2>${esc(title)}</h2>${desc ? `<div class="flow-desc">${esc(desc)}</div>` : ""}`;
    if (step.type === "menu") {
      const opts = Array.isArray(step.menu_options) ? step.menu_options : Object.keys(step.menu_options || {});
      return `<section class="card flow">${head}
        <div class="flow-menu">${opts
          .map((o) => `<button class="btn" data-action="flow-menu" data-arg="${esc(o)}" ${busy ? "disabled" : ""}>${esc(this._fl(`${k}.menu_options.${o}`) || o)}</button>`)
          .join("")}</div>
        <div class="row-actions">${back}</div></section>`;
    }
    const err = (key) => (key ? esc(this._fl(`options.error.${key}`, ph) || key) : "");
    const errors = step.errors || {};
    const fields = (step.data_schema || []).map((item) => {
      const name = item.name;
      const label = this._fl(`${k}.data.${name}`) || name;
      const help = this._fl(`${k}.data_description.${name}`);
      const value = values[name] ?? item.description?.suggested_value ?? item.default ?? "";
      const attr = `data-flow-field="${esc(name)}"`;
      const sel = item.selector || {};
      let input;
      if (sel.select) {
        const tk = sel.select.translation_key;
        const opts = (sel.select.options || []).map((o) => (typeof o === "object" ? o : { value: o, label: o }));
        input = `<select ${attr}>${value === "" ? `<option value="" selected disabled>${this._t("choose")}</option>` : ""}${opts
          .map((o) => `<option value="${esc(o.value)}" ${String(o.value) === String(value) ? "selected" : ""}>${esc((tk && this._fl(`selector.${tk}.options.${o.value}`)) || o.label)}</option>`)
          .join("")}</select>`;
      } else if (sel.text?.multiline) {
        input = `<textarea ${attr} rows="14" spellcheck="false">${esc(value)}</textarea>`;
      } else if (sel.boolean || item.type === "boolean") {
        input = `<input type="checkbox" class="toggle" ${attr} ${value === true ? "checked" : ""}>`;
      } else if (item.type === "integer" || item.type === "float" || sel.number) {
        const min = item.valueMin ?? sel.number?.min;
        const max = item.valueMax ?? sel.number?.max;
        input = `<input type="number" ${attr} value="${esc(value)}" ${min !== undefined ? `min="${min}"` : ""} ${max !== undefined ? `max="${max}"` : ""} step="${item.type === "integer" ? 1 : "any"}">`;
      } else {
        const type = sel.text?.type === "password" ? "password" : "text";
        // A password is never pre-filled, only kept while being typed.
        const shown = type === "password" ? values[name] ?? "" : value;
        input = `<input type="${type}" ${attr} value="${esc(shown)}" autocomplete="off">`;
      }
      return `<label class="field wide"><span>${esc(label)}</span>${input}
        ${help ? `<small class="muted">${esc(help)}</small>` : ""}
        ${errors[name] ? `<small class="flow-error">${err(errors[name])}</small>` : ""}</label>`;
    }).join("");
    return `<section class="card flow">${head}
      ${errors.base ? `<div class="flow-error">${err(errors.base)}</div>` : ""}
      ${fields}
      <div class="row-actions">${back}
        <button class="btn small primary" data-action="flow-submit" ${busy ? "disabled" : ""}>${this._t("submit")}</button></div>
    </section>`;
  }

  // ---------------------------------------------------------------- live

  // The scale reading in the unit the machine's own screen uses (g/oz/ml —
  // its display-unit setting); the sensor itself is grams. For water,
  // 1 g ≈ 1 ml, which is what the machine shows in ml mode. A running
  // recipe and the grind page follow the app's AutoActivity/GrinderActivity
  // instead (weightUnit()): ml mode reads in g there, only oz is converted.
  _scaleWeightGrams() {
    const st = this._st("sensor.weight");
    const v = Number(st?.state);
    if (!st || st.state === "" || !Number.isFinite(v)) return null;
    return v * (GRAMS_PER[st.attributes.unit_of_measurement] ?? 1);
  }

  _waterPouredMl() {
    const st = this._st("sensor.water_poured");
    const v = Number(st?.state);
    if (!st || st.state === "" || !Number.isFinite(v)) return null;
    return v * (ML_PER[st.attributes.unit_of_measurement] ?? 1);
  }

  _syncBrewChartState() {
    const chart = this._brewChart;
    const reset = () => {
      chart.startedAt = 0;
      chart.lastAt = 0;
      chart.pausedAt = 0;
      chart.pausedMs = 0;
      chart.points = [];
      chart.markers = [];
      chart.lastEventSig = "";
      chart.flowing = false;
      chart.lastRiseT = -1;
      chart.lastRiseWater = 0;
      chart.active = false;
    };
    if (this._entryId !== chart.entryId) {
      chart.entryId = this._entryId;
      reset();
    }
    if (this._manualActive("pour") || this._manualActive("grind")) {
      reset();
      return;
    }
    const state = this._state;
    const now = performance.now();
    if (CHART_RECORD_STATES.has(state) && this._eid("sensor.water_poured")) {
      const ev = this._st("event.notification_event");
      if (!chart.active) {
        reset();
        chart.active = true;
        chart.startedAt = now;
        chart.lastEventSig = ev?.state || "";
      } else if (chart.pausedAt) {
        chart.pausedMs += Math.max(0, now - chart.pausedAt);
        chart.pausedAt = 0;
      }
      let elapsed = Math.max(0, (now - chart.startedAt - chart.pausedMs) / 1000);
      const water = this._waterPouredMl();
      // Priority A: hardware bloom event carries an exact 0-based pour_index.
      if (ev?.state && ev.state !== chart.lastEventSig) {
        chart.lastEventSig = ev.state;
        const idx = ev.attributes?.pour_index;
        if (ev.attributes?.event_type === "bloom" && Number.isInteger(idx) && idx >= 0) {
          const pour = idx + 1;
          if (!chart.markers.some((m) => m.pour === pour)) {
            chart.markers.push({ pour, t: elapsed });
          }
          chart.flowing = true;
          chart.lastRiseT = elapsed;
          if (water != null) chart.lastRiseWater = water;
        }
      }
      if (chart.points.length >= 600) return;
      if (chart.lastAt !== 0 && now - chart.lastAt < 900) return;
      const weight = this._scaleWeightGrams();
      if (water == null && weight == null) return;
      const prevWater = chart.points.reduceRight((acc, p) => (acc != null ? acc : p.water), null);
      if (water != null && prevWater != null && prevWater >= 5 && water < prevWater - 5) {
        chart.startedAt = now;
        chart.pausedAt = 0;
        chart.pausedMs = 0;
        chart.points = [];
        chart.markers = [];
        chart.flowing = false;
        chart.lastRiseT = -1;
        chart.lastRiseWater = 0;
        elapsed = 0;
      }
      let flow = null;
      if (water != null) {
        let ref = null;
        for (let i = chart.points.length - 1; i >= 0; i -= 1) {
          const p = chart.points[i];
          if (p.water != null && elapsed - p.t >= 2.5) {
            ref = p;
            break;
          }
        }
        if (!ref) {
          ref = chart.points.find((p) => p.water != null && elapsed - p.t >= 0.8) || null;
        }
        if (ref) {
          const raw = (water - ref.water) / (elapsed - ref.t);
          const clamped = raw < 0.15 ? 0 : Math.min(8, raw);
          flow = Math.round(clamped * 10) / 10;
        }
        // Priority B: pause-to-resume fallback when bloom events are absent.
        const f = flow ?? 0;
        if (!chart.flowing && chart.markers.length === 0 && (water >= 0.5 || f >= 0.4)) {
          chart.markers.push({ pour: 1, t: elapsed });
          chart.flowing = true;
          chart.lastRiseT = elapsed;
          chart.lastRiseWater = water;
        } else if (chart.flowing) {
          if (water >= chart.lastRiseWater + 0.4 || f >= 0.4) {
            chart.lastRiseT = elapsed;
            chart.lastRiseWater = Math.max(chart.lastRiseWater, water);
          } else if (chart.lastRiseT >= 0 && elapsed - chart.lastRiseT >= 4.0) {
            chart.flowing = false;
          }
        } else if (chart.markers.length > 0 && (water >= chart.lastRiseWater + 1.0 || f >= 0.6)) {
          const lastM = chart.markers[chart.markers.length - 1];
          if (!lastM || elapsed - lastM.t >= 4.0) {
            chart.markers.push({ pour: lastM ? lastM.pour + 1 : 1, t: elapsed });
          }
          chart.flowing = true;
          chart.lastRiseT = elapsed;
          chart.lastRiseWater = water;
        }
      }
      chart.points.push({
        t: elapsed,
        water: water != null ? Math.max(0, water) : null,
        weight: weight != null ? Math.max(0, weight) : null,
        flow,
      });
      chart.lastAt = now;
    } else if (CHART_PAUSE_STATES.has(state)) {
      if (chart.active) {
        if (!chart.pausedAt) chart.pausedAt = now;
      } else {
        reset();
      }
    } else if (CHART_DONE_STATES.has(state)) {
      chart.active = false;
      chart.pausedAt = 0;
    } else {
      reset();
    }
  }

  _updateBrewChart() {
    const box = this.shadowRoot?.querySelector("[data-brew-chart]");
    if (!box) return;
    const pts = this._brewChart.points;
    if (pts.length < 2) {
      box.hidden = true;
      return;
    }
    box.hidden = false;
    const target = Number(box.dataset.target) || 0;
    const recipePours = Number(box.dataset.pours) || 0;
    const hasBypass = box.dataset.bypass === "1";
    const maxVal = Math.max(
      target,
      ...pts.map((p) => Math.max(p.water ?? 0, p.weight ?? 0)),
      50,
    );
    const yMax = Math.ceil(maxVal / 50) * 50;
    const maxFlow = Math.max(...pts.map((p) => p.flow ?? 0), 0);
    const fMax = Math.max(5, Math.ceil(maxFlow));
    const lastT = pts[pts.length - 1].t;
    const xMax = Math.max(lastT, 30);
    const yOf = (v, lim) => 94 - (Math.min(v, lim) / lim) * 80;
    const toPt = (p, v, lim = yMax) => `${((p.t / xMax) * 320).toFixed(1)},${yOf(v, lim).toFixed(1)}`;
    const flowPts = pts.filter((p) => p.flow != null).map((p) => toPt(p, p.flow, fMax)).join(" ");
    const waterPts = pts.filter((p) => p.water != null).map((p) => toPt(p, p.water)).join(" ");
    const yieldPts = pts.filter((p) => p.weight != null).map((p) => toPt(p, p.weight)).join(" ");
    box.querySelector("[data-chart-flow]")?.setAttribute("points", flowPts);
    box.querySelector("[data-chart-water]")?.setAttribute("points", waterPts);
    box.querySelector("[data-chart-yield]")?.setAttribute("points", yieldPts);
    const yLabel = box.querySelector("[data-chart-ymax]");
    if (yLabel) yLabel.textContent = `${yMax} mL`;
    const fLabel = box.querySelector("[data-chart-fmax]");
    if (fLabel) fLabel.textContent = `${fMax} mL/s`;
    const targetLine = box.querySelector("[data-chart-target]");
    const targetLbl = box.querySelector("[data-chart-target-lbl]");
    if (target > 0) {
      const yT = yOf(target, yMax);
      if (targetLine) {
        targetLine.setAttribute("y1", yT.toFixed(1));
        targetLine.setAttribute("y2", yT.toFixed(1));
        targetLine.removeAttribute("hidden");
      }
      if (targetLbl) {
        targetLbl.textContent = `${this._t("target")} ${Math.round(target)} mL`;
        targetLbl.style.top = `${((yT / 108) * 100).toFixed(1)}%`;
        targetLbl.classList.toggle("below", yT < 26);
        targetLbl.removeAttribute("hidden");
      }
    } else {
      targetLine?.setAttribute("hidden", "");
      targetLbl?.setAttribute("hidden", "");
    }
    const markersG = box.querySelector("[data-chart-markers]");
    const markerLabels = box.querySelector("[data-chart-marker-labels]");
    if (markersG) markersG.textContent = "";
    if (markerLabels) markerLabels.textContent = "";
    const sorted = [...this._brewChart.markers].sort((a, b) => a.t - b.t);
    let lastPct = -Infinity;
    for (const m of sorted) {
      const x = (m.t / xMax) * 320;
      if (markersG) {
        const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
        line.setAttribute("class", "marker-line");
        line.setAttribute("x1", x.toFixed(1));
        line.setAttribute("x2", x.toFixed(1));
        line.setAttribute("y1", "14");
        line.setAttribute("y2", "94");
        markersG.appendChild(line);
      }
      const pct = (m.t / xMax) * 100;
      if (markerLabels && pct - lastPct >= 8) {
        const span = document.createElement("span");
        span.className = "chart-marker-lbl";
        span.style.left = `${Math.min(95, Math.max(3, pct)).toFixed(1)}%`;
        span.textContent = hasBypass && recipePours > 0 && m.pour === recipePours + 1
          ? this._t("bypass")
          : this._t("pour_stage", { n: m.pour });
        markerLabels.appendChild(span);
        lastPct = pct;
      }
    }
    const timeEl = box.querySelector("[data-chart-time]");
    if (timeEl) {
      const secs = Math.max(0, Math.round(lastT));
      timeEl.textContent = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`;
    }
  }

  _weightLabel(brewing = false) {
    const grams = this._scaleWeightGrams();
    if (grams == null) return null;
    const grinding = this._state === "grinding" || this._manualActive("grind");
    switch (this._machine?.weight_unit) {
      case "ml":
        return `${num(grams, 1)} ${brewing || grinding ? "g" : "ml"}`;
      case "oz":
        return `${(grams / GRAMS_PER.oz).toFixed(2)} oz`;
      default:
        return `${num(grams, 1)} g`;
    }
  }

  _updateLive() {
    this._syncBrewChartState();
    const root = this.shadowRoot;
    root.querySelectorAll("[data-live]").forEach((el) => {
      el.textContent = this._fmt(el.dataset.live);
      // The brewer temperature is the knob setpoint the machine pushes
      // (literal °C), so its 39/96 °C ends are RT/BP just like the slider —
      // compared in °C even when HA shows the entity in °F.
      if (el.dataset.liveFmt === "temp") {
        const st = this._st(el.dataset.live);
        const c = toCelsius(st?.state, st?.attributes.unit_of_measurement);
        if (Number.isFinite(c) && (c <= 39.5 || c >= 95.5)) el.textContent = c <= 39.5 ? "RT" : "BP";
      }
      if (el.dataset.liveFmt === "weight" || el.dataset.liveFmt === "weight-brew") {
        const w = this._weightLabel(el.dataset.liveFmt === "weight-brew");
        if (w) el.textContent = w;
      }
    });
    const ring = root.querySelector("[data-live-ring]");
    if (ring) {
      const target = Number(ring.closest(".ring").dataset.target) || 0;
      let frac = 0;
      if (RING_PROGRESS_STATES.has(this._state)) {
        const poured = this._eid("sensor.water_poured") ? this._waterPouredMl() : null;
        const progress = poured != null ? poured : this._scaleWeightGrams();
        frac = target > 0 && progress != null ? Math.max(0, Math.min(1, progress / target)) : 0;
      }
      ring.setAttribute("stroke-dashoffset", String(339.3 * (1 - frac)));
    }
    this._updateBrewChart();
  }
}

// Palette taken from the official app's own colour resources (near-black
// surfaces, gold accent, pastel-blue start button); the light variant
// keeps the same accents on warm greys.
const STYLE = `
  :host {
    --xb-bg: #f3f2f0;
    --xb-card: #ffffff;
    --xb-card-2: #f0eeea;
    --xb-text: #18191b;
    --xb-muted: #7a838e;
    --xb-line: #e3e3e3;
    --xb-gold: #a8894a;
    --xb-go: #b3c7e0;
    --xb-go-text: #18191b;
    --xb-tea: #5b8c56;
    --xb-danger: #c4573f;
    --xb-ok: #2e9e62;
    --xb-shadow: 0 1px 2px rgba(24,25,27,.05), 0 8px 24px rgba(24,25,27,.06);
    --xb-hero: radial-gradient(120% 90% at 50% 0%, #2b2d31 0%, #18191b 60%, #101010 100%);
    --xb-radius: 22px;
    --xb-serif: "Iowan Old Style", "New York", ui-serif, "Palatino Linotype", Palatino, Georgia, serif;
    --xb-nav-h: 0px;
    display: block; min-height: 100vh; background: var(--xb-bg); color: var(--xb-text);
    font-family: var(--paper-font-body1_-_font-family, -apple-system, system-ui, "Segoe UI", Roboto, sans-serif);
    -webkit-font-smoothing: antialiased;
  }
  :host([dark]) {
    --xb-bg: #101112;
    --xb-card: #1b1c1f;
    --xb-card-2: #232426;
    --xb-text: #ededee;
    --xb-muted: #8b939d;
    --xb-line: #2e3135;
    --xb-gold: #c5af77;
    --xb-tea: #8fbf8a;
    --xb-danger: #e2745b;
    --xb-ok: #89e2ad;
    --xb-shadow: none;
  }
  * { box-sizing: border-box; }
  button { font: inherit; color: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  button:disabled { opacity: .38; cursor: default; }
  select, input { font: inherit; color: var(--xb-text); background: var(--xb-card-2);
    border: 1px solid transparent; border-radius: 12px; padding: 9px 12px; min-width: 0; }
  select:focus, input:focus { outline: none; border-color: var(--xb-gold); }
  select:disabled { opacity: .6; }
  input[type=range] { width: 100%; padding: 0; border: 0; background: none; accent-color: var(--xb-gold); height: 28px; }
  svg { width: 16px; height: 16px; flex: none; }
  .dots { opacity: .95; }

  /* ---- header + navigation */
  .toolbar { display: flex; align-items: center; gap: 10px; height: var(--header-height, 56px);
    padding: 0 16px 0 8px; background: color-mix(in srgb, var(--xb-bg) 88%, transparent);
    backdrop-filter: saturate(1.4) blur(14px); -webkit-backdrop-filter: saturate(1.4) blur(14px);
    border-bottom: 1px solid var(--xb-line); position: sticky; top: 0; z-index: 3; }
  .logo { height: 20px; width: auto; display: block; }
  .logo.dark { display: none; height: 32px; margin: 0 -6px; }
  :host([dark]) .logo.light { display: none; }
  :host([dark]) .logo.dark { display: block; }
  .title { font-size: 14px; color: var(--xb-muted); padding-left: 10px; border-left: 1px solid var(--xb-line);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .machine-switch { position: relative; min-width: 0; }
  .machine-button { display: inline-flex; align-items: center; gap: 6px; max-width: 100%; font: inherit;
    font-size: 14px; color: var(--xb-text); background: var(--xb-card); border: 1px solid var(--xb-line);
    border-radius: 999px; padding: 5px 12px; cursor: pointer; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }
  .machine-button .caret { width: 14px; height: 14px; flex: none; color: var(--xb-muted); }
  .machine-list { position: absolute; top: calc(100% + 6px); left: 0; min-width: 100%; z-index: 5;
    display: flex; flex-direction: column; padding: 4px; background: var(--xb-card);
    border: 1px solid var(--xb-line); border-radius: 12px; box-shadow: 0 8px 24px rgb(0 0 0 / 18%); }
  .machine-option { font: inherit; font-size: 14px; text-align: left; white-space: nowrap; color: var(--xb-text);
    background: none; border: 0; border-radius: 8px; padding: 8px 12px; cursor: pointer; }
  .machine-option:hover { background: color-mix(in srgb, var(--xb-text) 8%, transparent); }
  .machine-option.current { font-weight: 600; color: var(--xb-gold); }
  .spacer { flex: 1; }
  .chip { display: inline-flex; align-items: center; gap: 7px; border: 1px solid var(--xb-line);
    border-radius: 999px; padding: 5px 12px; background: var(--xb-card); font-size: 13px; white-space: nowrap; }
  .chip .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--xb-muted); }
  .chip.on .dot { background: var(--xb-ok); box-shadow: 0 0 0 3px color-mix(in srgb, var(--xb-ok) 25%, transparent); }
  .nav { display: flex; gap: 4px; justify-content: center; padding: 12px 16px; position: sticky; top: var(--header-height, 56px); z-index: 2;
    background: color-mix(in srgb, var(--xb-bg) 88%, transparent);
    backdrop-filter: saturate(1.4) blur(14px); -webkit-backdrop-filter: saturate(1.4) blur(14px); }
  .nav-item { display: inline-flex; align-items: center; gap: 8px; border: 0; background: transparent;
    padding: 9px 16px; border-radius: 999px; color: var(--xb-muted); font-size: 14px; font-weight: 500; }
  .nav-item svg { width: 14px; height: 14px; }
  .nav-item.active { background: var(--xb-text); color: var(--xb-bg); }
  .content { max-width: 1180px; margin: 0 auto; padding: 8px 24px 40px; display: flex; flex-direction: column; gap: 16px;
    padding-bottom: calc(40px + var(--xb-nav-h)); }

  /* ---- type + small parts */
  h1 { font-family: var(--xb-serif); font-size: 30px; font-weight: 500; line-height: 1.15; margin: 4px 0 0; letter-spacing: -.01em; }
  h2 { font-size: 13px; font-weight: 600; margin: 0; letter-spacing: .08em; text-transform: uppercase; color: var(--xb-muted); }
  h2.with-icon { display: flex; align-items: center; gap: 10px; }
  h2.with-icon svg { width: 20px; height: 20px; color: var(--xb-gold); }
  .label { font-size: 11px; color: var(--xb-muted); text-transform: uppercase; letter-spacing: .1em; }
  .muted { color: var(--xb-muted); }
  .small { font-size: 13px; }
  .empty { text-align: center; color: var(--xb-muted); padding: 56px 0; }
  .alert { background: color-mix(in srgb, var(--xb-danger) 14%, transparent); color: var(--xb-danger);
    border-radius: 14px; padding: 12px 16px; font-weight: 500; }
  .hint { background: color-mix(in srgb, var(--xb-gold) 14%, transparent); border-radius: 14px; padding: 12px 16px; font-size: 14px; line-height: 1.45; }
  .hint.on-dark { background: rgba(197,175,119,.14); color: #e3d9bf; text-align: center; }
  .maint-guide { padding: 4px 0 12px; font-size: 14px; line-height: 1.5; }
  .maint-guide ol { margin: 0 0 8px; padding-left: 22px; }
  .maint-guide li + li { margin-top: 4px; }
  .warn { color: var(--xb-danger); font-size: 13px; margin-top: 4px; }
  .card { background: var(--xb-card); border-radius: var(--xb-radius); padding: 20px;
    box-shadow: var(--xb-shadow); display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .cols { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); align-items: start; }

  /* ---- brew (home) */
  .brew-grid { display: grid; gap: 16px; grid-template-columns: minmax(0, 1fr); align-items: start; }
  .hero { background: var(--xb-hero); color: #f2f2f2; border-radius: 28px; padding: 28px 22px 22px;
    display: flex; flex-direction: column; align-items: center; gap: 20px; position: relative; overflow: hidden; }
  .hero::before { content: ""; position: absolute; inset: 0; pointer-events: none; opacity: .35;
    background-image: radial-gradient(rgba(255,255,255,.18) 1px, transparent 1.4px); background-size: 14px 14px;
    mask-image: radial-gradient(70% 60% at 50% 30%, #000, transparent); -webkit-mask-image: radial-gradient(70% 60% at 50% 30%, #000, transparent); }
  .ring { position: relative; width: min(280px, 72vw); aspect-ratio: 1; }
  .machine { position: relative; display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center; }
  .machine::before { content: ""; position: absolute; top: 6%; left: 50%; width: 78%; aspect-ratio: 1; transform: translateX(-50%);
    border-radius: 50%; background: radial-gradient(circle, rgba(197,175,119,.16), transparent 68%); pointer-events: none; }
  .machine-img { position: relative; width: min(300px, 70vw); aspect-ratio: 1; object-fit: contain;
    filter: drop-shadow(0 28px 36px rgba(0,0,0,.55)); }
  .device-card { overflow: hidden; }
  .device-stage { margin: -20px -20px 0; height: 220px; display: flex; align-items: center; justify-content: center;
    background: var(--xb-hero); overflow: hidden; }
  .device-img { height: 200px; width: 200px; object-fit: contain; filter: drop-shadow(0 18px 24px rgba(0,0,0,.5)); }
  .machine-img.cut, .device-img.cut { mask-image: linear-gradient(#000 55%, transparent);
    -webkit-mask-image: linear-gradient(#000 55%, transparent); }
  .ring svg { width: 100%; height: 100%; transform: rotate(-90deg); }
  .ring circle { fill: none; stroke-width: 3; }
  .ring .track { stroke: rgba(255,255,255,.1); }
  .ring .bar { stroke: #c5af77; stroke-linecap: round; transition: stroke-dashoffset .5s ease;
    filter: drop-shadow(0 0 6px rgba(197,175,119,.45)); }
  .card .ring { width: min(200px, 56vw); margin: 0 auto 8px; }
  .card .ring .track { stroke: var(--xb-line); }
  .card .ring .big { font-size: 34px; }
  .ring-center { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; text-align: center; }
  .big { font-family: var(--xb-serif); font-size: 54px; font-weight: 400; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
  .card .big { font-size: 46px; }
  .big.center { text-align: center; }
  .sub { font-size: 15px; }
  .dim { color: rgba(255,255,255,.55); }
  .card .dim, .detail .dim { color: var(--xb-muted); }
  .stages { list-style: none; margin: 0; padding: 0; display: flex; gap: 6px; width: 100%; max-width: 380px; justify-content: space-between; }
  .stages li { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 6px; font-size: 11px;
    letter-spacing: .06em; text-transform: uppercase; color: rgba(255,255,255,.35); }
  .stages li svg { width: 30px; height: 30px; }
  .stages li.done { color: rgba(197,175,119,.6); }
  .stages li.active { color: #c5af77; }
  .stages li.active svg { animation: pulse 1.6s ease-in-out infinite; }
  @keyframes pulse { 50% { opacity: .45; } }
  .stats { display: flex; gap: 16px 32px; justify-content: center; flex-wrap: wrap; }
  .brew-chart { width: 100%; max-width: 420px; background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.08);
    border-radius: 16px; padding: 10px 12px 8px; box-sizing: border-box; }
  .brew-chart-head { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; margin-bottom: 6px; font-size: 11px; }
  .brew-legend { display: flex; gap: 10px; margin-left: auto; color: rgba(255,255,255,.65); }
  .brew-legend span { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
  .brew-legend i { width: 8px; height: 2px; border-radius: 2px; display: inline-block; }
  .leg-water i { background: #6ea8fe; }
  .leg-yield i { background: #c5af77; }
  .leg-flow i { background: #5ad2a0; }
  .leg-target i { background: transparent; border-top: 2px dashed rgba(255,255,255,.55); height: 0; }
  .brew-time { color: rgba(255,255,255,.55); font-variant-numeric: tabular-nums; white-space: nowrap; }
  .brew-chart-plot { position: relative; }
  .chart-ymax { position: absolute; top: 0; left: 2px; font-size: 10px; line-height: 1;
    color: rgba(255,255,255,.45); font-variant-numeric: tabular-nums; pointer-events: none; }
  .chart-fmax { position: absolute; top: 0; right: 2px; font-size: 10px; line-height: 1;
    color: rgba(90,210,160,.72); font-variant-numeric: tabular-nums; pointer-events: none; }
  .chart-target-lbl { position: absolute; right: 2px; transform: translateY(-100%); margin-top: -2px;
    font-size: 9.5px; line-height: 1; color: rgba(255,255,255,.58);
    font-variant-numeric: tabular-nums; pointer-events: none; white-space: nowrap; }
  .chart-target-lbl.below { transform: translateY(2px); margin-top: 0; }
  .brew-chart svg { width: 100%; height: 96px; display: block; overflow: visible; }
  .brew-chart .grid { stroke: rgba(255,255,255,.08); stroke-width: 1; vector-effect: non-scaling-stroke; }
  .brew-chart .line-target { stroke: rgba(255,255,255,.38); stroke-width: 1; stroke-dasharray: 4 3; vector-effect: non-scaling-stroke; }
  .brew-chart .marker-line { stroke: rgba(197,175,119,.42); stroke-width: 1; stroke-dasharray: 2 3; vector-effect: non-scaling-stroke; }
  .brew-chart polyline { fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
  .line-flow { stroke: #5ad2a0; stroke-width: 1.5; opacity: .78; }
  .line-water { stroke: #6ea8fe; }
  .line-yield { stroke: #c5af77; }
  .chart-marker-labels { position: relative; height: 14px; margin-top: -2px; pointer-events: none; }
  .chart-marker-lbl { position: absolute; top: 0; transform: translateX(-50%); font-size: 9.5px; line-height: 14px;
    color: rgba(197,175,119,.85); white-space: nowrap; font-variant-numeric: tabular-nums; }
  .stats > div { display: flex; flex-direction: column; align-items: center; gap: 4px; }
  .hero .label { color: rgba(255,255,255,.45); }
  .stat { font-size: 20px; font-variant-numeric: tabular-nums; }
  .stats.inline { justify-content: flex-start; }
  .hero .actions { width: 100%; max-width: 420px; }
  .mode-controls { width: 100%; max-width: 420px; display: flex; flex-direction: column; gap: 14px; }
  .hero .field { color: rgba(255,255,255,.55); }
  .hero .field b { color: #f2f2f2; }
  .hero .segmented { background: rgba(255,255,255,.06); border-color: rgba(255,255,255,.12); }
  .hero .segmented button { color: rgba(255,255,255,.6); }
  .hero .segmented button.active { background: #f2f2f2; color: #1a1a1a; }
  .card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  .card-head select { flex: 1; max-width: 65%; }
  .recipe-panel { padding-top: 0; overflow: hidden; }
  .recipe-panel .art-banner { margin: 0 -20px; }
  .recipe-panel > .card-head:first-child { margin-top: 20px; }

  /* ---- metrics + pour timeline */
  .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(76px, 1fr)); gap: 8px; }
  .metric { text-align: center; padding: 12px 4px 10px; border-radius: 16px; background: var(--xb-card-2); }
  .metric .value { font-family: var(--xb-serif); font-size: 24px; font-variant-numeric: tabular-nums; }
  .metric small { font-family: -apple-system, system-ui, sans-serif; font-size: 11px; margin-left: 2px; color: var(--xb-muted); }
  .metric .label { margin-top: 2px; }
  .timeline { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; }
  .timeline li { display: flex; gap: 14px; position: relative; padding-bottom: 16px; }
  .timeline li:not(:last-child)::before { content: ""; position: absolute; left: 13px; top: 30px; bottom: 2px;
    border-left: 2px dotted var(--xb-line); }
  .timeline.compact li { padding-bottom: 10px; }
  .step { flex: none; width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center;
    background: var(--xb-card-2); color: var(--xb-gold); font-size: 13px; font-weight: 700; border: 1px solid var(--xb-line); }
  .bypass .step { color: var(--xb-muted); }
  .pour-main { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .pour-vol { font-weight: 600; font-variant-numeric: tabular-nums; }
  .pour-meta { display: flex; flex-wrap: wrap; gap: 4px 12px; color: var(--xb-muted); font-size: 13px; }
  .pat { display: inline-flex; align-items: center; gap: 4px; }

  /* ---- buttons */
  .actions { display: flex; gap: 10px; flex-wrap: wrap; }
  .actions.sticky { position: sticky; bottom: var(--xb-nav-h); padding: 12px 0; background: var(--xb-bg); z-index: 1; }
  .btn { flex: 1; min-width: 120px; border: 1px solid var(--xb-line); background: var(--xb-card);
    border-radius: 999px; padding: 13px 20px; font-weight: 600; display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    transition: transform .08s ease, filter .15s ease; }
  .btn:not(:disabled):active { transform: scale(.98); }
  .btn.primary { background: var(--xb-text); color: var(--xb-bg); border-color: var(--xb-text); }
  .btn.go { background: var(--xb-go); color: var(--xb-go-text); border-color: transparent; letter-spacing: .04em; }
  .btn.go:not(:disabled):hover { filter: brightness(1.05); }
  .btn.ghost { background: transparent; color: inherit; border-color: rgba(255,255,255,.18); }
  .btn.danger { color: var(--xb-danger); border-color: color-mix(in srgb, var(--xb-danger) 60%, transparent); background: transparent; }
  .btn.small { flex: none; min-width: 0; padding: 8px 15px; font-size: 13px; }
  .btn.dashed { border-style: dashed; background: transparent; }
  .link { align-self: flex-start; border: 0; background: none; color: var(--xb-muted); padding: 0; font-size: 15px; }
  .icon { border: 1px solid var(--xb-line); background: none; border-radius: 50%; width: 34px; height: 34px; }
  .icon.danger { color: var(--xb-danger); }

  /* ---- recipes */
  .recipes-bar { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  .search { flex: 1; min-width: 180px; border-radius: 999px; padding: 11px 18px; background: var(--xb-card); border-color: var(--xb-line); }
  .segmented { display: inline-flex; background: var(--xb-card); border: 1px solid var(--xb-line); border-radius: 999px; padding: 3px; }
  .segmented button { border: 0; background: none; border-radius: 999px; padding: 7px 15px; display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 500; color: var(--xb-muted); }
  .segmented button.active { background: var(--xb-text); color: var(--xb-bg); }
  .segmented.wide { display: flex; }
  .segmented.wide button { flex: 1; justify-content: center; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; }
  .recipe-card { text-align: left; border: 0; background: var(--xb-card); border-radius: var(--xb-radius);
    padding: 0; display: flex; flex-direction: column; overflow: hidden; box-shadow: var(--xb-shadow);
    outline: 2px solid transparent; outline-offset: -2px; transition: transform .15s ease, outline-color .15s ease; }
  button.recipe-card:hover { transform: translateY(-2px); }
  .recipe-card.selected { outline-color: var(--xb-gold); }
  .recipe-card.clickable { cursor: pointer; }
  .recipe-card.clickable:hover { transform: translateY(-2px); }
  .pour-name { color: var(--xb-gold); font-weight: 600; margin-right: 8px; }
  .intro { margin: 0; line-height: 1.6; color: var(--xb-muted); font-size: 14px; }
  a.btn { text-decoration: none; color: inherit; }
  .rc-body { padding: 14px 16px 16px; display: flex; flex-direction: column; gap: 8px; flex: 1; }
  .rc-name { font-family: var(--xb-serif); font-size: 19px; line-height: 1.2; overflow-wrap: anywhere; }
  .rc-specs { display: flex; flex-wrap: wrap; gap: 4px 12px; color: var(--xb-muted); font-size: 13px; font-variant-numeric: tabular-nums; }
  .rc-top { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .likes { margin-left: auto; font-size: 12px; color: var(--xb-muted); }
  .rc-tags { display: flex; flex-wrap: wrap; gap: 4px; }
  .rc-tags span { font-size: 11px; padding: 3px 9px; border-radius: 999px; background: var(--xb-card-2); color: var(--xb-muted); }
  .recipe-card .btn { align-self: flex-start; margin-top: auto; }
  .badge { display: inline-block; font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: .1em; padding: 4px 9px;
    border-radius: 999px; background: var(--xb-card-2); color: var(--xb-muted); }
  .badge.gold { background: color-mix(in srgb, var(--xb-gold) 18%, transparent); color: var(--xb-gold); }
  .badge.tea { background: color-mix(in srgb, var(--xb-tea) 18%, transparent); color: var(--xb-tea); }
  .badge.warn-badge { background: color-mix(in srgb, var(--xb-danger) 16%, transparent); color: var(--xb-danger); }

  /* card art: generated tile or hub photo */
  .art, .art-banner, .art-hero { position: relative; overflow: hidden; color: rgba(255,255,255,.9);
    background:
      radial-gradient(90% 120% at 85% 10%, hsl(var(--h, 30) 45% 38% / .9), transparent 60%),
      linear-gradient(160deg, hsl(var(--h, 30) 30% 20%), hsl(var(--h, 30) 20% 8%)); }
  .art { aspect-ratio: 16 / 10; }
  .art-banner { height: 120px; }
  .art-hero { height: 180px; border-radius: 18px; }
  .art .dots, .art-banner .dots, .art-hero .dots { position: absolute; right: 6%; top: 50%; transform: translateY(-50%);
    height: 74%; width: auto; opacity: .22; }
  .art-figure { position: absolute; left: 16px; bottom: 12px; font-family: var(--xb-serif); font-size: 30px; letter-spacing: -.01em; }
  .art-figure small { font-family: -apple-system, system-ui, sans-serif; font-size: 12px; margin-left: 3px; opacity: .7; }
  .photo { background-size: cover; background-position: center; background-color: #18191b; }
  /* Pods: tinted with the pod's own colour, like the app's pod screen. */
  .pod-art { background-color: var(--pod, #18191b); }
  .pod-art:not(.photo) { background:
      radial-gradient(90% 120% at 85% 10%, color-mix(in srgb, var(--pod, #8a6a3a) 80%, white 10%), transparent 60%),
      linear-gradient(160deg, color-mix(in srgb, var(--pod, #3a2c1c) 70%, black), #101010); }
  .pod-card { background: linear-gradient(180deg, color-mix(in srgb, var(--xb-gold) 6%, var(--xb-card)), var(--xb-card)); }
  .pod-row { display: flex; align-items: center; gap: 12px; width: 100%; text-align: left;
    border: 1px solid var(--xb-line); background: var(--xb-card-2); border-radius: 16px; padding: 10px 12px; }
  .pod-thumb { width: 44px; height: 44px; border-radius: 10px; object-fit: cover; flex: none; }
  .pod-row-text { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 0; }
  .pod-row-text b { font-family: var(--xb-serif); font-weight: 500; font-size: 17px; }
  .pod-arrow { color: var(--xb-muted); font-size: 18px; }
  .bean-sheet { display: flex; flex-direction: column; gap: 6px; padding: 4px 2px; }
  .bean-sheet p { margin: 0 0 4px; line-height: 1.5; color: var(--xb-muted); }
  .roast { display: inline-flex; gap: 5px; }
  .roast i { width: 9px; height: 13px; border-radius: 50%; background: var(--xb-line); display: inline-block; }
  .roast i.on { background: #8a5a2b; }
  .photo::after { content: ""; position: absolute; inset: 0; background: linear-gradient(180deg, transparent 55%, rgba(0,0,0,.35)); }

  .detail-grid { display: grid; gap: 16px; grid-template-columns: minmax(0, 1fr); align-items: start; }
  .detail-hero { display: flex; flex-direction: column; gap: 14px; }
  .detail-head { display: flex; flex-direction: column; gap: 6px; align-items: flex-start; }
  .kv, .row { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 4px 0; }
  .row-actions { display: flex; gap: 8px; flex: none; }
  .flow { display: flex; flex-direction: column; gap: 14px; max-width: 640px; }
  .flow .row-actions { justify-content: flex-end; }
  .flow-desc { color: var(--xb-muted); font-size: 14px; line-height: 1.45; white-space: pre-line; }
  .flow-menu { display: flex; flex-direction: column; gap: 8px; }
  .flow-error { color: var(--xb-danger); font-size: 13px; }
  .flow textarea { font: 13px/1.45 ui-monospace, SFMono-Regular, Menlo, monospace; color: var(--xb-text);
    background: var(--xb-card-2); border: 1px solid transparent; border-radius: 12px; padding: 10px 12px; resize: vertical; }
  .flow textarea:focus { outline: none; border-color: var(--xb-gold); }
  input.toggle { accent-color: var(--xb-gold); width: 20px; height: 20px; padding: 0; flex: none; }
  .kv span:first-child { color: var(--xb-muted); flex: none; white-space: nowrap; }
  .kv span:last-child { font-variant-numeric: tabular-nums; text-align: right; overflow-wrap: anywhere; }
  .slot-row { display: flex; gap: 8px; flex-wrap: wrap; }

  /* ---- forms */
  .field { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--xb-muted); min-width: 0; letter-spacing: .02em; }
  .field b { color: var(--xb-text); font-weight: 600; margin-left: 6px; font-variant-numeric: tabular-nums; }
  .field input, .field select { color: var(--xb-text); font-size: 15px; }
  .field-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; }
  .input-unit { display: flex; align-items: center; gap: 6px; }
  .input-unit input { flex: 1; width: 100%; }
  .input-unit em { font-style: normal; color: var(--xb-muted); font-size: 12px; }
  .summary { font-size: 14px; }
  .pour-head { display: flex; align-items: center; gap: 6px; }
  .field-hint { font-size: 11px; color: var(--xb-muted); font-variant-numeric: tabular-nums; }
  .pour-clock { font-size: 12px; color: var(--xb-muted); font-variant-numeric: tabular-nums; margin-left: 4px; }
  .pour-hint { font-size: 12px; color: var(--xb-muted); font-variant-numeric: tabular-nums; margin-top: -6px; }

  /* ---- settings */
  .slot { display: flex; gap: 14px; align-items: flex-start; padding: 6px 0; }
  .slot-letter { flex: none; width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center;
    background: #18191b; color: #c5af77; font-family: var(--xb-serif); font-size: 20px; }
  .slot-body { flex: 1; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .slot-name { font-weight: 600; }
  .slot-write { display: flex; gap: 8px; }
  .slot-write select, .slot-write input { flex: 1; }
  .adv-row { display: flex; gap: 12px; align-items: flex-end; }
  .adv-row .field { flex: 1; }

  /* ---- wide screens: two-column brew and recipe detail */
  @media (min-width: 900px) {
    .brew-grid { grid-template-columns: minmax(360px, 5fr) minmax(0, 6fr); }
    .hero { position: sticky; top: calc(var(--header-height, 56px) + 64px); }
    .detail-grid { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  }

  /* ---- phones: app-style bottom tab bar */
  @media (max-width: 720px) {
    :host { --xb-nav-h: calc(64px + env(safe-area-inset-bottom, 0px)); }
    .nav { position: fixed; top: auto; bottom: 0; left: 0; right: 0; padding: 6px 8px env(safe-area-inset-bottom, 0px);
      height: var(--xb-nav-h); gap: 0; background: color-mix(in srgb, var(--xb-card) 92%, transparent);
      backdrop-filter: saturate(1.4) blur(16px); -webkit-backdrop-filter: saturate(1.4) blur(16px);
      border-top: 1px solid var(--xb-line); z-index: 4; }
    .nav-item { flex: 1; flex-direction: column; gap: 4px; padding: 6px 0; font-size: 11px; border-radius: 12px; }
    .nav-item svg { width: 20px; height: 20px; }
    .nav-item.active { background: none; color: var(--xb-text); }
    .nav-item.active svg { color: var(--xb-gold); }
    .content { padding: 14px 14px; padding-bottom: calc(24px + var(--xb-nav-h)); gap: 14px; }
    .card { padding: 16px; }
    .recipe-panel .art-banner { margin: 0 -16px; }
    .device-stage { margin: -16px -16px 0; height: 190px; }
    .device-img { height: 172px; width: 172px; }
    .recipe-panel > .card-head:first-child { margin-top: 16px; }
    .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
    .rc-body { padding: 10px 12px 12px; }
    .rc-name { font-size: 16px; }
    .art-figure { font-size: 22px; left: 12px; bottom: 8px; }
    .cols { grid-template-columns: minmax(0, 1fr); }
    .btn { min-width: 0; flex-basis: 40%; }
    .actions > .btn.go:first-child { flex-basis: 100%; }
    .card-head select { max-width: 100%; }
    .title { display: none; }
    .big { font-size: 48px; }
    h1 { font-size: 26px; }
  }
`;

customElements.define("xbloom-panel", XBloomPanel);
