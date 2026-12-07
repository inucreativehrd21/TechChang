import io
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from common.management.commands.backup_db import Command


@override_settings(
    BACKUP_AGE_RECIPIENTS='',
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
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
