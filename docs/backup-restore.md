# 암호화 백업 복구 절차

운영자 PC의 격리 환경에서 연습해요. 운영 배포와 같은 코드 버전, MySQL 버전과 백업 시간을 기록해요. 운영자 권한으로 OCI에서 백업을 내려받고, age 개인키는 운영자 PC의 보관 위치에서 사용해요. 백업 업로드용 사전 인증 주소는 업로드 권한으로 발급해요. [OCI 사전 인증 요청 권한](https://docs.oracle.com/en-us/iaas/Content/Object/Tasks/usingpreauthenticatedrequests.htm)

## 1. 격리 환경 준비

로컬 Docker 컨텍스트와 별도의 저장소 체크아웃을 사용해요. 코드에는 복구용 설정만 넣고 운영 `.env`는 가져오지 않아요. 아래 예시는 Bash에서 실행해요. 프로젝트 의존성과 MySQL 드라이버를 설치한 로컬 가상환경을 사용해요.

```bash
set -o pipefail
umask 077
read -r -s -p '복구용 임시 MySQL 비밀번호: ' MYSQL_ROOT_PASSWORD
printf '\n'
export MYSQL_ROOT_PASSWORD
export MYSQL_PASSWORD="$MYSQL_ROOT_PASSWORD"
docker run --detach --rm --name techchang-restore \
  --publish 127.0.0.1:13306:3306 \
  --env MYSQL_ROOT_PASSWORD --env MYSQL_PASSWORD \
  --env MYSQL_DATABASE=techchang --env MYSQL_USER=restore_app mysql:8.0
docker exec techchang-restore sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h 127.0.0.1 -u restore_app techchang -e "SELECT 1"'
```

마지막 명령이 연결에 실패하면 MySQL 초기화가 끝난 뒤 다시 실행해요. 연결이 성공하면 복원을 시작해요.

## 2. DB 백업 복호화와 복원

복구할 파일과 키의 경로를 로컬에서 지정해요. 먼저 복호화 결과가 정상 gzip인지 검사한 뒤, 평문 덤프 파일을 만들지 않고 MySQL에 전달해요. 각 명령이 성공했을 때 다음 단계로 넘어가요.

```bash
AGE_KEY_FILE='/path/to/offline-backup.key'
DB_ARCHIVE='/path/to/db_backup.sql.gz.age'

age -d -i "$AGE_KEY_FILE" "$DB_ARCHIVE" | gzip -t
age -d -i "$AGE_KEY_FILE" "$DB_ARCHIVE" | gzip -dc | \
  docker exec -i techchang-restore sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -u root techchang'
```

파이프라인 중 오류가 나면 복원 시도를 실패로 기록해요. 원인을 확인한 후 새 복구용 컨테이너에 다시 복원해요.

## 3. Django와 업로드 파일 검증

```bash
export DJANGO_SETTINGS_MODULE=config.settings.local
export DJANGO_DB_ENGINE=mysql DJANGO_DB_NAME=techchang DJANGO_DB_USER=restore_app
export DJANGO_DB_HOST=127.0.0.1 DJANGO_DB_PORT=13306
export DJANGO_DB_PASSWORD="$MYSQL_PASSWORD"

python3 manage.py check
python3 manage.py migrate --check
```

두 검사가 통과하면 `python3 manage.py runserver 127.0.0.1:8000`으로 로컬 앱을 띄워요. 복구용 계정으로 로그인하고, 공개 글과 권한이 제한된 글을 각각 확인해요. 복구용 계정이 백업에 없다면 복원본에서만 만들어 검증해요. 운영 메일·OAuth·예약 작업은 사용하지 않아요.

DB와 미디어의 백업 시각이 다르면 그 차이를 기록해요. 로컬 앱을 중지하고 같은 터미널에서 미디어 아카이브를 확인해요.

```bash
MEDIA_ARCHIVE='/path/to/media_backup.tar.gz.age'
MEDIA_RESTORE_DIR="$(mktemp -d)"
age -d -i "$AGE_KEY_FILE" "$MEDIA_ARCHIVE" | tar -tvzf -
```

목록의 파일과 링크 대상이 `media/` 아래에 있는지 확인한 뒤 빈 복구 디렉터리에 풀어요.

```bash
age -d -i "$AGE_KEY_FILE" "$MEDIA_ARCHIVE" | \
  tar --no-same-owner --no-same-permissions -xzf - -C "$MEDIA_RESTORE_DIR"
```

선택한 첨부 파일이 DB의 상대 경로와 일치하는지 확인해요. 운영에서는 [비공개 미디어 접근제어](private-media-access.md) 절차로 Nginx의 권한 확인을 검증해요.

## 4. 리허설 기록과 정리

| 항목 | 기록 |
|---|---|
| 리허설 날짜와 코드 버전 | |
| DB 백업 시각 / 미디어 백업 시각 | |
| 내려받기 시작 / 복원 완료 / 서비스 검증 완료 (KST) | |
| 내려받기부터 검증 완료까지 걸린 시간 | |
| `check` / 로그인 / 게시글 조회 / 첨부 권한 결과 | |
| 실패와 재시도, 다음 조치 | |

리허설 후 로컬 앱을 중지하고 `docker stop techchang-restore`로 복구용 컨테이너를 종료해요. 복구용 디렉터리와 복원한 파일을 운영자 보관 절차에 따라 정리해요. 기록에는 실제 회원 정보와 키를 넣지 않아요.
