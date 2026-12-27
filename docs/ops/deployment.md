# 운영 배포 안내

프로덕션은 **Ubuntu 24.04 (OCI, aarch64) + Nginx + Gunicorn(WSGI) + systemd + MySQL 8** 구성으로 운영합니다.

| 항목 | 경로 |
|------|------|
| 프로젝트 | `/home/ubuntu/projects/mysite` |
| 가상환경 | `/home/ubuntu/venvs/mysite` (프로젝트 밖) |
| 서비스 | `/etc/systemd/system/mysite.service` ([mysite.service](../../deploy/mysite.service)) — `ubuntu` 계정, `EnvironmentFile=.env`. 8000 포트는 [mysite.socket](../../deploy/mysite.socket) 이 잡아요 |
| Nginx | `/etc/nginx/sites-available/techchang` ([nginx.conf](../../deploy/nginx.conf)) |
| 로그 | `sudo journalctl -u mysite`, `logs/django.log`, `logs/gunicorn_*.log`, `/var/log/nginx/techchang_*.log` |
| 백업 | `backups/db_<ts>.sql.gz` (`manage.py backup_db`, cron 매일 03:00 / 주 1회 메일) |

## 기존 서버 코드 업데이트

```bash
cd ~/projects/mysite && git pull origin main
~/venvs/mysite/bin/pip install -r requirements-prod.txt
export DJANGO_SETTINGS_MODULE=config.settings.prod
~/venvs/mysite/bin/python3 manage.py migrate
~/venvs/mysite/bin/python3 manage.py collectstatic --noinput
~/venvs/mysite/bin/python3 manage.py check && sudo systemctl restart mysite && systemctl is-active mysite
```

> 재시작 전 `check` 를 꼭 돌립니다. 2026-11-16 01:20 URL 이 없는 뷰를 가리킨 커밋을 그대로 재시작해 gunicorn 이 4번 기동에 실패했고(약 40초 502), `check` 는 이 오류를 재시작 전에 잡습니다. CI(GitHub Actions)가 빨간불인 커밋은 배포하지 않습니다.

> 사이트를 멈춰 둘 때는 `sudo systemctl stop mysite.socket mysite` 예요. `mysite` 만 멈추면 다음 요청이 다시 깨워요.
> 기동에 계속 실패해 `start-limit` 에 걸리면 `sudo systemctl reset-failed mysite mysite.socket && sudo systemctl start mysite`.

> `staticfiles/` 는 `collectstatic` 산출물이므로 저장소에서 추적하지 않습니다(서버에서 생성).

## 새 서버 구축

> 아래 `deploy/nginx.conf`는 새 서버용 기준 설정이에요. 운영 중인 서버에는 직접 고친 값이 있을 수 있으니 그대로 덮어쓰지 말고 차이를 확인한 뒤 반영해요.

<details>
<summary><b>1) 인스턴스 & 시스템 패키지</b></summary>

Ubuntu 24.04 LTS, 2 vCPU / 4GB+ 권장. 방화벽 22/80/443 개방
(OCI 는 VCN 보안 목록 **과** 인스턴스 `iptables` 두 겹 — `sudo iptables -I INPUT 6 -p tcp -m state --state NEW --dport 80 -j ACCEPT` 등 + `sudo netfilter-persistent save`).

```bash
sudo timedatectl set-timezone Asia/Seoul       # crontab 시각 기준
sudo apt update && sudo apt install -y git curl rsync cron logrotate \
    python3 python3-venv python3-dev build-essential pkg-config \
    default-libmysqlclient-dev libjpeg-dev zlib1g-dev libmagic1 \
    mysql-server mysql-client nginx certbot python3-certbot-nginx
sudo usermod -aG adm,systemd-journal ubuntu    # send_log_report 가 nginx 로그·journalctl 읽음
sudo chmod o+x /home/ubuntu                    # 24.04 는 홈이 750 → nginx 가 static/media 접근 불가
```

