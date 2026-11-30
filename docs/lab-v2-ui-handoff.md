# 연구실 개편 구조(v2) — 화면·내용 작업 인계 (Codex 작업 지시)

작성: 2026-11-30 · 백엔드 구현: Claude · 화면·문구 작업: Codex

이 문서는 연구실 제작 구조를 바꾼 뒤 **관리 화면(/lab/admin/)과 공개 연구실 페이지(/lab/, 메이킹 오브)** 에 남은
화면·문구 작업을 Codex 에게 넘기는 작업 지시서예요. 백엔드 동작은 이미 구현·테스트가 끝났어요.
화면 작업 중 백엔드 판정 로직을 바꾸지 마세요. 뷰에 표시용 데이터를 넘기는 정도는 괜찮아요(아래 각 작업에 적었어요).

---

## 1. 무엇이 바뀌었나 (배경)

운영 데이터(최근 45일): 발행·공개 대기 25편 중 운영자 개입 없이 나간 글이 **3편(12%)**, 1편당 운영자 재작성 요청이
**중앙값 5회**였어요. 요청 122건 대부분은 "체크한 지적 N건을 빠짐없이 반영해 주세요" 같은 **새 정보 없는 재시도**였어요.
첫 실행 안의 자동 보완은 28회 중 12회가 예산 부족으로 시작도 못 했어요.

그래서 구조를 이렇게 바꿨어요. 스위치 `pipeline_v2`(기본 켜짐)로 켜고 끄며, 끄면 이전 방식 그대로 돌아요.

| 영역 | 이전 방식(스위치 끔) | 개편 구조(스위치 켬) |
|---|---|---|
| 첫 심사 뒤 보완 | 제작 실행 안에서 패치 1회(예산 모자라면 건너뜀) | **자동 보완**: 운영자 재작성과 같은 경로(`office_revise`)를 별도 작업으로, 최대 `autopilot_rounds`회 |
| 운영자 알림 | 보류 즉시 메일 | 자동 보완이 멈출 때 메일(예약 공개 원고만) |
| 글쓰기 결함 | 평론가·편집장(LLM)이 늦게 발견 | **원고 점검기**(`office/lint.py`)가 집필 직후·심사·재작성 채택에서 코드로 판별 |
| 재작성 중 Claude 한도 | Codex 로 넘어감 | 넘기지 않고 멈춘 뒤 한도 해제 뒤 다시(같은 제공자로 판정) |
| 제목만 바꾸는 요청 | 체크된 지적이 함께 가서 충돌 | `scope=title` 이면 지적을 넘기지 않음 |

같은 날 함께 고친 것(스위치와 무관하게 항상 적용): 수치 잠금이 계산 결과(30명×50만 원=1,500만 원)를 지우던 버그,
작성자·검증자 규칙 충돌(고른 지적 = 요청 범위), 필수 수정이 줄었으면 5점 이내 점수 하락은 채택.

## 2. 백엔드 데이터 계약 (화면이 읽을 것)

| 무엇 | 어디서 | 값 |
|---|---|---|
| 자동 보완 작업 | `JobRequest.requested_via == 'autopilot'` (`office.autopilot.VIA`) | `status`: pending·started·completed·failed. `args` 의 `--note` 는 `[자동 보완]`(`autopilot.MARK`)으로 시작 |
| 자동 보완 회차 | `office.autopilot.rounds_used(draft)` / 최대 `office.switches.get('autopilot_rounds')` | 정수 |
| 자동 보완 멈춤 사유 | `WorkLog(action='hold', agent='lead')` 중 text 가 `자동 보완을 멈추고`로 시작 | 문장 |
| 감사 기록 | `AuditEvent.action == 'autopilot_queued'` | payload: `job`, `round`, `feedback`(지적 id 목록) |
| 점검기 필수 수정 | `qa_report.must_fix[*].where == '원고 점검기'` | 기존 필수 수정과 같은 형태(지적 목록 id `E…`) |
| 점검기 경고 | `qa_report.suggestions` 에 섞여 들어감 | 문장(범위 안내 중복) |
| 재작성 판정 | `qa_report.admin_revision` | 새 키 `score_tolerated: true` = "필수 수정이 줄어 5점 이내 하락을 받아들였어요" |
| 성과 지표 | `office.metrics.intervention_stats(days=45)` | `published`·`no_intervention`·`no_intervention_rate`·`median_requests`·`manual_edits`·`autopilot_jobs/completed/failed`·`baseline` |
| 재작성 요청 범위 | `POST /lab/admin/draft/<id>/revise/` 의 `scope` | `'title'` 이면 체크한 지적을 무시. 없으면 예전 동작 |

원고 상태 판정(`office.draft_state`)은 바뀌지 않았어요. 자동 보완 작업도 대기열 작업이라 기존 '대기·실행 중' 표시가 그대로 적용돼요.

## 3. 작업 목록

