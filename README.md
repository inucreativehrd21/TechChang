# TechChang (테크창)

Q&A 커뮤니티, 브라우저 게임, 회원 포트폴리오, AI 가상 연구실을 한데 모은 Django 플랫폼이에요.

**운영 사이트: [techchang.com](https://techchang.com)**

![Python](https://img.shields.io/badge/Python-3.12+-3776AB)
![Django](https://img.shields.io/badge/Django-5.2-092E20)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3)
[![CI](https://github.com/inucreativehrd21/TechChang/actions/workflows/ci.yml/badge.svg)](https://github.com/inucreativehrd21/TechChang/actions/workflows/ci.yml)

[주요 기능](#주요-기능) · [기술 스택](#기술-스택) · [빠른 시작](#빠른-시작) · [프로젝트 구조](#프로젝트-구조) · [개발](#개발) · [배포](#배포) · [문서](#문서)

---

## 주요 기능

### 커뮤니티

| 기능 | 내용 |
|------|------|
| Q&A 게시판 | 질문·답변·댓글, 추천, 카테고리 보드, 파일 첨부 |
| 칼럼 | 연구실 칼럼과 연재 시리즈, 칼럼 지도(`/map/`), 주간 뉴스레터(`/newsletter/`) |
| 포트폴리오 | 빌더 또는 HTML 업로드, 관리자 승인제 공개, 커피챗 |
| 회원 | 카카오·Google 로그인, 선택형 2단계 인증, 포인트·랭킹·이모티콘, 방명록 |

### 게임 센터 (`/games/`)

| 게임 | 내용 |
|------|------|
| 야구선수 키우기 정식 | 사이트 활동으로 훈련하고 시간대마다 경기를 치르는 리그 |
| 야구선수 키우기 라이트 | 로그인 없이 고등학교부터 은퇴까지 한 판 커리어 |
| 야구선수 키우기 익스트림 | 성장 폭이 큰 별도 커리어·순위 (`ROOKIE_EXTREME_ENABLED`) |
| 테크창 삼국지 | 영지 짓기, 장수 육성, 병사를 나눠 싸우는 전역, 삼영전과 대장전, 천하도 채팅 |
| 숫자야구 · 2048 · 지뢰찾기 | 퍼즐 게임과 리더보드 |

### AI 가상 연구실 (`/lab/`)

AI 연구원 8명이 회의에서 주제를 정하고, 집필 → 검증 → 평론 → 심사를 거쳐 칼럼을 예약 공개해요.
Claude Code 구독 CLI를 먼저 쓰고 사용량 한도 때만 Codex 구독으로 전환하며, 유료 API는 차단해요.
자세한 동작은 [연구실 통합 인계](docs/lab/lab-handoff.md)에 있어요.

### 운영·관리

- 관리자 대시보드: 사용자·게임·포트폴리오·IP 차단·접근 기록·이용 의견
- 서버 모니터링과 로그 리포트, 방문자 리포트(Google Search Console 연동)
- 모바일 전용 템플릿(User-Agent + 쿠키 감지)

---

## 기술 스택

| 영역 | 사용 기술 |
|------|-----------|
| Backend | Python 3.12+, Django 5.2, django-allauth |
| Database | MySQL 8 (운영), SQLite3 (로컬·CI) |
| Frontend | Django Templates, Bootstrap 5.3, Vanilla JavaScript |
| AI | Claude Code CLI, Codex CLI |
| 서버 | Ubuntu 24.04 (OCI, aarch64), Nginx, Gunicorn, systemd |
| CI·감시 | GitHub Actions (테스트, MySQL 검사, 의존성 감사, 5분 간격 상태 점검) |

---

## 빠른 시작

```bash
git clone https://github.com/inucreativehrd21/TechChang.git
cd TechChang

python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux · macOS

pip install -r requirements.txt
cp .env.example .env           # DJANGO_SECRET_KEY 는 반드시 채워요

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver     # http://127.0.0.1:8000
```

### 주요 환경변수

전체 목록과 설명은 [.env.example](.env.example)에 있어요.

| 변수 | 설명 |
|------|------|
| `DJANGO_SECRET_KEY` | 필수 |
| `DEBUG` | 개발 `True`, 운영 `False` |
| `DJANGO_ALLOWED_HOSTS` | 허용 호스트 |
| `DJANGO_DB_ENGINE` | 운영은 `mysql`, 비우면 SQLite |
| `CLAUDE_BACKEND` · `AI_FALLBACK_BACKEND` | 구독 CLI 사용(`cli`)과 폴백(`codex_cli`) |
| `KAKAO_*` · `GOOGLE_*` | 소셜 로그인 |

---

## 프로젝트 구조

```
TechChang/
├── config/          # 설정(settings/base · local · prod), 루트 URL
├── common/          # 인증·프로필·관리자·보안 미들웨어·AI 호출
├── community/       # Q&A, 게임(rookie_* · samguk*), 포트폴리오
├── office/          # AI 가상 연구실
├── schedule/        # 일정 앱 (아직 사이트에 연결하지 않았어요)
├── templates/       # PC(base.html)·모바일(base_mobile.html, mobile/) 템플릿
├── static/          # CSS, JavaScript, 글꼴, 이미지
├── scripts/         # 테스트 묶음 실행
├── deploy/          # nginx 설정, systemd 유닛
├── docs/            # ops · lab · rookie · samguk
├── gunicorn.conf.py
├── requirements.txt        # 공통 의존성
├── requirements-prod.txt   # 운영 추가 의존성
└── manage.py
```

> URL·템플릿 네임스페이스는 `community`예요. 예전 이름 `pybo`는 새 코드에서 쓰지 않아요.

---

## 개발

```bash
python manage.py check                     # 커밋 전 필수
python scripts/test_groups.py              # 바뀐 파일 관련 묶음 + 보안 (느린 테스트 제외)
python scripts/test_groups.py all --slow   # 전체, CI 와 같음
```

---

## 배포

기존 서버는 아래 순서로 갱신해요. `check`가 실패하면 재시작하지 않고, CI가 실패한 커밋은 배포하지 않아요.

```bash
cd ~/projects/mysite && git pull origin main
~/venvs/mysite/bin/pip install -r requirements-prod.txt
export DJANGO_SETTINGS_MODULE=config.settings.prod
~/venvs/mysite/bin/python3 manage.py migrate
~/venvs/mysite/bin/python3 manage.py collectstatic --noinput
~/venvs/mysite/bin/python3 manage.py check && sudo systemctl restart mysite && systemctl is-active mysite
```

새 서버 구축, cron, 백업·복원, 트러블슈팅은 [운영 배포 안내](docs/ops/deployment.md)를 봐요.

---

## 보안

- HTTPS·HSTS, nonce 기반 CSP, CSRF·XSS·SQL Injection 방어
- 로그인 실패 제한, 요청 속도 제한, IP 차단, 관리자 2단계 인증
- 업로드 파일 검증, HTML 새니타이즈, 비공개 미디어 권한 확인
- 비밀값은 `.env`로 관리하며 저장소에 넣지 않아요

---

## 문서

| 분류 | 문서 |
|------|------|
| 운영 | [배포](docs/ops/deployment.md) · [백업 복구](docs/ops/backup-restore.md) · [사고 대응](docs/ops/incident-response.md) · [비공개 미디어](docs/ops/private-media-access.md) · [방문자 집계](docs/ops/visitor-counting.md) |
| 계정·AI | [소셜 로그인](docs/ops/social-login-setup.md) · [2단계 인증](docs/ops/member-2fa-design.md) · [포트폴리오 주소](docs/ops/portfolio-public-addresses.md) · [구독 폴백](docs/ops/codex-subscription-fallback.md) |
| 연구실 | [통합 인계](docs/lab/lab-handoff.md) · [코드 격리 실행 설계안](docs/lab/lab-code-sandbox-design.md) · [뉴스레터 디자인](docs/lab/newsletter-design.md) |
| 야구선수 키우기 | [밸런스](docs/rookie/rookie-balance-v2.md) · [MLB 계약](docs/rookie/rookie-mlb-contracts.md) · [경기 환경](docs/rookie/rookie-environment.md) · [시리즈 전광판](docs/rookie/rookie-series-board.md) · [특성 기획안](docs/rookie/rookie-traits-proposal.md) · [정식 모드 기획](docs/rookie/rookie-full-remake-proposal.md) · [4시즌 계획](docs/rookie/rookie-season4-plan.md) · [이미지 제작 기록](docs/rookie/art/) |
| 삼국지 | [규칙서](docs/samguk/samguk-remake.md) · [전투 규칙](docs/samguk/samguk-melee.md) · [장수 패시브](docs/samguk/samguk-passives.md) · [대집결](docs/samguk/samguk-rally.md) · 개편 전 기록: [매일 모드](docs/samguk/samguk-design.md), [전역](docs/samguk/samguk-campaign.md), [천하도와 영지전](docs/samguk/samguk-social-war.md), [장수 스킬](docs/samguk/samguk-skills-97.md), [일기토](docs/samguk/samguk-duel-v9.md) |
| 일정 앱 | [schedule/README.md](schedule/README.md) |

---

## 개발자

**문승현 (Moon Seunghyun)** · 인천대학교 창의인재개발학과 / 컴퓨터공학부 · seunghyunmoon55@gmail.com

개인 프로젝트예요.
