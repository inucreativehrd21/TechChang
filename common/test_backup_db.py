import io
import os
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from common.management.commands.backup_db import Command


@override_settings(
    BACKUP_AGE_RECIPIENTS='',
    BACKUP_UPLOAD_URL='',
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
@patch.dict(os.environ, {'DJANGO_ADMIN_EMAIL': ''})
class BackupDatabaseTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.destination = Path(directory.name)
        self.stdout = io.StringIO()
        self.stderr = io.StringIO()
        for method in ('_backup_mysql', '_backup_sqlite'):
            dump = patch.object(Command, method, side_effect=self.write_dump)
            dump.start()
            self.addCleanup(dump.stop)

    def backup(self, **options):
        call_command('backup_db', dest=str(self.destination), stdout=self.stdout, stderr=self.stderr, **options)

    @staticmethod
    def write_dump(db_config, directory, timestamp):
        backup = directory / f'db_{timestamp}.sql.gz'
        backup.write_bytes(b'plaintext')
        return backup, 'db_*.sql.gz'

    def write_encrypted_file(self, command, **kwargs):
        self.assertEqual(Path(command[-1]).read_bytes(), b'plaintext')
        Path(command[-2]).write_bytes(b'ciphertext')

    @override_settings(BACKUP_AGE_RECIPIENTS=' age1first , ,age1second ')
    @patch('common.management.commands.backup_db.subprocess.run')
    def test_encrypts_before_publishing_and_attaches_only_ciphertext(self, run):
        run.side_effect = self.write_encrypted_file
        self.backup(email='backup@example.com')

        saved, = self.destination.iterdir()
        command = run.call_args.args[0]
        self.assertEqual(command[:-2], ['age', '-r', 'age1first', '-r', 'age1second', '-o'])
        self.assertTrue(run.call_args.kwargs['check'])
        self.assertGreater(run.call_args.kwargs['timeout'], 0)
        self.assertEqual(saved.name, Path(command[-2]).name)
        self.assertEqual(saved.read_bytes(), b'ciphertext')
        self.assertEqual(mail.outbox[0].attachments[0][:2], (saved.name, b'ciphertext'))

    @override_settings(BACKUP_AGE_RECIPIENTS='age1first')
    @patch('common.management.commands.backup_db.subprocess.run')
    def test_encryption_failure_cleans_up_plaintext_and_partial_ciphertext(self, run):
        def fail(command, **kwargs):
            self.write_encrypted_file(command, **kwargs)
            raise subprocess.CalledProcessError(1, command)

        run.side_effect = fail
        with self.assertRaisesMessage(CommandError, '암호화에 실패했어요'):
            self.backup(email='backup@example.com')
        self.assertEqual(list(self.destination.iterdir()), [])
        self.assertEqual(mail.outbox, [])

    @patch('common.management.commands.backup_db.subprocess.run')
    def test_without_recipient_saves_plaintext_and_sends_notice_only(self, run):
        self.backup(email='backup@example.com')

        saved, = self.destination.iterdir()
        self.assertEqual(saved.read_bytes(), b'plaintext')
        self.assertIn('암호화 키가 없어 평문으로 저장했어요', self.stderr.getvalue())
        self.assertIn('첨부를 생략했어요', mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].attachments, [])
        run.assert_not_called()

    @override_settings(BACKUP_AGE_RECIPIENTS='age1first')
    @patch('common.management.commands.backup_db.subprocess.run')
    def test_retention_counts_legacy_and_encrypted_backups_together(self, run):
        run.side_effect = self.write_encrypted_file
        for name in ('db_old.sql.gz', 'db_old.sql.gz.age'):
            backup = self.destination / name
            backup.touch()
            os.utime(backup, (1_700_000_000, 1_700_000_000))
        unrelated = self.destination / 'media_old.tar.gz.age'
        unrelated.touch()

        self.backup(keep=1)
        self.assertEqual({path.name for path in self.destination.iterdir()} - {unrelated.name},
                         {next(self.destination.glob('db_*.sql.gz.age')).name})
        self.assertTrue(unrelated.exists())

    @override_settings(
        BACKUP_AGE_RECIPIENTS='age1first',
        BACKUP_UPLOAD_URL='https://storage.example.com/p/private-key/o/',
    )
    @patch('common.management.commands.backup_db.urlopen')
    @patch('common.management.commands.backup_db.subprocess.run')
    def test_uploads_ciphertext_as_put(self, run, urlopen):
        run.side_effect = self.write_encrypted_file

        def check_request(request, *, timeout):
            filename = next(self.destination.glob('*.age')).name
            self.assertEqual(request.full_url, settings.BACKUP_UPLOAD_URL + filename)
            self.assertEqual(request.get_method(), 'PUT')
            self.assertEqual(request.get_header('Content-length'), str(len(b'ciphertext')))
            self.assertEqual(request.data.read(), b'ciphertext')
            self.assertEqual(timeout, 120)
            return urlopen.return_value

        urlopen.side_effect = check_request
        self.backup(upload=True)
        urlopen.assert_called_once()
        self.assertNotIn(settings.BACKUP_UPLOAD_URL, self.stdout.getvalue())

    @patch('common.management.commands.backup_db.urlopen')
    def test_skips_upload_without_url(self, urlopen):
        self.backup(upload=True)
        urlopen.assert_not_called()
        self.assertIn('업로드 주소가 없어 건너뛰었어요', self.stdout.getvalue())

    @override_settings(BACKUP_UPLOAD_URL='https://storage.example.com/p/private-key/o/')
    @patch('common.management.commands.backup_db.urlopen')
    def test_refuses_to_upload_plaintext(self, urlopen):
        with self.assertRaisesMessage(CommandError, '암호화되지 않은'):
            self.backup(upload=True)
        urlopen.assert_not_called()

    @override_settings(
        BACKUP_AGE_RECIPIENTS='age1first',
        BACKUP_UPLOAD_URL='https://storage.example.com/p/private-key/o/',
    )
    @patch('common.management.commands.backup_db.urlopen')
    @patch('common.management.commands.backup_db.subprocess.run')
    def test_failed_upload_keeps_ciphertext_and_notifies_without_url(self, run, urlopen):
        run.side_effect = self.write_encrypted_file
        urlopen.side_effect = OSError(settings.BACKUP_UPLOAD_URL)
        with patch.dict(os.environ, {'DJANGO_ADMIN_EMAIL': 'operator@example.com'}):
            with self.assertRaisesMessage(CommandError, '백업 업로드에 실패했어요') as caught:
                self.backup(upload=True, keep=0)
        saved, = self.destination.iterdir()
        self.assertEqual(saved.read_bytes(), b'ciphertext')
        self.assertEqual(mail.outbox[0].to, ['operator@example.com'])
        for output in (str(caught.exception), self.stdout.getvalue(), self.stderr.getvalue(), mail.outbox[0].body):
            self.assertNotIn(settings.BACKUP_UPLOAD_URL, output)

    @override_settings(BACKUP_AGE_RECIPIENTS='age1first')
    @patch('common.management.commands.backup_db.subprocess.run')
    def test_notifies_operator_when_encryption_fails(self, run):
        run.side_effect = FileNotFoundError
        with patch.dict(os.environ, {'DJANGO_ADMIN_EMAIL': 'operator@example.com'}):
            with self.assertRaisesMessage(CommandError, '암호화에 실패했어요'):
                self.backup()
        self.assertEqual(mail.outbox[0].to, ['operator@example.com'])
        self.assertIn('암호화에 실패했어요', mail.outbox[0].body)

    @override_settings(
        BACKUP_AGE_RECIPIENTS='age1first',
        BACKUP_UPLOAD_URL='https://storage.example.com/p/private-key/o/',
    )
    @patch('common.management.commands.backup_db.urlopen')
    @patch('common.management.commands.backup_db.subprocess.run')
    def test_media_archive_reuses_encryption_and_upload(self, run, urlopen):
        def encrypt_archive(command, **kwargs):
            with tarfile.open(command[-1], mode='r:gz') as archive:
                with archive.extractfile('media/questions/attachment.txt') as upload:
                    self.assertEqual(upload.read(), b'attachment')
            Path(command[-2]).write_bytes(b'ciphertext')

        run.side_effect = encrypt_archive
        with TemporaryDirectory() as media:
            uploads = Path(media) / 'questions'
            uploads.mkdir()
            (uploads / 'attachment.txt').write_bytes(b'attachment')
            with override_settings(MEDIA_ROOT=media):
                self.backup(media=True, upload=True)

        saved, = self.destination.iterdir()
        self.assertTrue(saved.name.startswith('media_'))
        self.assertTrue(saved.name.endswith('.tar.gz.age'))
        self.assertEqual(saved.read_bytes(), b'ciphertext')
        self.assertEqual(urlopen.call_args.args[0].full_url, settings.BACKUP_UPLOAD_URL + saved.name)

    def test_media_backup_requires_encryption_key(self):
        with self.assertRaisesMessage(CommandError, '암호화 키를 설정해야 해요'):
            self.backup(media=True, upload=True)
        self.assertEqual(list(self.destination.iterdir()), [])