### A. 원고 카드 — 자동 보완 표시 (`templates/office/_draft_card.html`, `_job_row.html`)
- 대기·실행 중인 작업이 자동 보완이면 "자동 보완 N/M회차"로 표시해 운영자 요청과 구분해요(뷰에서 `requested_via` 와 회차를 넘겨요).
- 자동 보완이 멈췄으면 멈춤 사유(위 WorkLog)를 카드 상단에 한 줄로 보여 줘요. 운영자가 다음에 할 일(직접 수정·재작성·승인)이 바로 보여야 해요.
- `admin_revision.score_tolerated` 가 있으면 결과 칸에 "필수 수정이 줄어 점수 소폭 하락을 받아들였어요"를 표시해요.
- 완료 기준: 자동 보완 대기·실행·멈춤 세 상태가 운영자 요청과 구분돼 보이고, 기존 '재작성 대기 중 입력 잠금'(draft_state)이 그대로 작동.

### B. 재작성 요청 폼 — 범위 선택 (`_draft_card.html` 요청 폼)
- 라디오 두 개: **"고른 지적 반영"**(기본, `scope` 없음 또는 `picked`) / **"제목만 바꾸기"**(`scope=title`).
- 제목 후보를 고르면 자동으로 "제목만 바꾸기"를 선택하고 지적 체크 목록을 흐리게(비활성 표시) 해요. 운영자가 다시 "고른 지적 반영"을 고르면 원래대로.
- CSP 차단 모드라 `onclick` 등 인라인 핸들러 금지예요. `static/js/csp-actions.js` 의 `data-*` 방식이나 nonce 붙은 스크립트를 써요.
- 완료 기준: 제목 후보만 고르고 보내면 작업 인자 `--feedback` 이 빈 값(테스트 `office.test_v2_pipeline.TitleScopeViewTests` 와 같은 결과).

### C. 지적 목록 — 원고 점검기 구분 (`_draft_card.html` 체크 목록)
- `where == '원고 점검기'` 인 필수 수정에 "코드 점검" 배지를 붙여 편집장 지적과 구분해요(코드가 판별한 것이라 다시 지적되면 실제로 남은 거예요).
- 완료 기준: 배지가 PC·모바일 카드 모두 보이고, 체크·전송 동작은 그대로.

### D. 설정 탭 — 새 스위치 (`_admin_switches.html`)
- `pipeline_v2`(개편 구조), `autopilot_rounds`(자동 보완 최대 횟수)는 `office.switches.SWITCHES` 에 추가돼 있어 자동으로 그려져요. '제작 방식' 묶음 맨 위에 보이는지, 켜고 끌 때 확인 문구(warn)가 뜨는지 확인해요.
- 개편 구조를 끄면 `autopilot_rounds` 는 쓰이지 않는다는 표시(기존 `idle` 문구 방식)를 넣어 주세요 — `office.switches.panel()` 의 `idle` 계산에 조건 한 줄 추가가 필요하면 해도 돼요.

### E. 성과 지표 카드 (`templates/office/admin.html` '지금 처리할 일' 근처)
- `office.metrics.intervention_stats()` 를 뷰(`office.views.office_admin`)에서 넘겨 카드 하나로 보여 줘요: 운영자 개입 없이 발행된 비율(기준선 12% 대비), 1편당 운영자 요청 중앙값(기준선 5회 대비), 자동 보완 완료·실패 수.
- 숫자는 기준선과 나란히, 좋아졌는지 한눈에. 차트는 필요 없어요(숫자 타일).
- 완료 기준: 데이터가 없어도(새 DB) 오류 없이 "아직 집계할 발행이 없어요" 같은 빈 상태.

### F. 감사 기록 화면 (`office/audit_timeline.py`, `templates/office/audit.html`)
- 새 액션 `autopilot_queued` 의 표시 문구가 없어 원래 이름이 그대로 보여요. `label='자동 보완'`, 제목 "N회차 자동 보완을 예약했어요", 사실 목록에 지적 id 수를 넣어 주세요(`revision_requested` 처리와 같은 형식).

### G. 공개 연구실 페이지·메이킹 오브 — **완료**
- 메이킹 오브 "자동 보완 N회" 요약은 Codex 가 반영했어요(`office/making.py`, `_making_body.html`).
- 공개 연구실 홈은 Claude 가 **개편 구조 전용 화면으로 재편**했어요(2026-11-30). 이전 화면은 손대지 않았어요.
  - 스위치 `pipeline_v2` 켬 → `office/office_v2.html`(+`office/mobile/office_v2.html`) → `office/_home_content_v2.html`, CSS `static/css/lab-v2.css`(`.tc-lw-` 접두사).
  - 스위치 끔 → 예전 그대로 `office/office.html` → `office/_home_content.html`(커밋된 원본과 같아요. 여기에 v2 문구를 넣지 마세요).
  - 제작 과정은 일직선 칩 대신 **준비 줄 + 검증 고리(검증→평론→시각화→편집 심사, 아래 점선으로 '자동 보완'이 검증으로 되돌아감) → 통과하면 공개**. 라이브 표시 칸에 `refine`(자동 보완)이 생겼어요(`office/live.py` — 스위치를 끄면 `draft` 로 접혀 이전 화면과 맞아요).
  - 무대 테두리는 픽셀 계단형 모서리(밤 인디고 `#15183d`, 홈 야구 전광판과 같은 색). 아래 H 의 마법사 장면이 이 틀 안에 들어가요.