> Ubuntu **Minimal** 이미지에는 `cron`/`logrotate` 가 없으니 반드시 설치.

</details>

<details>
<summary><b>2) MySQL</b></summary>

```bash
sudo mysql <<'SQL'
CREATE DATABASE techchang CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'techchang'@'localhost' IDENTIFIED BY '<비밀번호>';
CREATE USER 'techchang'@'127.0.0.1' IDENTIFIED BY '<비밀번호>';
GRANT ALL PRIVILEGES ON techchang.* TO 'techchang'@'localhost', 'techchang'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
# USE_TZ=True 환경에서 날짜 조회에 필요한 타임존 테이블
mysql_tzinfo_to_sql /usr/share/zoneinfo 2>/dev/null | sudo mysql -D mysql
```

</details>

<details>
<summary><b>3) 프로젝트 · 환경변수 · Django</b></summary>

```bash
mkdir -p ~/projects ~/venvs && cd ~/projects
git clone https://github.com/inucreativehrd21/TechChang.git mysite && cd mysite
python3 -m venv ~/venvs/mysite
~/venvs/mysite/bin/pip install --upgrade pip wheel
~/venvs/mysite/bin/pip install -r requirements-prod.txt      # mysqlclient 포함

cp .env.example .env && chmod 600 .env
# 사용할 수 있는 편집기로 .env를 설정해요. 저장소·채팅에 비밀값을 넣지 않아요.
#   DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS(도메인+서버 IP), DJANGO_DB_*(ENGINE=mysql),
#   이메일(DJANGO_EMAIL_*, DJANGO_ADMIN_EMAIL), Claude/Codex 구독 설정, KAKAO_*, GOOGLE_* 등
#   SECRET_KEY 생성: python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'

export DJANGO_SETTINGS_MODULE=config.settings.prod
~/venvs/mysite/bin/python3 manage.py check
~/venvs/mysite/bin/python3 manage.py migrate
~/venvs/mysite/bin/python3 manage.py collectstatic --noinput
~/venvs/mysite/bin/python3 manage.py createsuperuser        # 새 DB 일 때
```

기존 서버에서 옮기는 경우: `.env`, `media/`, `backups/`, `.env` 가 가리키는 외부 파일(GSC `token.json` 등)을 rsync 하고
최신 `backups/db_*.sql.gz` 를 복원합니다.
```bash
gunzip -c backups/db_YYYYMMDD_HHMMSS.sql.gz | mysql -u techchang -p techchang
~/venvs/mysite/bin/python3 manage.py migrate
```

</details>

<details>
<summary><b>4) Gunicorn(systemd) · Nginx · SSL</b></summary>

```bash
sudo cp deploy/mysite.service deploy/mysite.socket /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now mysite.socket mysite

sudo cp deploy/nginx.conf /etc/nginx/sites-available/techchang
sudo ln -sf /etc/nginx/sites-available/techchang /etc/nginx/sites-enabled/ && sudo rm -f /etc/nginx/sites-enabled/default
# 인증서가 아직 없으면 deploy/nginx.conf 의 443 블록 때문에 nginx -t 가 실패한다 →
# 먼저 80 만 있는 임시 설정으로 띄운 뒤 certbot 을 받거나, 기존 서버의 /etc/letsencrypt 를 rsync 로 가져온다.
sudo certbot --nginx -d techchang.com -d www.techchang.com
sudo nginx -t && sudo systemctl reload nginx
sudo certbot renew --dry-run
curl -sI https://techchang.com/media/question_files/x | head -1   # 403 이어야 해요. 404 나 200 이면 비공개 첨부가 열려 있어요
```

인증서 전에 IP 로 HTTP 검증이 필요하면 `.env` 에 `DJANGO_SECURE_SSL_REDIRECT=false` 를 잠시 두고(검증 후 삭제) 재시작합니다.
세션/CSRF 쿠키는 Secure 고정이라 HTTP 로는 로그인이 되지 않습니다.

</details>

