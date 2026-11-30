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
