"""
SQLite/MySQL DB 자동 백업 명령어

사용법:
  python manage.py backup_db                          # 기본 (최근 7개 보관)
  python manage.py backup_db --keep 4                 # 최근 4개 보관
  python manage.py backup_db --dest /backups          # 저장 경로 지정
  python manage.py backup_db --email admin@example.com  # 암호화 백업 이메일 전송
  python manage.py backup_db --upload                    # 암호화 백업을 OCI에 업로드
  python manage.py backup_db --media --upload            # 업로드 파일을 압축·암호화해 보관

cron 예시:
  0 3 * * *   ... backup_db --keep 7          # 매일 로컬 백업
  0 3 * * 1   ... backup_db --keep 4 --email admin@example.com  # 주간 + 이메일
"""
import gzip
import os
import shutil
import subprocess
import tarfile
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory, mkstemp
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail import EmailMessage
from django.core.management.base import BaseCommand, CommandError

from .send_log_report import mask_personal


class Command(BaseCommand):
    help = 'DB 또는 업로드 파일을 백업하고 오래된 백업을 정리해요.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--keep', type=int, default=7,
            help='보관할 백업 수 (기본: 7개)'
        )
        parser.add_argument(
            '--dest', type=str, default='',
            help='백업 저장 디렉토리 (기본: 프로젝트 루트/backups/)'
        )
        parser.add_argument(
            '--email', type=str, default='',
            help='백업 파일을 이메일로 전송할 주소'
        )
        parser.add_argument(
            '--upload', action='store_true',
            help='암호화된 백업 파일을 OCI Object Storage에 업로드해요.'
        )
        parser.add_argument(
            '--media', action='store_true',
            help='DB 대신 업로드 파일을 암호화해서 백업해요.'
        )

    def handle(self, *args, **options):
        keep = options['keep']
        email_to = options['email']
        media = options['media']
        recipients = [key.strip() for key in settings.BACKUP_AGE_RECIPIENTS.split(',') if key.strip()]
        if media and not recipients:
            raise CommandError('업로드 파일을 백업하려면 암호화 키를 설정해야 해요.')

        backup_dir = Path(options['dest']) if options['dest'] else Path(settings.BASE_DIR) / 'backups'
        backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        db_config = settings.DATABASES['default']

        # 덤프와 암호화가 끝난 파일만 보관 경로에 공개하고 중간 파일은 정리해요.
        with TemporaryDirectory(prefix='.backup-', dir=backup_dir) as work_dir:
            if media:
                backup_file, pattern = self._backup_media(Path(work_dir), timestamp)
            elif 'mysql' in db_config['ENGINE']:
                backup_file, pattern = self._backup_mysql(db_config, Path(work_dir), timestamp)
            else:
                backup_file, pattern = self._backup_sqlite(db_config, Path(work_dir), timestamp)
            if backup_file is None:
                return
            if recipients:
                backup_file = self._encrypt_backup(backup_file, recipients)
            backup_file.chmod(0o600)
            backup_file = backup_file.replace(backup_dir / backup_file.name)

        if not recipients:
            self.stderr.write(self.style.WARNING('암호화 키가 없어 평문으로 저장했어요.'))
        size_kb = backup_file.stat().st_size // 1024
        self.stdout.write(
            self.style.SUCCESS(
                f'[{datetime.now():%Y-%m-%d %H:%M}] 백업 완료: {backup_file.name} ({size_kb} KB)'
            )
        )

        if email_to:
            self._send_email(email_to, backup_file, size_kb, encrypted=bool(recipients))

        if options['upload']:
            self._upload_backup(backup_file)

        self._prune_backups(backup_dir, pattern, keep)

    def _prune_backups(self, backup_dir, pattern, keep):
        backups = sorted(
            (*backup_dir.glob(pattern), *backup_dir.glob(f'{pattern}.age')),
            key=lambda path: (path.stat().st_mtime, path.name),
            reverse=True,
        )
        removed = 0
        for old in backups[keep:]:
            old.unlink(missing_ok=True)
            removed += 1

        if removed:
            self.stdout.write(f'오래된 백업 {removed}개 삭제 (최근 {keep}개 보관)')

        self.stdout.write(f'현재 백업 수: {min(len(backups), keep)}개 → {backup_dir}')

    def _encrypt_backup(self, backup_file, recipients):
        encrypted_file = backup_file.with_name(f'{backup_file.name}.age')
        command = ['age']
        for recipient in recipients:
            command.extend(['-r', recipient])
        command.extend(['-o', str(encrypted_file), str(backup_file)])
        try:
            subprocess.run(command, check=True, timeout=600, capture_output=True)
        except (OSError, subprocess.SubprocessError):
            message = '백업 파일 암호화에 실패했어요.'
            self._notify_failure(message)
            raise CommandError(message) from None
        backup_file.unlink()
        return encrypted_file

    def _upload_backup(self, backup_file):
        upload_url = settings.BACKUP_UPLOAD_URL.strip()
        if not upload_url:
            self.stdout.write('업로드 주소가 없어 건너뛰었어요.')
            return

        if backup_file.suffix != '.age':
            message = '암호화되지 않은 백업 파일은 업로드할 수 없어요.'
            self._notify_failure(message)
            raise CommandError(message)

        try:
            parsed_url = urlsplit(upload_url)
            if (parsed_url.scheme != 'https' or not parsed_url.hostname
                    or not upload_url.endswith('/') or parsed_url.query or parsed_url.fragment):
                raise ValueError
            with backup_file.open('rb') as data:
                request = Request(
                    upload_url + backup_file.name,
                    data=data,
                    headers={
                        'Content-Type': 'application/octet-stream',
                        'Content-Length': str(os.fstat(data.fileno()).st_size),
                    },
                    method='PUT',
                )
                with urlopen(request, timeout=120):
                    pass
        except (OSError, ValueError, HTTPException):
            # OCI 사전 인증 URL은 예외 메시지에도 포함될 수 있어요.
            message = '백업 업로드에 실패했어요. 서버에 백업 파일을 보관했어요.'
            self._notify_failure(message)
            raise CommandError(message) from None

        self.stdout.write(self.style.SUCCESS('암호화된 백업을 OCI에 올렸어요.'))

    def _notify_failure(self, message):
        recipient = os.environ.get('DJANGO_ADMIN_EMAIL', '').strip()
        if not recipient:
            return
        try:
            EmailMessage(
                subject='[TechChang] 백업 실패',
                body=mask_personal(message),
                to=[recipient],
            ).send()
        except Exception:
            self.stderr.write(self.style.ERROR('백업 실패 안내 메일을 보내지 못했어요.'))

    def _backup_mysql(self, db_config, backup_dir, timestamp):
        """mysqldump로 MySQL 백업 (gzip 압축)"""
        backup_file = backup_dir / f'db_{timestamp}.sql.gz'
        name = db_config.get('NAME', '')
        user = db_config.get('USER', '')
        password = db_config.get('PASSWORD', '')
        host = db_config.get('HOST', '127.0.0.1')
        port = str(db_config.get('PORT', '3306'))

        def quoted(value):
            return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"') + '"'

        try:
            # 명령행 인자는 같은 서버의 다른 계정도 ps 로 읽어요. 접속 정보는 소유자만 읽는(mkstemp=0600) 임시 파일로 넘겨요.
            fd, cnf_path = mkstemp(suffix='.cnf')
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as cnf:
                    cnf.write(f'[client]\nuser={quoted(user)}\npassword={quoted(password)}\n'
                              f'host={quoted(host)}\nport={port}\n')
                dump_cmd = [
                    'mysqldump',
                    f'--defaults-extra-file={cnf_path}',  # mysqldump 규칙상 첫 옵션이어야 해요
                    '--single-transaction',
                    '--routines',
                    '--triggers',
                    name,
                ]
                result = subprocess.run(dump_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            finally:
                os.unlink(cnf_path)
            if result.returncode != 0:
                self.stderr.write(self.style.ERROR(f'mysqldump 오류: {result.stderr.decode()}'))
                return None, None

            with gzip.open(backup_file, 'wb') as f_out:
                f_out.write(result.stdout)

            return backup_file, 'db_*.sql.gz'
        except Exception as e:
            self.stderr.write(self.style.ERROR(f'MySQL 백업 실패: {e}'))
            return None, None

    def _backup_sqlite(self, db_config, backup_dir, timestamp):
        """SQLite 파일 복사"""
        db_path = db_config.get('NAME', '')
        if not db_path or not Path(db_path).exists():
            self.stderr.write(self.style.ERROR(f'DB 파일을 찾을 수 없습니다: {db_path}'))
            return None, None

        backup_file = backup_dir / f'db_{timestamp}.sqlite3'
        shutil.copyfile(db_path, backup_file)
        return backup_file, 'db_*.sqlite3'

    def _backup_media(self, directory, timestamp):
        media_root = Path(settings.MEDIA_ROOT).resolve()
        if not media_root.is_dir():
            raise CommandError('업로드 파일 디렉터리를 찾을 수 없어요.')
        if directory.resolve().is_relative_to(media_root):
            raise CommandError('백업 저장 디렉터리는 업로드 파일 디렉터리 밖에 두어야 해요.')

        backup_file = directory / f'media_{timestamp}.tar.gz'
        try:
            with tarfile.open(backup_file, mode='w:gz') as archive:
                archive.add(media_root, arcname='media')
        except (OSError, tarfile.TarError):
            raise CommandError('업로드 파일을 압축하지 못했어요.') from None
        return backup_file, 'media_*.tar.gz'

    def _send_email(self, email_to, backup_file, size_kb, *, encrypted):
        now = datetime.now()
        subject = f'[TechChang] 주간 백업 - {now:%Y-%m-%d}'
        body = '암호화 키 미설정으로 첨부를 생략했어요.'
        if encrypted:
            body = (
                f'TechChang 주간 백업 파일을 첨부했어요.\n\n'
                f'- 날짜: {now:%Y-%m-%d %H:%M}\n'
                f'- 파일: {backup_file.name}\n'
                f'- 크기: {size_kb} KB'
            )
        try:
            msg = EmailMessage(
                subject=subject,
                body=mask_personal(body),
                to=[email_to],
            )
            if encrypted:
                msg.attach_file(str(backup_file))
            msg.send()
            self.stdout.write(self.style.SUCCESS('백업 이메일을 보냈어요.'))
        except Exception:
            self.stderr.write(self.style.ERROR('백업 이메일을 보내지 못했어요.'))
