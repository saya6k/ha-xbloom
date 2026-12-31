# xBloom 커피 머신 — Home Assistant 통합

> Home Assistant **2027.1.0b0** 이상이 필요합니다.

[![Built with Claude Code](https://img.shields.io/badge/Built%20with%20Claude%20Code-D97757?style=for-the-badge&logo=claude&logoColor=white)](https://claude.ai/code)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-41BDF5?style=for-the-badge&logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![HACS](https://img.shields.io/badge/HACS-Default-41BDF5?style=for-the-badge&logo=homeassistantcommunitystore&logoColor=white)](https://hacs.xyz/)
[![Bluetooth](https://img.shields.io/badge/Bluetooth-0082FC?style=for-the-badge&logo=bluetooth&logoColor=white)](https://www.bluetooth.com/)
[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Shell](https://img.shields.io/badge/Shell-4EAA25?style=for-the-badge&logo=gnubash&logoColor=white)](https://www.gnu.org/software/bash/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/saya6k)

Home Assistant에서 xBloom 커피 머신을 제어합니다:

- **xBloom Studio** — 로컬 블루투스 연결, 클라우드가 필요하지 않습니다.
- **xBloom Original** (**실험적, 상태 보고 전용**) — 공식 앱과 같은 방식으로 xBloom 클라우드에서 기기 상태를 읽으며 로컬 API는 없습니다. 제어 기능은 오리지널 사용자가 실제 머신에서 확인한 뒤 릴리스에 포함될 예정입니다 — [docs/ko/original.md](docs/ko/original.md)를 참고하시기 바랍니다.

Studio에서는 클라우드 없이 앱 스타일의 사이드바 대시보드에서 추출, 분쇄, 저장된 레시피 실행, Assist(LLM)에 추출기 노출까지 모두 사용할 수 있습니다.

두 개의 리버스 엔지니어링된 BLE 업스트림의 프로토콜 작업 위에 구축되었습니다. 이 통합 구성요소의 BLE 클라이언트는 **클린룸 네이티브 구현**([`custom_components/xb/ble/`](custom_components/xb/ble/), [ADR-001](adr/001-clean-room-reimplementation-of-xbloom-ble.md) 참고)이며 두 업스트림 중 어느 쪽도 import하거나 복사하지 않습니다. 두 업스트림 모두 예전에 `custom_components/xb/src/` 아래에 수정 없는 참고용 사본으로 벤더링되었다가 제거되었으며, 링크로만 크레딧을 표기합니다:

- [`fhenwood/PyBloom`](https://github.com/fhenwood/PyBloom) (MIT) — 연결/상태/그라인더/추출기/저울 설계가 네이티브 클라이언트와 커피 추출 흐름에 참고가 된 클래스 기반 클라이언트 라이브러리.
- [`brAzzi64/xbloom-ble`](https://github.com/brAzzi64/xbloom-ble) (MIT) — `brewing.py`의 차 레시피 흐름이 참고한 HCI 스누프 검증 프로토콜 디코드(`PROTOCOL.md`).

이 통합 구성요소 자체의 프로토콜 레퍼런스는 자체 패킷 캡처와 APK 디컴파일을 바탕으로 작성되어 현재 [`docs/ko/protocol.md`](docs/ko/protocol.md)에 있습니다. 이 통합 구성요소를 가능하게 한 프로토콜 작업에 대해 Frederic, PyBloom 기여자분들, Bruno Azzinnari에게 깊이 감사드립니다.

## 대시보드

이 통합 구성요소는 공식 앱처럼 구성되고 모든 사용자에게 표시되는 **xBloom** 페이지를 추가합니다. 설정 → 기기 및 서비스 → xBloom(기기 항목의 톱니바퀴 아이콘)에서 열 수 있습니다. 사이드바 항목(커피 메이커 아이콘)을 표시하려면 **설정** 탭에서 **사이드바에 표시**를 켜시기 바랍니다:

- **브루** — 실시간 무게 링, 물 온도 및 유속, 선택한 레시피와 추출 타임라인, 불러오기 / 시작 / 일시정지 / 취소.
- **레시피** — 검색 가능한 커피 및 차 라이브러리, 레시피 상세, 원두량·비율·분쇄 굵기·RPM·바이패스 및 모든 추출 단계 편집기, 복제 / 삭제, 이지 슬롯에 쓰기. **클라우드** 하위 탭에서는 xBloom 공개 레시피 허브를 검색해 검색 결과, 공유 링크 또는 레시피 ID를 계정 없이 내 레시피로 가져올 수 있습니다.
- **수동** — 그라인더, 추출 및 저울 제어.
- **설정** — 연결, PRO / Easy 모드, 이지 슬롯, 추출 반경, 진동, 밝기, 그라인더 캘리브레이션 및 기기 정보. 관리자에게는 사이드바 스위치와 **기기 옵션**(통합 구성요소 옵션: 설정, 클라우드 계정, YAML 레시피)이 제공됩니다.

대시보드는 다른 모든 기능과 동일한 엔티티와 서비스를 구동하므로 대시보드의 모든 동작은 자동화로도 똑같이 수행할 수 있습니다.

<table>
  <tr>
    <th>브루</th>
    <th>수동</th>
  </tr>
  <tr>
    <td width="50%"><img src="https://raw.githubusercontent.com/saya6k/ha-xbloom/main/docs/images/panel-brew.png" alt="브루 탭: 원두량, 비율, 물, 분쇄 굵기, 온도 및 추출 타임라인이 표시된 선택된 레시피"></td>
    <td width="50%"><img src="https://raw.githubusercontent.com/saya6k/ha-xbloom/main/docs/images/panel-manual.png" alt="수동 탭: 그라인더, 추출 및 저울 제어"></td>
  </tr>
</table>

## 기능

- **사이드바 대시보드** — 추출, 레시피, 수동 제어, 기기 설정을 위한 앱 스타일 페이지입니다([대시보드](#대시보드) 참고).
- **xBloom Original(J20) — 실험적, 상태 보고 전용** — xBloom 앱 계정으로 로그인해 오리지널을 추가합니다. 통합 구성요소는 thing shadow를 읽어(실시간 WebSocket 업데이트 포함) 온라인/상태/경고/분쇄 중/추출 진행/팟/MCU 버전 센서를 노출합니다. 기기에는 아무 명령도 보내지 않습니다. 제어 기능은 하드웨어 테스트를 위해 [`original`](https://github.com/saya6k/ha-xbloom/tree/original) 브랜치에서 대기 중입니다 — [docs/ko/original.md](docs/ko/original.md)를 참고하시기 바랍니다.
- **로컬 레시피가 기준(source of truth)입니다** — 모든 레시피는 안정적인 로컬 `uid`를 부여받아 HA 안에 저장되며, 레시피 드롭다운이 표시하고 추출하는 대상도 바로 이것입니다. 설치 시 1회 시드되며(연결된 경우 클라우드 계정에서, 아니면 xBloom 공식 공개 레시피에서 가져옴) 이후 백그라운드 동기화는 없습니다. HA UI, 레시피 서비스 또는 `configuration.yaml`에서 관리하시기 바랍니다.
- **교차 식별자 지정** — 모든 서비스/도구는 로컬 uid, 클라우드 테이블 ID, 공유 URL/ID 또는 정확한 이름을 받는 단일 `recipe` 필드를 사용합니다.
- **수동 제어** — 원하는 온도/토출량/유속/추출 패턴으로 추출하고, 원하는 분쇄 굵기/RPM으로 분쇄하며, 저울 **영점(tare)**과 트레이 진동을 제어합니다.
- **추출별 재정의** — 레시피를 수정하지 않고 분쇄 굵기, RPM, 원두량, 비율, 컵 타입 또는 바이패스를 조정해 추출합니다(원두량/비율 재정의 시 추출 토출량이 비례해 다시 계산됩니다). 레시피를 선택하면 분쇄 굵기 / 그라인더 RPM 슬라이더도 해당 값으로 동기화됩니다.
- **티 레시피** (`cup_type: tea`) — 각 우림 단계는 `pausing`이 우림 시간(초)인 하나의 추출 단계로 표현되며, 펌웨어가 추출 → 우림 → 사이펀 배수를 내부적으로 처리합니다.
- **이지 모드 슬롯 쓰기** — 슬롯 버튼이나 `write_recipe_to_easy_slot` 서비스(로컬에 없는 공유 URL은 자동으로 먼저 가져옴)를 통해 어떤 레시피든 온보드 슬롯 A/B/C에 기록합니다. 읽기 전용 센서 엔티티가 각 슬롯에 저장된 내용을 보여 줍니다.
- **가져오기/내보내기 경계로서의 클라우드** — 공유된 레시피를 가져오거나(`cloud_import_recipe`, 계정 불필요), 로컬 레시피를 내보내 공유 링크를 생성하거나(`cloud_export_recipe`), xBloom 공개 커뮤니티 허브를 탐색할 수 있습니다(`cloud_search_collective_recipes`). 계정은 선택 사항이며 내보내기에만 필요합니다.
- **실시간 텔레메트리** — 추출기 온도, 저울 무게, 수위 상태, 현재 추출 단계를 제공합니다.
- **이벤트 엔티티** — 오류(물 부족, 원두 없음, 도징/기어 이상)와 알림(분쇄/추출/추출 완료/블룸/일시정지/완료/티 우리는 중)을 제공합니다.
- **LLM API** — 상태, 레시피 CRUD, 추출, 슬롯 쓰기, 가져오기/내보내기, 허브 검색을 옵트인 방식의 xBloom LLM API([Assist / LLM 도구](#assist--llm-도구) 참고)를 통해 음성/채팅 에이전트에 노출하며, 안전 확인(원두, 드리퍼, 필터, 저울 위 컵, 삭제)을 포함합니다(예: 물만 추출하는 무분쇄 레시피에서는 확인 단계를 완전히 건너뜁니다).
- **한국어·영어** UI 번역을 지원합니다.

## xBloom Studio(Alshekhi/xbloom-studio)와의 차이

[`Alshekhi/xbloom-studio`](https://github.com/Alshekhi/xbloom-studio)는 동일한 로컬 블루투스 프로토콜로 같은 기기를 제어하는 또 다른 통합 구성요소이며 역시 HACS 기본 스토어에 등록되어 있습니다. 버전 3부터 이 통합 구성요소는 `custom_components/xb`(도메인 `xb`)로, xbloom-studio는 `custom_components/xbloom`으로 설치되므로 둘 다 설치할 수는 있습니다. 하지만 기기는 한 번에 하나의 블루투스 연결만 수락하므로 **특정 기기는 둘 중 하나에서만 설정하시기 바랍니다**. 목적에 맞는 쪽을 선택하세요:

| | 이 통합 (ha-xbloom) | xbloom-studio |
|---|---|---|
| 기기 | Studio 및 Original(실험적, 상태 보고 전용) | Studio |
| 인터페이스 | 기본 제공 앱 스타일 사이드바 패널(브루, 레시피, 클라우드 허브 검색, 수동, 설정) | 기본 카드로 구성된 기성 대시보드 YAML |
| 레시피 | 로컬 저장소가 기준(source of truth)이며, 클라우드는 가져오기/내보내기 경계 | 로컬 라이브러리, 또는 xBloom 계정에 다시 기록하는 클라우드 동기화 |
| BLE 클라이언트 | 이 저장소 내 클린룸 구현, PyPI 의존성 없음 | [`xbloom-py`](https://pypi.org/project/xbloom-py/), 최초 설정 시 PyPI에서 설치 |
| 분쇄, 추출, 레시피 실행 버튼 | 컵과 드리퍼를 먼저 놓을 수 있는 2단계(예약 후 확정) | 한 번 눌러 바로 실행 |
| 언어 | 영어, 한국어 | 영어, 아랍어 |
| 해당 통합에만 있는 기능 | — | 펌웨어 업데이트, Coffee Lab(원두 봉지 추적, 시음 피드백), 음성 안내 블루프린트 |

이 통합 구성요소에는 스캔한 모든 팟 또는 레시피 카드를 해당 레시피와 함께 기록하는 팟 라이브러리, 명령 ACK가 아닌 기기 자체 상태를 기반으로 한 추출 시작 확인(물 부족이나 원두 없음으로 시작이 거부되면 알림), 추출 반경·진동 진폭·디스플레이 밝기·그라인더 캘리브레이션 제어, 그리고 하나의 Home Assistant에서 여러 기기 지원 기능도 포함되어 있습니다.

이 비교는 2026년 11월 기준 양쪽 프로젝트를 반영한 것이며, 상대 프로젝트의 최신 기능은 해당 프로젝트의 README를 확인하시기 바랍니다.

## 2.x에서 업그레이드

버전 3에서 통합 구성요소의 도메인이 `xbloom`에서 `xb`로 변경되었습니다(기존 도메인이 HACS 스토어의 xbloom-studio와 충돌했기 때문입니다). HACS는 도메인 변경을 가로지르는 업데이트를 지원하지 않으므로 새로 설치해야 합니다:

1. 직접 만든 레시피가 있다면 먼저 기록해 두시기 바랍니다(`cloud_export_recipe`로 내보내거나 레시피 편집기에서 복사). 이전 버전을 제거하면 설정이 삭제됩니다.
2. HACS → xBloom Coffee Machine → ⋮ → **제거**(설정과 파일을 삭제합니다).
3. HACS에서 xBloom Coffee Machine을 다시 다운로드하고 Home Assistant를 재시작합니다. 이 저장소를 사용자 지정 저장소로 추가했던 경우 이제 기본 스토어에 있으므로 삭제해도 됩니다.
4. 설정 → 기기 및 서비스 → **통합 구성요소 추가** → "xBloom"에서 각 기기를 다시 설정합니다.
5. 기존 설치를 참조하던 항목을 수정합니다: 엔티티 ID가 새로 생성되고(새 기기 이름 예: `xBloom Studio F64F`를 따름), `xbloom.*` 액션은 `xb.*`로, `configuration.yaml`의 `xbloom:` 블록은 `xb:`로 바뀌며, 대화 에이전트에서는 xBloom LLM API를 다시 선택해야 합니다.

<!-- ha-marketplace:exclude-start -->
## 설치 (HACS)

이 통합 구성요소는 HACS 기본 스토어에 등록되어 있습니다.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=saya6k&repository=ha-xbloom&category=integration)

1. HACS에서 **xBloom Coffee Machine**을 검색합니다(또는 위 버튼을 눌러 바로 엽니다).
2. 다운로드합니다.
3. Home Assistant를 재시작합니다.

## 수동 설치

`custom_components/xb/`를 HA 설정 폴더의 `custom_components/`에 복사한 뒤 재시작합니다.
<!-- ha-marketplace:exclude-end -->

## 구성

1. 설정 → 기기 및 서비스 → **통합 구성요소 추가** → "xBloom"을 검색합니다.
2. 기기를 선택합니다:
   - **Studio**: 보통 블루투스 검색으로 자동 발견되며, 그렇지 않으면 블루투스 MAC 주소를 입력합니다.
   - **Original** (실험적, 상태 보고 전용): 기기를 소유한 xBloom 앱 계정으로 로그인합니다(먼저 공식 앱에서 기기를 설정하시기 바랍니다) — [docs/ko/original.md](docs/ko/original.md) 참고.

구성 흐름에서는 MAC 주소 + 텔레메트리 갱신 주기 + 유휴 연결 해제 시간(기본값 0은 블루투스 연결 유지)을 다룹니다. 설정 단계(설정 → 기기 및 서비스 → xBloom → ⚙ → **설정** 탭 → **기기 옵션** → **설정**)에서는 재연결할 때마다 기기로 전송되는 머신 *자체* 온보드 디스플레이 단위(무게 g/oz/ml 및 온도 °C/°F)도 지정합니다. 이는 이미 HA 프로필의 단위 체계를 자동으로 따르는 HA의 무게/온도 센서 표시와는 별개입니다.

처음 설치할 때 레시피 저장소는 **1회** 시드됩니다: 작은 번들 세트가 즉시 기록되고(드롭다운이 절대 비지 않도록 함), 그다음 백그라운드 작업이 xBloom 클라우드 계정의 레시피(연결된 경우) 또는 xBloom 공식 공개 레시피를 가져오며 이미 존재하는 이름은 건너뜁니다. 가져오기에 실패하면(예: 첫 부팅 시 인터넷 연결 없음) 다음 재시작 시 다시 시도합니다. 계정을 **나중에** 연결하면 그 시점에 계정 레시피가 한 번 시드됩니다. 그 이후로는 백그라운드 동기화가 없으며 로컬 저장소는 온전히 사용자의 소유입니다.

xBloom 페이지의 **레시피** 탭, **설정** 탭 → **기기 옵션** → 레시피 추가 / 레시피 수정 / 레시피 삭제(YAML), 또는 아래 서비스를 통해 레시피를 관리합니다. 삭제는 로컬에만 즉시 적용되며 클라우드 계정의 사본은 절대 건드리지 않습니다.

레시피는 `configuration.yaml`에서도 정의할 수 있습니다(우선순위가 낮아 같은 이름의 UI/서비스 레시피가 우선 적용되며, YAML 레시피를 삭제하면 숨겨집니다):

```yaml
xb:
  recipes:
    - name: Morning V60
      cup_type: omni_dripper
      grind_size: 35
      dose_g: 18
      ratio: 15.6
      pours:
        - volume_ml: 50
          temperature_c: 93
          flow_rate: 3.0
          pause_seconds: 30
        - volume_ml: 200
          temperature_c: 92
          flow_rate: 3.0
          pause_seconds: 0
    - name: Sencha Tea
      cup_type: tea
      pours:
        - volume_ml: 150
          temperature_c: 80
          pause_seconds: 60
        - volume_ml: 150
          temperature_c: 80
          pause_seconds: 90
```

티 레시피의 경우 각 추출 단계는 한 번의 우림 주기를 나타냅니다: `volume_ml`은 우림 물 양, `temperature_c`는 물 온도, `pause_seconds`는 초 단위 우림 시간입니다. 기기가 사이펀 배수를 자동으로 처리합니다.

### Assist / LLM 도구

LLM 도구는 **대화 에이전트별 옵트인** 방식입니다: 에이전트 설정(설정 → 음성 비서 → *해당 어시스턴트* → 대화 에이전트 옵션)의 LLM API 선택 항목에서 기기 이름과 같은 API(예: **"xBloom Studio 4CV030"** 또는 **"xBloom Original 9XY123"**)를 활성화하시기 바랍니다. 이 도구들은 일반 Assist API에 포함되지 않으므로 xBloom API를 선택하지 않은 에이전트에는 전혀 보이지 않으며 API가 처음 사용되기 전까지는 도구 코드가 로드되지도 않습니다. 기기당 하나의 API가 등록되므로 여러 대의 기기가 있는 가정에서는 에이전트별로 선택할 수 있습니다.

[MCP Server 통합](https://www.home-assistant.io/integrations/mcp_server/)이 설정되어 있으면 동일한 도구가 `/api/mcp/xbloom_coffee_<entry_id>`(관리자 액세스 토큰 필요)에서 MCP를 통해서도 제공됩니다.

### 추출별 재정의

저장된 레시피를 수정하지 않고 단일 추출에 한해 조정을 적용해 실행할 수 있습니다. **레시피** 선택에서 레시피를 고르면 **분쇄 굵기** / **그라인더 RPM** 슬라이더가 해당 값으로 동기화되며, 추출 시점에 슬라이더가 가진 값이 사용됩니다. 티 및 무분쇄 레시피는 분쇄 굵기/RPM을 무시합니다.

모든 최상위 스칼라를 추출별로 재정의할 수 있습니다: `grind_size`, `rpm`, `dose_g`, `ratio`, `cup_type`, `bypass_volume`, `bypass_temperature`. `dose_g`/`ratio` 재정의는 추출 토출량을 비례해 다시 계산합니다(추출 합계 + 바이패스 = 원두량 × 비율). 바이패스가 없는 레시피에도 바이패스를 추가할 수 있으며, 티 레시피는 바이패스나 분쇄를 수행하지 않습니다.

이러한 재정의는 `xb.execute_recipe` 서비스를 통해 사용할 수 있습니다:

```yaml
service: xb.execute_recipe
target:
  device_id: <your xbloom device>   # 기기가 한 대뿐이면 선택 사항
data:
  recipe: Morning V60   # uid / 클라우드 id / 공유 URL / 이름 — 선택 사항, 기본값은 선택된 레시피
  grind_size: 42
  rpm: 90
  dose_g: 20            # 총 물량 = dose × ratio를 유지하도록 추출 토출량이 비례 조정됨
  bypass_volume: 50
  bypass_temperature: 92
```

Assist(LLM)에서는 `xbloom__get_recipe`가 레시피 전체 상세(분쇄 굵기, RPM, 바이패스 및 각 추출의 토출량 / 유속 / 패턴)를 반환하고, `xbloom__execute_recipe`는 동일한 스칼라 재정의와 더불어 추출별 `pour_overrides`(0 기반 `pour_index`로 지정하는 토출량 / 유속 / 패턴)를 받으므로 에이전트가 요청에 따라 개별 추출 단계를 조정할 수 있습니다.

## 레시피 서비스

9개의 서비스가 전체 레시피 영역을 다룹니다(개발자 도구 → 액션). 서비스가 `recipe`를 받는 곳이면 어디든 레시피의 로컬 **uid**, **클라우드 테이블 ID**, **공유 URL/ID** 또는 정확한 **이름**을 전달할 수 있으며, `list_recipes`가 uid를 반환합니다.

| 서비스 | 기능 |
| --- | --- |
| `list_recipes` | 모든 로컬 레시피 목록(uid, source, 컵 타입, 원두량, 분쇄 굵기, 추출 횟수, 클라우드 ID / 공유 URL 유무)을 조회하며 이름 검색어로 필터링할 수 있습니다. |
| `create_recipe` | 인라인 `recipe_yaml`로 새 로컬 레시피를 생성합니다. `uid`를 반환하며 아무것도 업로드하지 않습니다. |
| `edit_recipe` | 로컬 레시피의 필드를 하나 이상 변경하며 생략된 필드는 유지됩니다. 아직 로컬에 없는 공유 URL을 지정하면 먼저 복사본을 가져온 뒤 수정합니다. |
| `delete_recipe` | 로컬 레시피를 삭제하며 드롭다운이 즉시 갱신됩니다. 클라우드 계정의 사본은 **건드리지 않습니다**(클라우드 삭제는 공식 앱에서 수행합니다). |
| `execute_recipe` | 선택적 추출별 스칼라 재정의(위 참고)와 함께 레시피를 추출합니다. |
| `write_recipe_to_easy_slot` | 온보드 이지 모드 슬롯 A/B/C에 레시피를 저장합니다. 아직 로컬에 없는 공유 URL은 자동으로 먼저 가져옵니다. |
| `cloud_import_recipe` | `share-h5.xbloom.com` 링크, `collective.xbloom.com/recipe/{id}` 커뮤니티 허브 링크 또는 공유 ID에서 레시피를 가져와 새 uid로 로컬에 저장합니다. 계정이 필요하지 않습니다. |
| `cloud_export_recipe` | 로컬 레시피를 **본인** xBloom 클라우드 계정에 올리고 클라우드 `id`, 공유 `link` 및 레시피를 반환합니다. 같은 레시피를 다시 내보내면 같은 클라우드 항목이 갱신됩니다(링크가 유지됨). 계정이 설정되지 않은 경우 업로드 없이 레시피만 반환합니다. |
| `cloud_search_collective_recipes` | xBloom의 **공개** 커뮤니티 레시피 허브(collective.xbloom.com)를 검색합니다 — 계정이 필요하지 않습니다. 키워드, coffee/tea, official/user, 다중 선택 기기 모델 / 컵 타입 / 원산지 / 품종 / 가공 방식 / 로스팅 / 향미 필터와 정렬을 지원합니다. |

```yaml
service: xb.cloud_import_recipe
data:
  share_url: "https://share-h5.xbloom.com/?id=KmMzhYCe5itq%2FJcqOLhiag%3D%3D"
```

커뮤니티 검색 분류 필터 드롭다운은 허브 분류 코드의 스냅샷입니다. xBloom이 드롭다운이 아직 모르는 분류를 추가한 경우 숫자 코드를 직접 입력할 수 있으며(필드가 사용자 지정 값을 허용함), 다음 릴리스의 스냅샷과 번역에 추가될 수 있도록 해당 코드를 포함해 [이슈를 등록해 주시기 바랍니다](https://github.com/saya6k/ha-xbloom/issues).

**클라우드 계정(선택 사항)** — `cloud_export_recipe`에만 계정이 필요합니다. 초기 설정 중 구성 흐름의 "xBloom 클라우드 계정" 단계에서 xBloom 앱 이메일/비밀번호를 입력하거나, 나중에 설정 → 기기 및 서비스 → xBloom → ⚙ → **설정** 탭 → **기기 옵션** → **클라우드 계정**에서 추가/수정/삭제할 수 있습니다. Apple로 로그인해 xBloom 비밀번호가 없는 경우 xBloom 자체의 "비밀번호 찾기" 절차(앱의 계정 설정에서 확인 가능한 Apple 릴레이 이메일 사용)를 통해 먼저 비밀번호를 설정하시기 바랍니다.

Assist(LLM)에서는 동일한 기능이 도구로 노출됩니다: `xbloom__list_recipes`, `xbloom__get_recipe`, `xbloom__create_recipe`, `xbloom__edit_recipe`, `xbloom__delete_recipe`(삭제 전 명시적 확인 요청), `xbloom__execute_recipe`, `xbloom__write_easy_slot`, `xbloom__import_cloud_recipe`, `xbloom__export_recipe`, `xbloom__search_collective_recipes`.

### 호환성이 깨지는 변경 사항 (로컬 레시피 기준 릴리스)

- **제거된 서비스**: `cloud_search_recipes`(→ 현재 로컬인 `list_recipes`로 대체), `cloud_create_recipe`(→ 로컬에서 `create_recipe` + 업로드 시 `cloud_export_recipe`), `cloud_edit_recipe`(→ 로컬 의미 체계의 `edit_recipe`), 그리고 `cloud_delete_recipe` — **HA에서는 더 이상 클라우드 계정에서 레시피를 삭제할 수 없으며** 공식 앱에서 삭제해야 합니다. `delete_recipe`는 로컬 사본만 제거합니다.
- **제거된 필드**: `recipe_name`, `table_id`, `recipe_id`가 사라졌으며 이제 모든 서비스가 단일 교차 식별자 `recipe` 필드를 사용합니다.
- **백그라운드 동기화 중단**: 매시간 실행되던 클라우드 레시피 동기화가 설치 시 1회 시드(및 나중에 계정을 연결할 때 1회 추가 시드)로 대체되었습니다. 삭제한 레시피는 삭제된 채로 유지되며, 수정한 레시피는 뒤에 동기화되는 원본 없이 온전히 사용자만의 레시피로 남습니다.

## 분쇄 굵기 참고 (xBloom Studio 기준, 0–80)

| 추출 방식 | 범위 |
| --- | --- |
| Turkish | 0–3 |
| Espresso | 0–18 |
| Moka Pot | 17–44 |
| Filter Coffee Machine | 12–66 |
| Aeropress | 13–71 |
| Siphon | 18–57 |
| V60 | 21–47 |
| 푸어오버 | 22–68 |
| Steep-and-release | 25–59 |
| Cupping | 26–61 |
| French Press | 47–80 |
| Cold Brew | 58–80 |
| Cold Drip | 59–80 |

## 알려진 제한 사항

- **xBloom Original은 실험적이며 상태 보고 전용, 클라우드 전용입니다**: 오리지널은 머신이 아니라 xBloom 클라우드를 읽는 별도 구성 항목 유형으로 추가되며(계정 로그인 필요) 상태 센서만 노출하고 분쇄, 추출, 레시피 또는 Wi-Fi 설정은 아직 지원하지 않습니다. 클라우드 호출은 앱 2.2.5 디컴파일을 통해 확인된 것이며 실제 하드웨어나 라이브 계정으로는 테스트되지 않았습니다.
- **일부 펌웨어의 MachineInfo**: 특정 펌웨어 리비전에서는 `RD_MachineInfo`를 전혀 푸시하지 않으므로 모델 / 일련 번호 / 펌웨어 센서가 `unknown` 상태로 남을 수 있습니다. 해당 펌웨어에서는 수위 이진 센서가 이벤트 기반 감지로 대체 동작합니다.
- **수동 컵 감지**: 저울은 전원 인가 시 올려져 있는 무게를 자동으로 영점화하므로 부팅 전에 올려둔 컵은 0 g으로 읽힙니다. 이 경우 LLM `xbloom__execute_recipe` 도구는 레시피를 예약할 때 반환하는 체크리스트에 컵 확인을 추가합니다.
- **절전 중이거나 연결이 끊긴 동안 무게가 unknown으로 표시됨**: 절전 상태에서는 저울에 아무것도 없어도 머신이 고정된 50 g을 보고하므로 무게 센서는 부정확한 수치 대신 unknown을 표시합니다. 블루투스 연결이 끊긴 상태(유휴 대기, 범위 이탈)에서도 동일합니다. 실시간 측정값을 얻으려면 버튼을 누르거나 팟을 끼워 머신을 깨우시기 바랍니다.
- **레시피 급수 출처**: 수동 추출 엔티티는 급수 방식 선택(물통 vs. 직수 연결)을 따르지만, 레시피 실행은 따르지 않으며 펌웨어가 자체 추출 시퀀스를 내부적으로 실행합니다.
- **티 우림 시간은 근사 보정값입니다**: 우림 단계 사이의 대기 시간은 레시피의 `pausing` 초에서 몇 차례의 스톱워치 측정으로 도출한 보정 계수를 사용해 스케일링됩니다 — 더 정밀한 타이밍이 필요하면 [`brewing-notes.md`](docs/ko/brewing-notes.md)를 참고하시기 바랍니다.

<!-- ha-marketplace:exclude-start -->
## 개발

실제 Home Assistant 설치 환경에서 통합 구성요소를 테스트할 수 있는 devcontainer가 제공됩니다. 베이스 이미지는 **2027.1.0b0**로 고정된 공식 HA 이미지(`.devcontainer/devcontainer.json`에 있으며 `hacs.json`의 최소 버전과 일치함)이므로 HA core와 모든 런타임 의존성이 내장되어 있으며 `scripts/setup`은 개발 도구만 설치합니다. Dev Containers 확장이 설치된 VS Code에서 폴더를 열고 다음을 실행합니다:

```bash
scripts/develop
```

HA는 컨테이너 내부에서 표준 포트 8123을 바인딩합니다. 호스트 네트워크에서 실행 중인 운영 HA 인스턴스와 구분되도록 컨테이너 호스트명은 `ha-xbloom-dev`로 설정되어 있습니다. VS Code가 8123 포트를 호스트로 포워딩합니다(호스트에서 8123이 이미 사용 중이면 다른 호스트 포트를 자동으로 선택합니다).
<!-- ha-marketplace:exclude-end -->

## 라이선스

[MIT](LICENSE). 이 통합 구성요소는 모두 MIT 라이선스로 배포되고 링크로 크레딧을 표기한 두 개의 리버스 엔지니어링 업스트림의 프로토콜 작업을 바탕으로 합니다(두 프로젝트는 예전에 트리 내에 벤더링되었다가 이후 제거되었습니다 — [ADR-001](adr/001-clean-room-reimplementation-of-xbloom-ble.md) 참고):

- [`fhenwood/PyBloom`](https://github.com/fhenwood/PyBloom) — MIT.
- [`brAzzi64/xbloom-ble`](https://github.com/brAzzi64/xbloom-ble) — MIT, © Bruno Azzinnari.

이 저장소 자체의 클린룸 소스에는 업스트림 코드가 전혀 복사되지 않았으며 네이티브 BLE 클라이언트는 독립적으로 구축되었습니다(ADR-001 참고). 두 업스트림의 MIT 라이선스 조건은 각 프로젝트의 `LICENSE`가 있는 해당 저장소에 대한 출처 표기로 충족됩니다.