<details>
<summary><b>5) cron (ubuntu 계정)</b></summary>

`crontab -e` — 경로는 절대경로, `%` 는 `\%` 로 이스케이프. 리포트 로그 `/var/log/techchang_report.log` 는 `sudo touch` 후 `chown ubuntu` 로 미리 생성.

```
0 3 * * *   cd /home/ubuntu/projects/mysite && /home/ubuntu/venvs/mysite/bin/python3 manage.py backup_db --keep 7 --dest /home/ubuntu/projects/mysite/backups >> /var/log/techchang_report.log 2>&1
30 3 * * 1  ... backup_db --keep 4 --dest ... --email <admin@example.com>
0 8 * * *   ... send_log_report --hours 24 --to <admin@example.com>
0 8 * * 1   ... send_log_report --hours 168 --to <admin@example.com>
30 8 * * 1  ... send_visitor_report --period weekly --to <admin@example.com>
0 9 1 * *   ... send_visitor_report --period monthly --to <admin@example.com>
0 20 * * 0  ... hold_meeting --email <admin@example.com>
# 칼럼: HRD 화 / 데이터 목 / 프로그래밍 토 10시 공개
0 13 * * 1  ... office_publish --topic hrd --prepare
0 22 * * 1  ... office_publish --topic hrd --prepare
0 4 * * 2   ... office_publish --topic hrd --prepare
0 10 * * 2  ... office_publish --topic hrd --if-missing
# data: 수 13·22시 / 목 04·10시, coding: 금 13·22시 / 토 04·10시
0 13 * * 0  ... auto_write_series --series auto --prepare
0 22 * * 0  ... auto_write_series --series auto --prepare
0 4 * * 1   ... auto_write_series --series auto --prepare
0 10 * * 1  ... auto_write_series --series auto --if-missing
*/10 * * * * ... office_release
0 10 * * 5  ... make_newsletter
10 0 * * *  ... rookie_daily
*/5 11-23 * * * ... rookie_tick      # 야구선수 키우기 정식: 시간대 경기(ROOKIE_FULL_SLOTS, 시즌 2부터)
15 3 * * *  ... purge_personal_data
```

</details>

<details>
<summary><b>운영 · 트러블슈팅</b></summary>

**로그 확인**
```bash
sudo journalctl -u mysite -n 50
sudo tail -f /var/log/nginx/techchang_error.log
tail -f ~/projects/mysite/logs/django.log
```

**DB 백업 / 복원 (MySQL)**
```bash
~/venvs/mysite/bin/python3 manage.py backup_db --keep 7          # backups/db_<ts>.sql.gz
gunzip -c backups/db_<ts>.sql.gz | mysql -u techchang -p techchang && ~/venvs/mysite/bin/python3 manage.py migrate
```

| 증상 | 점검 |
|------|------|
| 502 Bad Gateway | `systemctl status mysite` → 재시작, `journalctl -u mysite -n 50` |
| 정적/미디어 403·404 | `collectstatic --noinput`, `ls -ld /home/ubuntu` 가 `o+x` 인지, nginx `alias` 경로 |
| 빈 사이트(데이터 없음) | `.env` 에 `DJANGO_DB_ENGINE=mysql` 누락 → SQLite 로 기동됨 |
| `Error loading MySQLdb` | `pip install -r requirements-prod.txt` (mysqlclient) + apt 빌드 의존성 |
| 400 Bad Request | `.env` `DJANGO_ALLOWED_HOSTS` 에 도메인/IP 누락 |
| CSRF 에러 | prod.py `SECURE_PROXY_SSL_HEADER`, nginx `X-Forwarded-Proto` |
| 마이그레이션 에러 | `python manage.py showmigrations` 로 상태 확인 |

**보안 체크리스트** — `.env` gitignore 포함·600 권한 · `DEBUG=False` · 강력한 `SECRET_KEY` · `ALLOWED_HOSTS` 설정 · SSL 적용 · SSH 키 인증 · 정기 백업.

</details>