- 공개 문구 원칙: 제작 고생담·점수 과시 금지(연구실 위클리 규칙과 같음), 해요체, 내부 용어(must_fix·run_id 등) 노출 금지.

### H. 마법사 연구실 장면 — 픽셀아트 제작 완료 (Codex)

개편 구조의 공개 무대에서 **에이전트 마법사들이 마법으로 칼럼을 빚어 가는 픽셀아트 장면**을 볼 수 있어요.
라이브 `step`·`agent`로 재생할 마법과 연구원을 골라요. 편집 심사 중에는 빈 인장이 떠오르고, 자동 보완은 원고가 순환 마법진을 도는 장면으로 이어져요. 실제 발행 상태(`publish/done`)를 받으면 인장이 찍힌 두루마리가 창밖으로 한 번 날아가요.
공개 상태가 같은 제작의 집필에서 검증으로 넘어가는 것을 관찰하면, 장면 속 부엉이가 원고를 한 차례 훑어요.

마법 효과는 [pixelfx](https://github.com/patch-gg/pixelfx/tree/5294518ce7c72e48b6100a744596e0acf57f2826)(MIT, patch-gg)로 구웠어요. [라이선스 전문](lab-wizard-pixelfx-LICENSE.txt)을 함께 보관해요.
첫 화면은 포스터를 사용하고, 보이는 동안 실제 제작 단계에 필요한 시트만 불러와요. H절의 장면 자산은 약 160KB예요.

**도구: pixelfx** (https://github.com/patch-gg/pixelfx, MIT)
- 픽셀 이펙트 244종(마법·불·얼음·번개·UI 등) 라이브러리 + CLI + Claude Code 스킬. 효과마다 `src/fx/<분류>/<이름>.js`, 목록은 저장소 `docs/CATALOG.md`.
- 저장소 **밖**(예: `C:\projects\mysite-ops\pixelfx` 또는 임시 폴더)에 받아서 쓰고, 이 저장소에는 **구운 결과물(PNG 시트·JSON)만** 넣어요. `node_modules`·라이브러리 소스는 커밋하지 않아요.
- 시트 굽기: `node tools/render.mjs <분류>/<이름> --sheet --opts '{"palette": [어두운→밝은 hex …]}'` → 투명 PNG 격자 + Aseprite 형식 JSON(프레임·시간·fps·loop). 검토용 `node tools/render.mjs <id>` 가 `records/<id>/contact.png` 를 만들어요. 새 효과는 `node tools/new.mjs arcane/<이름>` → `node tools/check.mjs arcane/<이름>`.
- 팔레트는 효과마다 같은 계열로 맞춰요(아래 색 규칙). 라이브러리의 Patch Pixel 글꼴(`gallery/fonts`)은 MIT 가 아니라서 쓰지 않아요.

**장면 구성 — 원형 탁자에 모인 8명의 마법사, 가운데 떠 있는 원고(양피지) 한 장**

| 연구원(키) | 마법사 모습 | 쓰는 마법(라이브 단계) |
|---|---|---|
| 은혜(`lead`) 분석관·팀장 | 별자리 지도를 펼친 점성술사 | 천장에 별자리를 띄워 주제를 고름 (`meeting`·`brief`) |
| 한빈(`hrd`)·수정(`data`)·윤성(`coding`) 칼럼니스트 | 깃펜 마법사 셋 — 소품으로 분야 구분(사람 문양 / 막대 문양 / 코드 룬) | 떠다니는 깃펜이 빛나는 글자를 양피지에 새김 (`draft`) |
| 하경(`checker`) 검증관 | 수정구를 든 점술가 | 수정구 빛으로 문장을 비춰 원문과 대조, 맞으면 작은 체크 룬 (`check`) |
| 예원(`critic`) 평론가 | 등불을 든 낭독자 | 독자의 등불로 원고를 처음부터 끝까지 비춤 (`critique`) |
| 재원(`charter`) 데이터·차트 | 연금술사 | 플라스크에서 수치를 증류해 막대 모양 빛기둥으로 세움 (`chart`) |
| 승현(`editor`) 편집장 | 지팡이를 든 대마법사 | 인장 마법 — 통과면 인장이 찍힘, 아니면 되돌림 소용돌이 (`review`) |
| (코드) 원고 점검기 | 사람이 아닌 작은 자동인형(부엉이 골렘 등) | 원고 위를 돌며 빈칸·같은 문장 같은 흠을 콕 집어냄 (`draft` 직후 짧게) |
| (흐름) 자동 보완 | 탁자 가운데 바닥의 순환 마법진 | 원고가 마법진을 한 바퀴 돌아 검증관 쪽으로 돌아감 (`refine`) |
| (흐름) 공개 | 창문 밖으로 날아가는 두루마리 | 운영자 승인 뒤 공개 (`publish`) |

- 인물 정체성은 기존 인물 컷(`static/img/lab/plate/people/<키>.webp`)의 머리·옷 색을 이어받아 독자가 같은 연구원임을 알아보게 해요. 실존 인물 닮은꼴·기존 게임 캐릭터 모사는 하지 않아요(원작 디자인).
- 이름표·선택 강조는 기존처럼 화면 위 HTML 층(`#lab-labels`)이 맡아요. 그림 안에 글자를 넣지 않아요.

**색 규칙** — 그림이라도 사이트와 어울려야 해요
- 바탕: 밤 인디고(`#15183d` 계열, 무대 테두리와 같은 색) + 따뜻한 양피지·나무색. 마법 빛의 중심색은 인디고 `#4f46e5`·`#6366f1`·`#a5b4fc`(밝은 쪽은 흰색까지).
- 네온 녹색·주황·분홍 같은 새 강조색을 마법 빛으로 쓰지 않아요. 분야 구분은 소품 모양으로 해요.
- 진짜 픽셀 격자여야 해요: 저해상도(예: 384×256)로 그린 뒤 **최근접 이웃 ×4 확대**로 1536×1024 를 만들어요. AI 이미지 생성을 쓴다면 반드시 저해상도로 줄이고 32색 안팎으로 양자화해 번진 가짜 픽셀이 남지 않게 해요.

**넣을 파일(계약)** — 경로를 바꾸지 마세요. `views.office_home` 이 `img/lab/wizard/layout.json` 이 있으면 자동으로 마법사 장면을 켜요
- `static/img/lab/wizard/poster.png` — 1536×1024, 첫 화면·움직임 끔(`prefers-reduced-motion`)·스크립트 실패 때 보이는 정지 장면. 템플릿 `alt` 문구(`_home_content_v2.html`)가 실제 그림과 다르면 함께 고쳐요.
- `static/img/lab/wizard/poster-mobile.png`(선택) — 탁자 중심으로 자른 세로형. 쓰면 템플릿에 `srcset` 을 추가해요.
- `static/img/lab/wizard/people/<키>.png` — 연구원별 스프라이트 시트(대기·작업 프레임).
- `static/img/lab/wizard/fx/<단계>.png` + `.json` — pixelfx 로 구운 단계별 마법 시트(위 표의 `meeting`·`brief`·`draft`·`check`·`critique`·`chart`·`review`·`refine`·`publish`).
- `static/img/lab/wizard/layout.json` — `static/img/lab/plate/layout.json`(version 2)과 같은 형식: `width`·`height`·`people.<키>`(x·y·width·height·layer), 여기에 `fx.<단계>` 위치를 더해요. **장면과 엔진이 모두 준비된 뒤 마지막에** 넣어요(넣는 순간 공개 화면이 바뀌어요).
- `static/js/lab-wizard.js` — `lab-plate.js` 와 같은 인터페이스 `export async function createLabScene({canvas, labels, roster, onSelect, reducedMotion, onFailure})`, 반환 객체에 `select`·`setActive`·`setLive`·`setPaused`·확대/축소/전체 보기. `setLive(data)` 의 `data.step`·`data.agent`·`data.state` 로 위 표의 마법을 재생해요(`running` 일 때만 반복, `idle` 이면 잔잔한 대기 동작만).
- `static/js/lab-studio.js` — 지금은 `data-engine === 'plate'` 면 `lab-plate.js`, 아니면 `lab-scene.js` 를 불러와요. `'wizard'` → `lab-wizard.js` 분기를 추가하고, `plate` 전용 시작 처리(파일 끝 `if (root.dataset.engine === 'plate')`)를 마법사 장면에도 적용해요.

**품질·성능**
- 움직임은 한 번에 한 마법(지금 단계)만. 화면 밖이거나 '움직임 정지'를 누르면 멈춰요(기존 `visible`·`paused` 처리). `prefers-reduced-motion` 이면 정지 장면만.
- 장면 자산 합계 1.5MB 이하(포스터는 oxipng·pngquant 로 줄여요). 마법 시트는 첫 화면 뒤에 늦게 받아요.
- 확대해도 번지지 않게 `image-rendering: pixelated`(이미 `lab-v2.css` 에 있어요).
- CSP: 외부 CDN·인라인 스크립트 금지. 모듈은 `static/js/` 에서 nonce 붙은 `lab-studio.js` 가 불러와요.

**완료 기준**
- 로컬에서 `layout.json` 을 넣으면 `/lab/` 무대가 마법사 장면으로 바뀌고, 지운 상태에서는 기존 입체 연구실이 그대로 떠요(테스트 `office.test_v2_pipeline.PublicLabPageTests`).
- 라이브 단계를 바꿔 가며(`office/live.py` 의 `mark('check', 'checker')` 등, 또는 `logs/office_live.json` 직접 작성) 해당 연구원의 마법이 재생되는지 PC·모바일 캡처로 확인.
- 연구원 이름 버튼·회의 요약 재생·확대/축소가 그대로 동작.
- 크레딧: 저장소 `docs/` 또는 이 문서에 "마법 효과 pixelfx(MIT, patch-gg)" 출처를 남겨요.

### I. 공개 대기 칼럼 — 탁자 위에 떠오르는 주문서 (Codex, 2026-12-01 완료)

심사·승인을 마친 칼럼이 **공개 대기**(ColumnDraft `ready`)에 있으면, 탁자 가운데 고정 주문서(양피지) 대신
**완성된 주문서가 탁자 위로 떠올라 둥둥 떠 있는 움직이는 픽셀 주문서**로 바꿔요. 독자가 "다음 글이 준비됐다"를
장면에서 바로 알아보게 하는 연출이에요. 공개 대기가 없으면 지금처럼 탁자 위에 놓인 주문서예요.

탁자 오른쪽 위에 떠 있는 주문서는 한 장과 겹친 두 장을 각각 10프레임으로 그렸어요. 두 시트 변형이 들어간 PNG와 JSON은 합계 약 6KB예요. 발행 연출 중에 공개 대기 수가 줄면 기존 주문서를 끝까지 보여 주고, 연출이 끝나면 공개 상태를 다시 조회해요.

**데이터 — 이미 준비돼 있어요(Claude, 2026-12-01)**
`GET /lab/state.json`(`office:state`, lab-studio.js 가 60초마다 읽는 응답)에 `ready` 가 생겼어요.
```json
"ready": {"count": 2, "next_at": "2026-12-01T10:00:00+09:00",
          "items": [{"topic": "HRD", "publish_at": "2026-12-01T10:00:00+09:00"}, {"topic": "HRD", "publish_at": "…"}]}
```
- `count` 공개 대기 편수(0이면 떠 있는 주문서 없음), `next_at` 가장 이른 공개 예정 시각(없으면 `null`), `items` 최대 5개(`topic`: HRD·데이터분석·프로그래밍·연재).
- **제목·본문은 일부러 내보내지 않아요**(공개 전 원고). 그림·이름표에도 제목을 쓰지 마세요.
- 함수 `office.views._ready_columns`, 테스트 `office.test_v2_pipeline.PublicLabPageTests.test_state_exposes_ready_columns_without_titles`. 백엔드는 더 바꿀 필요 없어요.

**그림 — 떠 있는 주문서 스프라이트**
- `static/img/lab/wizard/scroll-float.png` + `scroll-float.json`(Aseprite 형식, pixelfx `--sheet` 와 같은 구조: `frames[].frame`·`duration`, `meta.pixelfx.loop=true`).
- 원본 해상도로 그려요(장면 `pixelScale` 4 기준, 지금 탁자 주문서 42×28 과 비슷한 크기 — 떠오른 모습이라 약간 커도 돼요). 장면과 같은 팔레트(밤 인디고·양피지·인디고 마법 빛, 33색 계열). 새 강조색 없이.
- 연출 아이디어(하나의 끊김 없는 반복, 8~12프레임, 1.2~2초):
  - 주문서가 펼쳐진 채 위아래로 1~2픽셀씩 천천히 떠오르고 가라앉음(정수 픽셀 단위로만 움직여 번지지 않게).
  - 편집장의 승인 인장(밀랍 봉인)이 찍혀 있음 — 공개 대기 = 심사·승인을 마쳤다는 뜻.
  - 둘레를 도는 작은 인디고 반짝임 2~3개, 아래 탁자에 옅은 빛 그림자(마법진 빛).
  - pixelfx 의 `arcane` 계열 반짝임·고리 효과를 겹쳐 써도 좋아요(구운 시트만 커밋, MIT 출처는 이미 `docs/lab-wizard-pixelfx-LICENSE.txt`).
- 두 편 이상이면 주문서를 늘어놓지 말고 **한 장 + 작은 겹침 표시**(뒤에 살짝 비치는 두 번째 장) 정도로만. 편수 숫자는 그림이 아니라 아래 글자로 보여 줘요.

**장면 코드 — `static/js/lab-wizard.js`, `static/js/lab-studio.js`**
- 지금 탁자 주문서는 `paintRoom()` 에서 `props.png` 의 (0,0,42,28) 조각을 `layout.paper` 위치에 그려요. 공개 대기가 있으면 이 자리에 `scroll-float` 프레임을 그리고, `layout.json` 에 `paperFloat` 위치(떠오른 높이)를 더해요.
- `lab-studio.js` 의 `loadState()` 가 `state` 를 받은 뒤 `scene?.setReady?.(state.ready)` 를 불러 주고, 장면은 `setReady({count, next_at})` 로 상태만 기억해요(인터페이스 추가, 다른 엔진(plate)은 이 메서드가 없어도 되게 `?.`).
- 우선순위: 제작이 진행 중이면(`live.state === 'running'`) 지금처럼 그 단계의 마법이 탁자 주문서 자리에서 돌고, 떠 있는 주문서는 그 위 공중(`paperFloat`)에 그대로 떠 있어요 — 새 원고를 만드는 중에도 "이미 준비된 글"이 함께 보여요. `publish` 마법(창밖으로 날아가는 두루마리)이 끝난 뒤 다음 상태 읽기에서 `count` 가 줄면 떠 있는 주문서도 사라지거나 다음 편으로 바뀌어요.
- 글자: 장면 위 HTML 층(`#lab-labels`)이나 무대 상태줄에 **"공개를 기다리는 칼럼 2편 · 오늘 10:00 공개"**처럼 짧게. 시각 표기는 `next_at` 으로(오늘/내일 + 시:분, 없으면 "공개 준비 완료"). 화면 읽기 프로그램용으로는 `#lab-scene-note` 문장에 같은 내용을 넣고, 1분마다 바뀌지 않으면 다시 읽히지 않게(같은 문장이면 갱신 안 함).
- `prefers-reduced-motion`·'움직임 정지': 떠오른 첫 프레임 한 장으로 고정(빛·반짝임 정지). 화면 밖이면 멈춤(기존 `visible`).
- 정지 포스터(`poster.png`)는 바꾸지 않아요 — 스크립트가 뜬 뒤 상태에 따라 그려요.

**완료 기준**
- 로컬에서 원고 하나를 `ready`(+미래 `publish_at`)로 만들면 탁자 위 주문서가 떠오르고, `hold`·`published` 로 바꾸면 다음 상태 읽기(60초, 또는 새로고침) 뒤 원래 놓인 주문서로 돌아와요. PC·모바일 캡처(정지 프레임 + 움직이는 상태 GIF 또는 연속 캡처).
- 제작 진행 중(`logs/office_live.json` 에 `running`)과 공개 대기가 겹칠 때 둘 다 보이고 서로 가리지 않아요.
- 응답·그림·글자 어디에도 공개 전 제목이 나오지 않아요.
- 추가 자산 30KB 이하, `office.test_v2_pipeline` 통과.

### J. 장면 생동감 — 쉬는 동안에도 살아 있는 연구실 (Codex, 2026-12-01 완료)

운영자 요청: 인물이 둥둥 떠 있고, 촛불이 켜졌다 꺼지고, 달이 떠 있고, 책이 하나씩 빠져나와 떠다니는 식으로
**장면이 죽어 있다고 느끼지 않게** 해 주세요.

배경 소품은 `room-base.png`와 `ambient` 시트로 분리했어요. 장면에 들어온 뒤 보이는 시간만 8fps 이하의 단일 루프로 세고, 쉬는 상태에서만 책·촛불·부엉이 이벤트를 한 번에 하나씩 재생해요. 주문서와 작업자가 없는 정지 상태는 포스터를 사용해요.

**검토 결과 — 지금 왜 멈춰 보이나 (Claude, `lab-wizard.js`·자산 확인)**
1. 제작이 돌지 않을 때(일주일 대부분 — 칼럼 제작은 주 3회, 회당 1~2시간) `idle()` 이 캔버스를 비우고 정지 포스터만 보여요.
   움직임은 4.6초마다 창에 1픽셀 반짝임 하나뿐이에요. 방문자 대부분이 이 상태를 봐요.
2. 촛불 불꽃·달·별·책이 `room.png` 배경에 구워져 있어 따로 움직일 수 없어요.
3. 인물 스프라이트(`people/<키>.png`) 맨 아래에 발밑 그림자 타원이 함께 그려져 있어요. 인물만 띄우면 그림자도 같이 떠요.
4. 캔버스는 원본 해상도 384×256(×4 확대)이라 매 틱 장면 전체를 다시 그려도 비용이 작아요 — 상시 저속 루프가 가능해요.

**움직일 것**

| 요소 | 움직임 | 주기·폭(원본 픽셀 기준) |
|---|---|---|
| 인물 8명 | 발밑 그림자는 바닥에 그대로, 몸만 살짝 떠올랐다 내려옴(공중 부양) | 0↔1~2px, 2.4~3.4초, 사람마다 위상 다르게. 지금 일하는 연구원은 기존 작업 동작이 우선 |
| 촛불 5개 | 불꽃 3~4프레임 불규칙 일렁임 + 바닥 빛 반경이 같이 흔들림 | 상시. 가끔(20~45초 무작위) 한 개가 꺼져 연기 한 줄 → 1~2초 뒤 다시 켜짐 |
| 달 | 창 안에서 천천히 떠오르고 가라앉음, 달무리 밝기 2단계 숨쉬기 | 1px, 6~8초 |
| 창밖 별 | 3~5개 무작위 반짝임 | 각자 3~9초 |
| 책장 | 책 한 권이 빠져나와 떠서 살짝 기울며 머물다 제자리로. 빠진 자리는 어두운 틈 | 20~45초에 한 번, 떠 있는 시간 4~6초, **한 번에 한 권** |
| 천장 별자리 원 | 별자리 점 2~3개가 순서대로 깜박 | 10초 주기 |
| 바닥 마법진 | 가장자리 점이 아주 느리게 도는 느낌(3프레임 순환) | 3~4초 |
| 부엉이(원고 점검기) | 쉬는 동안 가끔 눈 깜박·고개 돌림 | 25~40초 |

탁자 위 주문서는 그대로 두고, 공개 대기일 때만 I절의 떠 있는 주문서를 써요.

**연출 원칙**
- **라이브 단계 마법이 주인공이에요.** 제작이 진행 중(`running`)이면 배경 움직임은 폭·밝기를 낮추고 눈에 띄는 사건(책 빠지기·촛불 꺼짐)은 쉬어요.
- **눈에 띄는 사건은 한 번에 하나.** 책 빠지기·촛불 꺼짐·부엉이 고개 돌림은 공용 스케줄러에서 겹치지 않게 차례로 일으켜요.
- **같은 박자 금지.** 인물·별·촛불의 주기와 위상을 제각각(무작위, 시드 고정 가능)으로 — 전원이 같이 오르내리면 오히려 기계적으로 보여요.
- **정수 픽셀 이동만**, 보간·흐림 없음, 그리기 8fps 상한(픽셀아트 느낌 + 배터리).
- **의미를 꾸미지 않기.** 배경 움직임이 "누가 지금 일하는 중"으로 읽히면 안 돼요 — 작업 자세·마법 빛은 실제 라이브 단계에만.

**자산·구조**
- `room.png` → `room-base.png`(불꽃·달·별·떠다닐 책·바닥 빛을 뺀 배경) + `ambient.png`/`ambient.json`(태그별 프레임: `candle-flicker`·`candle-out`·`smoke`·`moon`·`halo`·`star`·`book-<n>`·`gap-<n>`·`owl-blink`·`owl-turn`·`sigil`·`ring`).
  `poster.png` 는 같은 기준(모든 촛불 켜짐·책 제자리·첫 프레임)으로 다시 구워 정지 화면과 움직이는 첫 화면이 똑같게 해요.
- `people/<키>.png` 에서 발밑 그림자를 떼어 내요. 그림자는 바닥(`room-base` 또는 `ambient` 의 `shadow` 조각)에 고정.
- `layout.json` 에 `ambient` 좌표를 더해요: `candles[]`·`moon`·`stars[]`·`books[]`(책장 칸 위치 + 떠오를 목표 위치)·`sigil`·`ring`.
- 추가 자산 40KB 이하. 팔레트는 기존 33색 계열 그대로.

**엔진 — `static/js/lab-wizard.js`**
- `idle()` 의 "캔버스 비우기 + 창 반짝임"을 **저속 상시 루프**로 바꿔요. 매 틱: 배경 → 배경 움직임 → 그림자 → 인물(띄우기) → 탁자 주문서·부엉이 → (진행 중이면) 단계 마법 → (공개 대기면) 떠 있는 주문서.
- 지금의 `play()` 와 **하나의 스케줄러**(`sequence`·`timer`)로 합쳐 루프가 두 개 겹치지 않게 해요. 사건 시각은 `performance.now()` 기준.
- 멈추는 조건은 기존 `updateMotion()` 그대로: '움직임 정지'·`prefers-reduced-motion`(정지 상태 = 포스터와 같은 그림), 화면 밖(`inView`), 탭 숨김(`visible`). 이 셋에서 틱이 0이어야 해요.
- 5초 넘게 스스로 움직이는 화면이라 '움직임 정지' 버튼이 쉬는 동안에도 켜져 있어야 해요(WCAG 2.2.2). 지금 마법사 장면은 장면이 뜨면 켜져요 — 유지.
- 이름표(`#lab-labels`)는 인물이 1~2px 떠도 따라 흔들리지 않게 고정.

**성능 기준**
- 데스크톱·중급 모바일에서 DevTools Performance 10초 기록 시 장면 루프의 메인 스레드 사용 2% 이하.
- 화면 밖·탭 숨김·움직임 정지에서 그리기 0회.
- 로컬 DevTools 10초 기록에서 장면 그리기 시간은 PC 24.4ms(0.24%), 모바일 에뮬레이션(CPU 4배 제한) 84.3ms(0.84%)였어요. 정지·화면 밖·탭 숨김에서 반복 그리기가 멈추는 것도 확인했어요.

**완료 기준**
- 쉬는 상태(`logs/office_live.json` 에 `idle`)에서 30초 녹화(GIF 또는 연속 캡처)로 인물·촛불·달·별·책 움직임 확인, 눈에 띄는 사건이 동시에 두 개 일어나지 않음.
- 제작 진행 중에는 해당 단계 마법이 가장 눈에 띄고 배경은 잦아듦.
- 움직임 정지·동작 줄이기에서 완전 정지, 그 그림이 `poster.png` 와 같음.
- 연구원 선택·확대/축소·회의 요약·공개 대기 주문서(I절)가 그대로 동작, PC·모바일 캡처.
- `office.test_v2_pipeline` 통과.

### K. 지금 일하는 연구원 — 윤곽을 따라 도는 파란 오라 (Codex, 2026-12-01 완료)

운영자 요청: 실제로 작업 중인 연구원에게는 **몸 윤곽을 따라 파란색 오라 픽셀 효과**를 넣어 주세요.
J절과 같은 그리기 루프(`paintRoom()`)에 들어가므로 J절 작업과 함께 해요.

실행 중인 연구원의 자세별 알파를 처음 쓸 때 읽어 두 겹의 윤곽을 계산해요. 움직임을 멈추면 고정 윤곽으로 현재 작업자를 표시해요. 오라용 이미지 자산은 0개예요.

**누구에게 — 실제 작업 중일 때만**
- 조건: 라이브 상태 `live.state === 'running'` 이고 `live.agent` 가 그 연구원일 때. 지금 `paintRoom(assets, working, …)` 의 `working` 이 바로 그 값이에요.
- 한 번에 한 명뿐이에요. `waiting`·`done`·`idle`, 회의 요약 재생의 발언자 강조, 연구원 선택(이름 버튼)에는 오라를 쓰지 않아요 — 오라 = "지금 실제로 일하는 중"이라는 뜻을 지켜요.

**모양 — 윤곽을 따라가는 픽셀 오라**
- 스프라이트(`people/<키>.png`, 칸 52×57, 대기·작업 2프레임)의 **불투명 픽셀 바로 바깥 픽셀**을 윤곽으로 써요(상하좌우 4방향 이웃). 그림을 새로 그리지 말고 알파에서 계산해요.
- 두 겹: 안쪽 1px `#a5b4fc`(밝은 인디고), 바깥 1px `#6366f1` 반투명. 장면의 마법 빛과 같은 인디고 계열 — 사이트 강조색이 인디고 하나라 '파란색'은 이 계열로 표현해요(새 파란색·하늘색을 들이지 않아요).
- 움직임: 윤곽 픽셀 중 켜지는 무늬가 틱마다 한 칸씩 돌아가며(체크무늬·점선 이동) 에너지가 윤곽을 타고 흐르는 느낌. 어깨·모자 끝에서 1~2픽셀 불씨가 위로 2~4px 떠올랐다 사라짐(동시에 최대 2개).
- **발밑 그림자에는 오라를 두르지 않아요.** J절에서 그림자를 떼어 내면 자연스럽게 해결돼요. 그 전이라면 스프라이트 맨 아래 그림자 줄(약 6행)을 윤곽 계산에서 빼요.
- 인물이 작업 자세(2번째 프레임)로 바뀌면 그 프레임의 윤곽을 써요. J절의 공중 부양으로 몸이 1~2px 뜨면 오라도 같이 떠요(같은 좌표).

**구현 메모**
- 윤곽 마스크는 연구원·프레임마다 처음 한 번만 계산해 `Map` 에 캐시(오프스크린 캔버스 `getImageData`). 매 틱 계산하지 않아요.
- 그리는 순서: 그림자 → 오라 바깥 겹 → 인물 → 오라 안쪽 겹(몸 가장자리 위로 1px 걸치지 않게, 바깥 픽셀에만) → 단계 마법.
- 8fps 상한, 정수 픽셀만, 화면 밖·탭 숨김이면 그리지 않음(J절 루프와 같음).
- '움직임 정지'·`prefers-reduced-motion`: 오라는 **보이되 멈춘 상태**(윤곽 전체 고정 표시, 불씨 없음). 누가 일하는지는 정보라서 감추지 않아요. 같은 정보가 상태줄 글자(`#lab-studio-status`)에도 있어요.

**완료 기준**
- `logs/office_live.json` 의 `agent` 를 바꿔 가며(예: `{"step": "check", "state": "running", "agent": "checker", …}`) 그 연구원에게만 오라가 생기고, `idle`·`done`·`waiting` 에서는 사라짐.
- 오라가 발밑 그림자를 두르지 않음, 확대(×2.2)해도 윤곽이 1px 격자에 맞음.
- 움직임 정지·동작 줄이기에서 오라가 멈춘 채 보임.
- PC·모바일 캡처(확대 장면 1장 포함), `office.test_v2_pipeline` 통과, 추가 자산 0(코드로 계산).

## 4. 지킬 것

- 디자인 토큰은 `static/css/premium.css`(액센트 #4f46e5). `variables.css`·`themes.css` 는 로드되지 않는 파일이에요. 연구실 검수 화면 CSS 는 `static/css/admin-office-review.css`.
- PC 템플릿은 `base.html`, 모바일은 `templates/office/mobile/` + `base_mobile.html`. 원고 카드는 모바일에서도 확인.
- CSP enforce: 인라인 이벤트 핸들러 금지, `<script>` 에 nonce. CSS·JS 링크는 `?v={{ STATIC_VERSION }}`.
- 기존 테스트가 화면 문구를 확인해요(예: '수정 요청 반영 결과', '기존 원고 유지', '미채택 보완본 보기'). 문구를 바꾸면 테스트도 함께.
- `{% url 'community:…' %}` 네임스페이스(pybo 금지), 폼은 `{% csrf_token %}`.
- 백엔드 판정(`office/autopilot.py`, `office/lint.py`, `office/revision_requests.py`, `office/review_protocol.py`)은 바꾸지 않아요. 바꿔야 할 이유가 보이면 메모로 남겨 주세요.

## 5. 검증

```bash
python manage.py check
python scripts/test_groups.py            # 바뀐 파일 묶음 + 보안
python manage.py test office.test_v2_pipeline office.test_revision_requests
```
- 화면은 로컬 runserver + 관리자 로그인으로 PC·모바일(CDP 모바일 에뮬레이션) 캡처. 자동 보완 상태는 `JobRequest(requested_via='autopilot')` 를 직접 만들어 확인할 수 있어요.
- 배포는 웹 코드(views·템플릿·CSS)라 `collectstatic` + `systemctl restart mysite` 한 번(5분 3회 제한, 재시작 전 `pgrep -af "manage.py office_"` 로 진행 중 연구실 작업 확인).

## 6. 열린 질문 (운영자 확인 필요)

- 자동 보완 회차가 운영자 화면 알림(메일)을 몇 번 보낼지 — 지금은 멈출 때 한 번(예약 공개 원고만).
- 성과 지표 카드를 공개 연구실 페이지에도 낼지 — 지금은 관리 화면 전용으로 설계했어요.
