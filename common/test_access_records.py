from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import RequestFactory, TestCase

from common.audit import record
from common.models import AccessRecord
from common.services.account import withdraw

User = get_user_model()


class AccessRecordTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.actor = User.objects.create_user('audit-operator', is_superuser=True, is_staff=True)
        cls.member = User.objects.create_user('audit-member')

    def setUp(self):
        self.request = RequestFactory().get('/common/admin/users/?q=member@example.com',
                                            HTTP_X_FORWARDED_FOR='192.0.2.1, 192.0.2.2')
        self.request.user = self.actor

    def test_records_actor_target_and_only_explicit_details(self):
        record(self.request, AccessRecord.Action.RANK_CHANGE, target=self.member, before='regular', after='member')
        event = AccessRecord.objects.get()
        self.assertEqual((event.actor, event.actor_name), (self.actor, 'audit-operator'))
        self.assertEqual((event.target_user, event.target_label), (self.member, 'audit-member'))
        self.assertEqual(event.ip, '192.0.2.2')
        self.assertEqual(event.action, AccessRecord.Action.RANK_CHANGE)
        self.assertEqual(event.path, '/common/admin/users/')
        self.assertEqual(event.detail, {'before': 'regular', 'after': 'member'})

    def test_snapshots_survive_account_withdrawal_and_deletion(self):
        event = record(self.request, AccessRecord.Action.USER_VIEW, target=self.member)
        withdraw(self.actor)
        self.member.delete()
        event.refresh_from_db()
        self.assertTrue(event.actor.get_username().startswith('withdrawn_'))
        self.assertEqual(event.actor_name, 'audit-operator')
        self.assertIsNone(event.target_user)
        self.assertEqual(event.target_label, 'audit-member')
        self.actor.delete()
        event.refresh_from_db()
        self.assertIsNone(event.actor)
        self.assertEqual(event.actor_name, 'audit-operator')

    def test_write_failure_keeps_request_usable_without_logging_error_details(self):
        with patch.object(AccessRecord.objects, 'create', side_effect=IntegrityError('private@example.com')):
            with self.assertLogs('common.audit', level='ERROR') as logs:
                self.assertIsNone(record(self.request, AccessRecord.Action.USER_VIEW, target=self.member))
        self.assertEqual(logs.output, ['ERROR:common.audit:접근 기록을 저장하지 못했어요.'])
        self.assertFalse(AccessRecord.objects.exists())
        self.assertTrue(User.objects.filter(pk=self.member.pk).exists())

    def test_django_admin_only_allows_reading(self):
        event = record(self.request, AccessRecord.Action.USER_LIST)
        model_admin = admin.site._registry[AccessRecord]
        self.assertTrue(model_admin.has_view_permission(self.request, event))
        self.assertFalse(model_admin.has_add_permission(self.request))
        self.assertFalse(model_admin.has_change_permission(self.request, event))
        self.assertFalse(model_admin.has_delete_permission(self.request, event))
        self.assertIsNone(model_admin.actions)