class MySQLDumpCredentialTests(SimpleTestCase):
    def test_password_goes_to_option_file_not_command_line(self):
        seen = {}

        def fake_run(cmd, **kwargs):
            seen['cmd'] = cmd
            option = next(arg for arg in cmd if arg.startswith('--defaults-extra-file='))
            seen['path'] = Path(option.split('=', 1)[1])
            seen['cnf'] = seen['path'].read_text(encoding='utf-8')
            return subprocess.CompletedProcess(cmd, 0, stdout=b'-- dump', stderr=b'')

        with TemporaryDirectory() as directory, patch('subprocess.run', side_effect=fake_run):
            backup, _ = Command()._backup_mysql(
                {'NAME': 'techchang', 'USER': 'app', 'PASSWORD': r'p"a\ss', 'HOST': '127.0.0.1', 'PORT': 3306},
                Path(directory), '20261210_0300',
            )
            self.assertTrue(backup.exists())

        self.assertFalse(any('p"a' in arg for arg in seen['cmd']))
        self.assertTrue(seen['cmd'][1].startswith('--defaults-extra-file='))
        self.assertIn(r'password="p\"a\\ss"', seen['cnf'])
        self.assertIn('user="app"', seen['cnf'])
        self.assertFalse(seen['path'].exists())
