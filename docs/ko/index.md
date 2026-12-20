# xBloom Coffee Machine — Home Assistant 통합

> Home Assistant **2027.1**(dev nightly `2027.1.0.dev202612200214` 이상)이 필요합니다.

> 이 페이지는 [`en/index.md`](../en/index.md)의 번역본입니다. 영문판이 source of truth이며, 한글본은 뒤늦게 동기화될 수 있습니다.

Home Assistant에서 xBloom 커피머신을 제어합니다.

- **xBloom Studio** — 로컬 블루투스, 클라우드 불필요.
- **xBloom Original**(**실험적, 상태 보고 전용**, [`original.md`](./original.md) 참고) — 공식 앱과 같은 방식으로 xBloom 클라우드에서 기기 상태를 읽으며, 로컬 API는 없습니다. 조작 기능은 Original 사용자가 실제 기기에서 확인한 뒤 릴리스에 들어갑니다.

Studio에서는 추출, 분쇄, 저장된 레시피 실행, Assist(LLM) 노출을 모두 클라우드 없이 할 수 있습니다.

두 개의 리버스 엔지니어링된 BLE upstream이 밝혀낸 프로토콜 작업 위에서 구축. BLE 클라이언트 자체는 어느 upstream도 import·복사하지 않는 클린룸 네이티브 구현이며([ADR-001](../../adr/001-clean-room-reimplementation-of-xbloom-ble.md) 참고), 이 upstream들은 예전에 저장소에 벤더링된 레퍼런스 사본이었으나 이후 제거되어 이제는 링크로만 크레딧을 표기함:

- [`fhenwood/PyBloom`](https://github.com/fhenwood/PyBloom) (MIT).
- [`brAzzi64/xbloom-ble`](https://github.com/brAzzi64/xbloom-ble) (MIT).

이 통합을 가능하게 한 프로토콜 작업에 Frederic, PyBloom 기여자들, Bruno Azzinnari에게 큰 감사를.

## 기능

- **로컬 레시피가 source of truth** — 모든 레시피는 HA 안에서 고유한 로컬 `uid`를 갖고, Recipe 드롭다운이 보여주고 추출하는 대상도 바로 이것입니다. 설치 시 1회 시드됩니다(계정이 연결돼 있으면 클라우드 계정 레시피, 아니면 xBloom 공식 공개 레시피). 이후로는 백그라운드 동기화가 없습니다 — HA UI, 레시피 서비스, `configuration.yaml`로 직접 관리하세요.
- **교차 식별자 지정** — 레시피를 다루는 모든 서비스/도구는 `recipe` 필드 하나로 로컬 uid, 클라우드 table id, 공유 URL/id, 또는 정확한 이름을 받습니다.
- **xBloom 패널** — 공식 앱과 비슷하게 구성한 내장 관리 페이지(설정 → 기기 및 서비스 → xBloom → 기기 항목의 ⚙. 커피 메이커 아이콘의 사이드바 항목은 패널 **설정** 탭에서 켤 수 있으며 기본값은 꺼짐): **브루**(실시간 무게 링, 물 온도, 유속, 선택한 레시피와 추출 타임라인, 불러오기/시작/일시정지/취소), **레시피**(커피/차 검색 라이브러리, 레시피 상세, 원두량/비율/분쇄 굵기/RPM/바이패스와 각 추출 단계를 고치는 편집기, 복제/삭제, Easy 슬롯에 쓰기. **클라우드** 하위 탭에서는 xBloom 공개 레시피 허브를 검색어·커피/차·공식/커뮤니티·정렬로 찾아 더 보기로 넘겨 보고, 결과나 공유 링크/레시피 ID를 내 레시피로 가져올 수 있음. 레시피는 Home Assistant에 그 기기용으로 저장되고 xBloom 기기 자체에는 저장되지 않으며, 계정이 필요 없음), **수동**(그라인더·추출·저울 제어), **설정**(연결, PRO/Easy 모드, Easy 슬롯, 추출 반경/진동 진폭/밝기, 그라인더 캘리브레이션, 기기 정보. 관리자에게는 사이드바 스위치와 통합 구성요소 옵션 흐름인 **기기 옵션**도 표시). 모든 사용자에게 표시되며, 다른 기능과 같은 엔티티와 서비스를 사용합니다.
- **수동 제어** — 커스텀 온도/용량/유속/추출 패턴으로 추출, 커스텀 굵기/RPM으로 분쇄, 저울 **영점(tare)**, 트레이 진동.
- **분쇄/추출/레시피 실행 2단계 버튼** — 처음 누르면 기계에 해당 동작을 예약만 하고(그라인더/추출 모드 진입, 또는 선택된 레시피 큐잉) 실제로 시작하지 않아 컵/드리퍼를 준비할 시간을 줌 — 같은 버튼을 한 번 더 누르면 실제 시작 명령이 전송됨. 대기 중에는 `sensor.xbloom_state`가 `standalone_grind`/`standalone_pour`(텔레메트리 기반 — 머신 노브로 해당 페이지를 열어도 같은 상태가 표시되며, 저울 페이지는 `standalone_scale`) 또는 `armed_recipe`로 표시되고, 취소 버튼으로 예약만 되고 확정되지 않은 동작을 되돌릴 수 있음. 추출 예약 시 온도/패턴 엔티티 값이 머신 화면에 반영되고, 열린 페이지에서의 노브 조작은 실시간으로 엔티티에 미러링됨. `execute_recipe`/`execute_tea_recipe` 서비스는 여전히 한 번의 호출로 추출되며, `xbloom__grind`/`xbloom__pour`/`xbloom__execute_recipe` LLM 도구는 같은 2단계 흐름(예약 → 확인 요청 → 확정)을 사용함. `confirmed=true` 호출은 예약이 살아 있는 동작만 시작하고, 그렇지 않으면 다시 예약하고 다시 확인을 요청하므로 기기에 예약되지 않은 동작은 시작되지 않음.
- **브루별 오버라이드** — 레시피를 수정하지 않고 그라인드/RPM/도즈/비율/컵 타입/바이패스를 조정해 브루(dose/ratio 오버라이드는 pour 볼륨을 비례 재계산). 레시피를 선택하면 Grind Size / RPM 슬라이더도 그 값으로 동기화됩니다.
- **차 레시피** (`cup_type: tea`) — 각 우려내기를 pour 하나로 표현, `pausing`이 곧 소크(우림) 초. 펌웨어가 추출 → 소크 → 사이펀 배수를 내부적으로 처리. 사이펀 메커니즘은 [`brewing-notes.md`](./brewing-notes.md) 참고.
- **선택된 레시피 조회** — recipe select 엔티티의 `recipe` 속성에 pours / bypass / 온도 등 전체 파라미터가 노출됨. 개발자 도구 → 상태 → `select.xbloom_recipe`, 또는 템플릿에서 `{{ state_attr('select.xbloom_recipe', 'recipe').pours }}`.
- **Easy Mode 슬롯 쓰기** — 슬롯 버튼 또는 `write_recipe_to_easy_slot` 서비스(로컬에 없는 공유 URL은 자동 가져오기)로 어떤 레시피든 온보드 슬롯 A/B/C에 기록. 읽기 전용 센서 엔티티가 각 슬롯에 저장된 내용을 보여줌.
- **클라우드는 가져오기/내보내기 경계** — 공유된 레시피를 가져오거나(`cloud_import_recipe`, 계정 불필요), 로컬 레시피를 내보내 공유 링크를 받거나(`cloud_export_recipe`), xBloom 공개 커뮤니티 허브를 검색(`cloud_search_collective_recipes`). 계정은 선택 사항이며 내보내기에만 필요합니다. 아래 [레시피 서비스](#레시피-서비스) 참고.
- **실시간 텔레메트리** — 브루어 온도, 저울 무게, 수위 상태, 현재 추출 단계.
- **이벤트 엔티티** — 에러(물 부족, 원두 없음, 비정상 dose/기어)와 알림(분쇄/추출/pour/bloom/일시정지/완료/차 침지).
- **LLM API** — 상태, 레시피 CRUD, 추출, 슬롯 쓰기, 가져오기/내보내기, 허브 검색을 음성/채팅 에이전트에 노출 — 옵트인 방식의 xBloom LLM API 경유([Assist / LLM 도구](#assist--llm-도구) 참고), 안전 확인 포함(원두, 드리퍼, 필터, 저울 위 컵, 삭제).
- **한국어·영어** UI 번역.

## xBloom Studio(Alshekhi/xbloom-studio)와의 차이

[`Alshekhi/xbloom-studio`](https://github.com/Alshekhi/xbloom-studio)는 같은 기기를 같은 로컬 블루투스 프로토콜로 제어하는 또 다른 통합이며, 이쪽도 HACS 기본 스토어에 등록돼 있습니다. 버전 3부터 이 통합은 `custom_components/xb`(도메인 `xb`)에, xbloom-studio는 `custom_components/xbloom`에 설치되므로 둘 다 설치할 수는 있습니다. 하지만 기기는 블루투스 연결을 한 번에 하나만 받으므로 **한 기기는 둘 중 하나에서만 설정하세요**. 용도에 맞는 쪽을 고르세요:

| | 이 통합 (ha-xbloom) | xbloom-studio |
|---|---|---|
| 기기 | Studio, Original(실험적, 상태만) | Studio |
| 인터페이스 | 앱 스타일 내장 사이드바 패널(브루, 레시피, 클라우드 허브 검색, 수동, 설정) | 기본 카드로 만든 대시보드 YAML 제공 |
| 레시피 | 로컬 저장소가 source of truth, 클라우드는 가져오기/내보내기 경계 | 로컬 라이브러리, 또는 xBloom 계정에 다시 기록하는 클라우드 동기화 |
| BLE 클라이언트 | 이 저장소 안의 클린룸 구현, PyPI 의존성 없음 | [`xbloom-py`](https://pypi.org/project/xbloom-py/), 처음 설정할 때 PyPI에서 설치 |
| 분쇄/추출/레시피 실행 버튼 | 2단계(예약 → 확정)라 컵과 드리퍼를 먼저 준비할 수 있음 | 한 번 누르면 실행 |
| 언어 | 영어, 한국어 | 영어, 아랍어 |
| 그쪽에만 있음 | — | 펌웨어 업데이트, Coffee Lab(원두 봉지 추적, 맛 피드백), 음성 안내 블루프린트 |

이 통합에는 이 밖에도 다음이 있습니다: 기기에 꽂은 팟이나 레시피 카드를 레시피와 함께 기록하는 팟 라이브러리, 명령 ACK가 아니라 기기 상태로 확인하는 추출 시작 검증(물 부족·원두 없음으로 거부되면 알려 줌), 추출 반경·진동 진폭·화면 밝기·그라인더 캘리브레이션 제어, 그리고 Home Assistant 하나에서 여러 기기 사용.

이 비교는 2026년 11월 기준입니다. 상대 프로젝트의 최신 기능은 그쪽 README를 확인하세요.

## 2.x에서 업그레이드

버전 3에서 통합 구성요소의 도메인이 `xbloom`에서 `xb`로 바뀌었습니다(기존 도메인이 HACS 스토어의 xbloom-studio와 겹쳤음). HACS는 도메인이 바뀐 업데이트를 설치하지 못하므로 새로 설치해야 합니다:

1. 직접 만든 레시피가 있다면 먼저 백업하세요(`cloud_export_recipe`로 내보내거나 레시피 편집기에서 옮겨 적기). 이전 버전을 제거하면 설정도 함께 삭제됩니다.
2. HACS → xBloom Coffee Machine → ⋮ → **제거**(설정과 파일을 함께 삭제).
3. HACS에서 xBloom Coffee Machine을 다시 다운로드하고 Home Assistant를 재시작합니다. 이 저장소를 사용자 지정 저장소로 추가했었다면 이제 기본 스토어에 있으므로 지워도 됩니다.
4. 설정 → 기기 및 서비스 → **통합 구성요소 추가** → "xBloom"에서 기기를 다시 설정합니다.
5. 이전 설치를 가리키던 것을 고칩니다: 엔티티 ID가 새로 생기고(새 기기 이름 `xBloom Studio F64F` 등을 따름), `xbloom.*` 액션은 `xb.*`로, `configuration.yaml`의 `xbloom:` 블록은 `xb:`로 바꾸고, 대화 에이전트에서 xBloom LLM API를 다시 선택하세요.

## 설치 (HACS)

이 통합은 HACS 기본 스토어에 등록돼 있습니다.

1. HACS에서 **xBloom Coffee Machine** 검색.
2. 다운로드.
3. Home Assistant 재시작.
4. 설정 → 기기 및 서비스 → **통합 추가** → "xBloom" 검색.
5. 기기 선택:
   - **Studio**: 보통 블루투스 검색으로 자동으로 찾아집니다. 찾지 못하면 블루투스 MAC 주소를 입력하세요.
   - **Original**(실험적, 상태만): 기기를 등록한 xBloom 앱 계정으로 로그인합니다(공식 앱에서 먼저 기기를 설정해 두세요) — [original.md](original.md) 참고.

## 수동 설치

`custom_components/xb/`을 HA config의 `custom_components/`에 복사 후 재시작.

## 구성

초기 config flow가 MAC 주소 + 텔레메트리 주기 + idle 연결 해제 타임아웃(기본값 0은 블루투스 연결을 계속 유지)을 처리합니다. 그 외는 Options flow에서 (설정 → 기기 및 서비스 → xBloom → ⚙ → **설정** 탭 → **기기 옵션**).

### 레시피

설치 시 레시피 저장소가 **1회** 시드됩니다: 작은 번들 세트가 즉시 기록되고(드롭다운이 절대 비지 않도록), 이후 백그라운드 작업이 xBloom 클라우드 계정 레시피(계정이 연결돼 있으면) 또는 xBloom 공식 공개 레시피(없으면)를 가져옵니다 — 이미 있는 이름은 건너뜁니다. 가져오기가 실패하면(예: 첫 부팅 시 인터넷 없음) 다음 재시작 때 재시도합니다. 계정을 **나중에** 연결하면 그 시점에 계정 레시피가 한 번 더 시드됩니다. 그 이후로는 백그라운드 동기화가 없습니다 — 로컬 저장소는 온전히 사용자의 것입니다.

레시피는 `configuration.yaml`에도 정의할 수 있습니다 — 로컬 저장소보다 우선순위가 낮음(같은 이름의 저장소 레시피가 이김; UI에서 YAML 레시피를 삭제하면 숨겨짐):

```yaml
xb:
  recipes:
    - name: Morning V60
      cup_type: omni_dripper      # x_pod | omni_dripper | other | tea
      grind_size: 35
      dose_g: 18
      ratio: 13.9                 # 총 물량 = dose_g * ratio
      bypass_volume: 0            # 0이면 bypass 비활성
      bypass_temperature: 0
      pours:
        - volume_ml: 50
          temperature_c: 93
          flow_rate: 3.0
          pause_seconds: 30
          pattern: spiral         # center | circular | spiral
          vibration: after        # none | before | after | both
        - volume_ml: 200
          temperature_c: 92
          flow_rate: 3.0
          pause_seconds: 0
          pattern: spiral
    - name: Sencha
      cup_type: tea               # dose_g는 0이어야 하며, 차 레시피에서 ratio는 의미 없음
      grind_size: 0
      dose_g: 0
      pours:
        - volume_ml: 120
          temperature_c: 80
          pause_seconds: 60       # 다음 steep 전까지의 소크 시간
        - volume_ml: 120
          temperature_c: 80
          pause_seconds: 0
```

차 레시피는 각 pour가 한 번의 steep입니다. `pause_seconds`는 스팁당 pour가 사이펀 임계 이하로 유지되는 한(통합이 자동으로 이를 보장) 진짜 소크 시간(물이 브루어에 머금어짐)입니다. 사이펀 메커니즘 상세는 [`brewing-notes.md`](./brewing-notes.md) 참조.

### UI로 레시피 관리

설정 → 기기 및 서비스 → xBloom → ⚙ → **설정** 탭 → **기기 옵션** → **레시피 추가** / **레시피 수정** / **레시피 삭제**. 삭제는 로컬에만 적용되며 즉시 반영됩니다 — 클라우드 계정의 사본은 건드리지 않습니다. YAML 레시피도 Edit/Delete에 나타나며, 수정하면 로컬 오버라이드로 저장됩니다(YAML 파일 자체는 건드리지 않음). 삭제하면 tombstone 처리(같은 이름으로 다시 추가하면 복원).

### Assist / LLM 도구

LLM 도구는 **대화 에이전트별 옵트인**입니다: 에이전트 설정(설정 → 음성
비서 → *해당 어시스턴트* → 대화 에이전트 옵션)의 LLM API 선택에서
기기 이름과 같은 API(예: **"xBloom Studio 4CV030"**, **"xBloom Original 9XY123"**)를 켜세요. 도구는 순정 Assist API에
절대 끼어들지 않습니다 — xBloom API를 선택하지 않은 에이전트에는 도구가
전혀 보이지 않고, API가 처음 사용되기 전까지는 도구 코드가 로딩조차 되지
않습니다. 머신마다 API가 하나씩 등록되므로 여러 대라면 에이전트별로
선택하면 됩니다.

[MCP Server 통합](https://www.home-assistant.io/integrations/mcp_server/)을
설정하면 같은 도구가 MCP로도 제공됩니다 —
`/api/mcp/xbloom_coffee_<entry_id>` (관리자 액세스 토큰 필요).

### 브루별 오버라이드

저장된 레시피를 수정하지 않고 단일 브루에만 적용되는 조정으로 실행할 수 있습니다. **Recipe** select에서 레시피를 선택하면 **Grind Size** / **Grinder RPM** 슬라이더가 그 값으로 동기화되고, 브루 시점에 슬라이더가 들고 있는 값이 사용됩니다. 차·no-grind 레시피는 grind/RPM을 무시합니다.

모든 최상위 스칼라를 브루별로 오버라이드할 수 있습니다: `grind_size`, `rpm`, `dose_g`, `ratio`, `cup_type`, `bypass_volume`, `bypass_temperature`. `dose_g`/`ratio` 오버라이드는 pour 볼륨을 비례 재계산합니다(pours 합 + bypass = dose × ratio). bypass가 없는 레시피에도 추가할 수 있고, 차 레시피는 bypass도 grind도 없습니다.

```yaml
service: xb.execute_recipe
target:
  device_id: <your xbloom device>   # 머신이 하나뿐이면 생략 가능
data:
  recipe: Morning V60   # uid / 클라우드 id / 공유 URL / 이름 — 선택, 기본값은 현재 선택된 레시피
  grind_size: 42
  rpm: 90
  dose_g: 20            # 총 물량 = dose × ratio를 유지하도록 pour가 재계산됨
  bypass_volume: 50
  bypass_temperature: 92
```

Assist(LLM)에서는 `xbloom__get_recipe`가 레시피 전체 상세(grind, RPM, bypass, 각 pour의 볼륨/유속/패턴)를 반환하고, `xbloom__execute_recipe`는 같은 스칼라 오버라이드에 더해 pour별 `pour_overrides`(0-based `pour_index`로 지정하는 볼륨/유속/패턴)를 받아, 에이전트가 요청에 따라 개별 pour를 조정할 수 있습니다.

## 레시피 서비스

9개 서비스가 레시피 전체 표면을 커버합니다(개발자 도구 → 액션). 서비스가 `recipe`를 받는 곳이면 어디든 로컬 **uid**, **클라우드 table id**, **공유 URL/id**, 또는 정확한 **이름**을 받습니다 — `list_recipes`가 uid를 반환합니다.

| 서비스 | 기능 |
| --- | --- |
| `list_recipes` | 모든 로컬 레시피 목록(uid, source, 컵 타입, dose, grind, pour 수, 클라우드 id/공유 URL 유무), 이름으로 필터링 가능. |
| `create_recipe` | 인라인 `recipe_yaml`로 새 로컬 레시피 생성. `uid` 반환. 업로드 없음. |
| `edit_recipe` | 로컬 레시피의 필드 일부 변경; 생략한 필드는 유지. 로컬에 없는 공유 URL을 지정하면 먼저 복사본을 가져온 뒤 수정. |
| `delete_recipe` | 로컬 레시피 삭제 — 드롭다운에 즉시 반영. 클라우드 계정 사본은 **건드리지 않음**(클라우드 삭제는 공식 앱에서). |
| `execute_recipe` | 레시피 추출, 선택적 브루별 스칼라 오버라이드(위 참조). |
| `write_recipe_to_easy_slot` | 온보드 Easy Mode 슬롯 A/B/C에 레시피 저장. 로컬에 없는 공유 URL은 먼저 자동 가져오기. |
| `cloud_import_recipe` | `share-h5.xbloom.com` 링크, `collective.xbloom.com/recipe/{id}` 커뮤니티 허브 링크, 또는 share id로 레시피를 가져와 로컬에 저장(새 uid 부여). 계정 불필요. |
| `cloud_export_recipe` | 로컬 레시피를 **본인** xBloom 클라우드 계정에 올리고 클라우드 `id`, 공유 `link`, 레시피를 반환. 같은 레시피를 재-export하면 같은 클라우드 엔트리가 갱신됨(링크 유지). 계정 미설정 시 업로드 없이 레시피만 반환. |
| `cloud_search_collective_recipes` | xBloom의 **공개** 커뮤니티 레시피 허브(collective.xbloom.com) 검색 — 계정 불필요. 검색어, coffee/tea, official/user, 멀티 셀렉트 머신/컵 타입/원산지/품종/가공/로스팅/풍미 필터와 정렬. |

```yaml
service: xb.cloud_import_recipe
data:
  share_url: "https://share-h5.xbloom.com/?id=KmMzhYCe5itq%2FJcqOLhiag%3D%3D"
```

collective-search 필터 드롭다운은 허브 분류 코드의 스냅샷입니다. xBloom이 드롭다운이 모르는 새 분류를 추가했다면 숫자 코드를 직접 입력하세요(필드가 custom value를 받습니다) — 그리고 다음 릴리스의 스냅샷·번역에 반영할 수 있도록 [이슈](https://github.com/saya6k/ha-xbloom/issues)로 코드를 제보해 주세요.

**클라우드 계정(선택)** — `cloud_export_recipe`만 계정이 필요합니다. 초기 설정의 config flow "xBloom Cloud Account" 단계에서 xBloom 앱 이메일/비밀번호를 입력하거나, 나중에 설정 → 기기 및 서비스 → xBloom → ⚙ → **설정** 탭 → **기기 옵션** → **클라우드 계정**에서 추가/변경/삭제하세요. Apple로 로그인해서 xBloom 비밀번호가 없다면, xBloom 자체의 "비밀번호 찾기" 플로우(Apple이 릴레이하는 이메일 사용, 앱의 계정 설정에서 확인 가능)로 먼저 설정하세요.

Assist(LLM)에서는 같은 표면이 도구로 노출됩니다: `xbloom__list_recipes`, `xbloom__get_recipe`, `xbloom__create_recipe`, `xbloom__edit_recipe`, `xbloom__delete_recipe`(삭제 전 명시적 확인 요청), `xbloom__execute_recipe`, `xbloom__write_easy_slot`, `xbloom__import_cloud_recipe`, `xbloom__export_recipe`, `xbloom__search_collective_recipes`.

## 그라인드 사이즈 참고 (xBloom Studio 스케일, 0–80)

| 추출 방법 | 범위 |
| --- | --- |
| Turkish | 0–3 |
| Espresso | 0–18 |
| Moka Pot | 17–44 |
| Filter Coffee Machine | 12–66 |
| Aeropress | 13–71 |
| Siphon | 18–57 |
| V60 | 21–47 |
| Pour Over | 22–68 |
| Steep-and-release | 25–59 |
| Cupping | 26–61 |
| French Press | 47–80 |
| Cold Brew | 58–80 |
| Cold Drip | 59–80 |

## 팟과 레시피 카드

머신이 NFC 팟이나 레시피 카드를 읽으면 `event.notification`에서
`pod_detected`가 발생합니다. 머신 자체는 태그의 6자리 ID(`xid`, 예:
`KR0005`)만 알려 주고 레시피는 스스로 장전합니다. 그래서 통합이 이 ID를
xBloom 클라우드에서 조회해(계정 불필요) 찾은 정보를 덧붙입니다.

| 속성 | 의미 |
|---|---|
| `xid` | 태그 ID — 항상 포함 |
| `name`, `roaster`, `origin`, `process`, `varietal`, `flavor`, `image` | 원두 정보. 클라우드에서 비어 있거나 `N/A`인 필드는 생략 |
| `recipes` | 태그에 연결된 모든 레시피. 로컬 레시피와 같은 형태에 `share_url`이 추가됨 (팟은 1개, 3-pour 카드는 3개) |
| `default_recipe` | 공식 앱이 기본으로 선택하는 레시피 이름 |

이벤트는 조회를 최대 5초 기다립니다. 클라우드가 느리거나 연결되지 않으면
`xid`만 담아 발생합니다. 레시피 카드의 원두 필드는 자리 표시용 값입니다
(`name`은 "Recipe Card", `origin`에는 슬로건이 들어 있음).

## 문제 해결

머신 알람은 `event.error` 엔티티에 번역된 이벤트 타입으로 표시되며 원시
알람 코드가 속성으로 포함됩니다 — 공식 해결 가이드와의 전체 매핑은
[`troubleshooting.md`](./troubleshooting.md)를 참고하세요.

## 알려진 제한사항

- **xBloom Original은 실험적이며 상태 보고 전용, 클라우드 전용**: Original을 추가하면 기기가 아니라 xBloom 클라우드를 읽는 별도 config entry 유형이 생성됩니다. xBloom 앱 계정으로 로그인하면 통합이 thing shadow를 읽어 온라인/상태/경고/분쇄 중/추출 진행/팟/MCU 버전 센서를 제공합니다. 기기에는 아무것도 보내지 않습니다. 로그인/서명/엔드포인트 정보는 앱 2.2.5 디컴파일에서 얻었으며, 실기나 실제 계정으로 검증되지 않았습니다 — 설정/엔티티는 [`original.md`](./original.md), 디컴파일 기반 지도는 [`protocol-original-j20.md`](./protocol-original-j20.md) 참고.
- **일부 펌웨어의 MachineInfo**: 특정 펌웨어 리비전은 `RD_MachineInfo`를 아예 푸시하지 않아 Model / Serial / Firmware 센서가 `unknown`으로 남을 수 있음. 이런 펌웨어에서 수위 binary sensor는 이벤트 기반 감지로 fallback.
- **수동 컵 감지**: 저울은 전원 인가 시 존재하는 모든 무게를 자동 영점화하므로, 부팅 전에 놓인 컵은 0 g으로 읽힘 — 이 경우 LLM `xbloom__execute_recipe` 도구가 레시피를 예약할 때 반환하는 체크리스트에 컵 확인을 추가.
- **절전 중이거나 연결이 없을 때 무게는 unknown**: 절전 중인 머신은 저울이 비어 있어도 고정값 50 g을 보내므로, 무게 센서는 지어낸 값 대신 unknown을 표시함. 블루투스 연결이 없을 때(유휴 대기, 범위 밖)도 마찬가지. 실제 무게를 보려면 버튼을 누르거나 포드를 넣어 머신을 깨울 것.
- **레시피 물 출처**: 수동 pour 엔티티는 설정 → 기기 및 서비스 → xBloom → ⚙ → 설정 탭 → 기기 옵션 → 설정에서 지정한 급수 방식(물통 vs. 직수)을 따르지만, 레시피 실행은 그렇지 않음 — 펌웨어가 자체 추출 시퀀스를 내부적으로 제어.
- **차 소크 타이밍은 근사 보정값**: steep 사이 대기 시간은 레시피의 `pausing` 초에서 몇 번의 스톱워치 측정으로 도출한 계수로 스케일링됩니다 — 더 정밀한 타이밍이 필요하면 [`brewing-notes.md`](./brewing-notes.md) 참고.

## 개발

추출 시퀀스의 BLE 세부 사항, 펌웨어 거동, Tea Brewer 사이펀 동작은 [`brewing-notes.md`](./brewing-notes.md) 참조. 패킷 프레이밍과 명령 id 전체 레퍼런스는 [`protocol.md`](./protocol.md) 참조. xBloom **Original**의 Wi-Fi/클라우드 프로토콜을 디컴파일로 추출한(미검증) 지도는 [`protocol-original-j20.md`](./protocol-original-j20.md) 참조. BLE 클라이언트가 왜 벤더-패치 방식이 아닌 클린룸 네이티브 구현인지는 [ADR-001](../../adr/001-clean-room-reimplementation-of-xbloom-ble.md) 참고.

실제 Home Assistant 설치에 대해 통합을 테스트하기 위한 devcontainer가 제공됩니다. 베이스 이미지는 공식 HA **dev 나이틀리** Docker 이미지(`.devcontainer/devcontainer.json`에 `hacs.json` 플로어와 같은 버전으로 고정)라 HA core와 모든 런타임 의존성이 내장돼 있고, `scripts/setup`은 개발 도구만 설치합니다. VS Code에서 Dev Containers 확장으로 폴더를 열고 실행:

```bash
scripts/develop
```

컨테이너 내부에서 HA가 표준 포트 8123을 바인딩. 호스트 네트워크의 프로덕션 HA 인스턴스와 구분되도록 컨테이너 호스트명은 `ha-xbloom-dev`로 설정. VS Code가 8123을 호스트로 포워딩 (호스트에 이미 8123이 사용 중이면 자동으로 다른 포트 선택).

## 라이선스

[MIT](../../LICENSE). 이 통합의 프로토콜 작업이 참고한 두 리버스 엔지니어링 upstream — [`fhenwood/PyBloom`](https://github.com/fhenwood/PyBloom)과 [`brAzzi64/xbloom-ble`](https://github.com/brAzzi64/xbloom-ble), 둘 다 MIT — 은 예전에 저장소에 벤더링되어 있었으나 이후 제거되었으며([ADR-001](../../adr/001-clean-room-reimplementation-of-xbloom-ble.md) 참고), 이제는 벤더 사본이 아니라 링크로 크레딧을 표기함. upstream 코드는 이 저장소 자체의 MIT 라이선스 소스에 복사되지 않았음.
