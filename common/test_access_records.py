import time
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache, caches
from django.core.management import call_command
from django.db import IntegrityError
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from community.media_auth import media_authorization
from community.models import Category, PortfolioCollection, Question
from common.audit import record
from common.models import AccessRecord, BlockedIP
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


class AdminAccessRecordTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = User.objects.create_user('record-admin', is_superuser=True, is_staff=True)
        cls.member = User.objects.create_user('record-member', email='lookup@example.com')
        cls.collection = PortfolioCollection.objects.create(
            user=cls.member, portfolio_name='검토 대기', slug='ready-to-review',
        )

    def setUp(self):
        cache.clear()
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0'
        with patch('common.signals.record'):
            self.client.force_login(self.operator)
        session = self.client.session
        session['admin_otp_until'] = time.time() + 60
        session['admin_otp_ip'] = '127.0.0.1'
        session.save()

    def event(self, action, count):
        self.assertEqual(AccessRecord.objects.count(), count)
        event = AccessRecord.objects.get(action=action)
        self.assertEqual(event.actor, self.operator)
        return event

    def test_user_search_and_detail(self):
        response = self.client.get(reverse('common:admin_user_list'), {'search': 'lookup@example.com'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.event(AccessRecord.Action.USER_LIST, 1).detail,
                         {'has_query': True, 'result_count': 1})
        response = self.client.get(reverse('common:admin_user_detail', args=[self.member.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.event(AccessRecord.Action.USER_VIEW, 2).target_user, self.member)

    def test_rank_active_and_user_edit(self):
        response = self.client.post(reverse('common:admin_change_rank', args=[self.member.pk]), {'rank': 'member'})
        self.assertTrue(response.json()['success'])
        self.assertEqual(self.event(AccessRecord.Action.RANK_CHANGE, 1).detail,
                         {'before': 'regular', 'after': 'member'})
        response = self.client.post(reverse('common:admin_toggle_active', args=[self.member.pk]))
        self.assertTrue(response.json()['success'])
        self.assertEqual(self.event(AccessRecord.Action.ACTIVE_CHANGE, 2).detail, {'active': False})
        response = self.client.post(reverse('common:admin_user_detail', args=[self.member.pk]),
                                    {'email': 'changed@example.com', 'is_staff': 'on'})
        self.assertEqual(response.status_code, 302)
        edit = self.event(AccessRecord.Action.PRIVILEGE_CHANGE, 3)
        self.assertIn('email', edit.detail['fields'])
        self.assertEqual((edit.detail['staff_before'], edit.detail['staff_after']), (False, True))
        self.assertNotIn('changed@example.com', str(edit.detail))

    def test_block_and_unblock(self):
        response = self.client.post(reverse('common:admin_block_ip'),
                                    {'ip_address': '192.0.2.32', 'reason': '비공개 판단 근거'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.event(AccessRecord.Action.IP_BLOCK, 1).target_label, '192.0.2.32')
        blocked = BlockedIP.objects.get(ip_address='192.0.2.32')
        response = self.client.post(reverse('common:admin_unblock_ip', args=[blocked.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.event(AccessRecord.Action.IP_UNBLOCK, 2).target_label, '192.0.2.32')

    def test_portfolio_approve_and_reject(self):
        for action_name, action, count in (
            ('admin_portfolio_approve', AccessRecord.Action.PORTFOLIO_APPROVE, 1),
            ('admin_portfolio_reject', AccessRecord.Action.PORTFOLIO_REJECT, 2),
        ):
            response = self.client.post(reverse(f'common:{action_name}', args=['collection', self.collection.pk]),
                                        {'reason': '비공개 검토 내용'})
            self.assertEqual(response.status_code, 302)
            event = self.event(action, count)
            self.assertEqual(event.target_user, self.member)
            self.assertEqual(event.detail, {'kind': 'collection', 'object_id': self.collection.pk})

    def test_admin_otp_failure_and_success(self):
        session = self.client.session
        session.pop('admin_otp_until', None)
        session['admin_otp_pending'] = {'code': '123456', 'exp': time.time() + 60, 'ip': '127.0.0.1'}
        session.save()
        url = reverse('common:admin_otp')
        self.assertEqual(self.client.post(url, {'code': '654321'}).status_code, 302)
        self.assertEqual(self.event(AccessRecord.Action.ADMIN_OTP_FAILURE, 1).detail, {'reason': 'bad_code'})
        self.assertEqual(self.client.post(url, {'code': '123456'}).status_code, 302)
        self.assertEqual(self.event(AccessRecord.Action.ADMIN_OTP_SUCCESS, 2).detail, {})

    def test_django_admin_user_and_profile_reads(self):
        for model, object_id, query, list_action, view_action in (
            ('auth_user', self.member.pk, 'lookup@example.com',
             AccessRecord.Action.USER_LIST, AccessRecord.Action.USER_VIEW),
            ('common_profile', self.member.profile.pk, self.member.username,
             AccessRecord.Action.PROFILE_LIST, AccessRecord.Action.PROFILE_VIEW),
        ):
            with self.subTest(model=model):
                response = self.client.get(reverse(f'admin:{model}_changelist'), {'q': query})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(AccessRecord.objects.get(action=list_action).detail,
                                 {'has_query': True, 'result_count': 1})
                response = self.client.get(reverse(f'admin:{model}_change', args=[object_id]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(AccessRecord.objects.get(action=view_action).target_user, self.member)
        self.assertEqual(AccessRecord.objects.count(), 4)


class PrivateMediaAccessRecordTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user('media-staff', is_staff=True)
        cls.owner = User.objects.create_user('private-owner')
        cls.other = User.objects.create_user('ordinary-reader')
        cls.category = Category.objects.create(name='문의')
        for owner, filename in ((cls.owner, 'ordinary.pdf'), (cls.staff, 'staff.pdf')):
            Question.objects.create(
                author=owner, category=cls.category, subject='첨부 문의', content='본문',
                create_date=timezone.now(), file=f'question_files/{filename}',
            )

    def authorize(self, user, filename):
        request = RequestFactory().get('/media/_authorize/',
                                       HTTP_X_ORIGINAL_URI=f'/media/question_files/{filename}')
        request.user = user
        return media_authorization(request)

    def test_ordinary_request_and_staff_own_file_keep_existing_query_count(self):
        for user, filename, status in (
            (self.owner, 'ordinary.pdf', 204),
            (self.other, 'ordinary.pdf', 403),
            (self.staff, 'staff.pdf', 204),
        ):
            with self.subTest(user=user.username), self.assertNumQueries(1):
                self.assertEqual(self.authorize(user, filename).status_code, status)
        self.assertFalse(AccessRecord.objects.exists())

    def test_only_staff_read_of_another_members_private_file_is_recorded(self):
        self.assertEqual(self.authorize(self.staff, 'ordinary.pdf').status_code, 204)
        event = AccessRecord.objects.get()
        self.assertEqual((event.action, event.actor, event.target_user),
                         (AccessRecord.Action.PRIVATE_MEDIA_VIEW, self.staff, self.owner))
        self.assertEqual(event.detail['resource'], 'question')
        self.assertNotIn('ordinary.pdf', str(event.detail))

        self.category.name = '일반'
        self.category.save(update_fields=['name'])
        with self.assertNumQueries(1):
            self.assertEqual(self.authorize(self.staff, 'ordinary.pdf').status_code, 204)
        self.assertEqual(AccessRecord.objects.count(), 1)


class AccountEventTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.member = User.objects.create_user('login-member', password='member-password')
        cls.operator = User.objects.create_user('login-admin', password='admin-password', is_staff=True)
        profile = cls.member.profile
        profile.is_email_verified = True
        profile.save(update_fields=['is_email_verified'])

    def setUp(self):
        cache.clear()
        caches['throttle'].clear()
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0'

    def test_login_success_distinguishes_member_and_staff(self):
        for member, password, action in (
            (self.member, 'member-password', AccessRecord.Action.MEMBER_LOGIN),
            (self.operator, 'admin-password', AccessRecord.Action.ADMIN_LOGIN),
        ):
            with self.subTest(action=action):
                response = self.client.post(reverse('common:login'),
                                            {'username': member.username, 'password': password})
                self.assertEqual(response.status_code, 302)
                event = AccessRecord.objects.get(action=action)
                self.assertEqual((event.actor, event.actor_name, event.detail), (member, member.username, {}))
                self.client.logout()

    @patch('common.login_throttle.ACCOUNT_LIMIT', 2)
    def test_login_failures_and_first_lockout_record_only_username(self):
        credentials = {'username': self.member.username, 'password': 'private-test-password'}
        for status in (200, 200, 429):
            response = self.client.post(reverse('common:login'), credentials)
            self.assertEqual(response.status_code, status)
        self.assertEqual(AccessRecord.objects.filter(action=AccessRecord.Action.LOGIN_FAILURE).count(), 2)
        self.assertEqual(AccessRecord.objects.filter(action=AccessRecord.Action.LOGIN_BLOCKED).count(), 1)
        for event in AccessRecord.objects.all():
            self.assertIsNone(event.actor)
            self.assertEqual(event.actor_name, self.member.username)
            self.assertEqual(event.detail, {})

    def test_password_change_and_reset_completion(self):
        self.client.force_login(self.member)
        response = self.client.post(reverse('common:password_change'), {
            'old_password': 'member-password',
            'new_password1': 'sufficiently-long-new-password-27',
            'new_password2': 'sufficiently-long-new-password-27',
        })
        self.assertRedirects(response, reverse('common:password_change_done'), fetch_redirect_response=False)
        event = AccessRecord.objects.get(action=AccessRecord.Action.PASSWORD_CHANGE)
        self.assertEqual((event.actor, event.target_user, event.detail), (self.member, self.member, {}))

        self.client.logout()
        self.member.refresh_from_db()
        token = default_token_generator.make_token(self.member)
        confirmation = reverse('common:password_reset_confirm',
                               args=[urlsafe_base64_encode(force_bytes(self.member.pk)), token])
        response = self.client.get(confirmation)
        self.assertEqual(response.status_code, 302)
        response = self.client.post(response.url, {
            'new_password1': 'second-new-password-83',
            'new_password2': 'second-new-password-83',
        })
        self.assertRedirects(response, reverse('common:login'), fetch_redirect_response=False)
        event = AccessRecord.objects.get(action=AccessRecord.Action.PASSWORD_RESET)
        self.assertEqual((event.actor, event.target_user, event.detail), (self.member, self.member, {}))
        self.assertNotIn(token, event.path)

    def test_withdrawal_captures_the_username_once(self):
        withdraw(self.member)
        withdraw(self.member)
        event = AccessRecord.objects.get(action=AccessRecord.Action.ACCOUNT_WITHDRAW)
        self.assertEqual((event.actor_name, event.target_label), ('login-member', 'login-member'))


class AccessRecordScreenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('review-admin', is_staff=True, is_superuser=True)
        cls.member = User.objects.create_user('regular-member')

    def setUp(self):
        cache.clear()
        self.client = Client(enforce_csrf_checks=True, HTTP_USER_AGENT='Mozilla/5.0')
        self.client.force_login(self.admin)
        session = self.client.session
        session['admin_otp_until'] = time.time() + 60
        session['admin_otp_ip'] = '127.0.0.1'
        session.save()
        self.url = reverse('common:admin_access_records')

    def test_filters_and_hides_member_login_by_default(self):
        today = timezone.localdate()
        wanted = AccessRecord.objects.create(actor_name='review-admin', action=AccessRecord.Action.RANK_CHANGE)
        AccessRecord.objects.create(actor_name='review-admin', action=AccessRecord.Action.RANK_CHANGE,
                                    at=timezone.now() - timedelta(days=2))
        AccessRecord.objects.create(actor_name='another-admin', action=AccessRecord.Action.RANK_CHANGE)
        login = AccessRecord.objects.create(actor_name='regular-member', action=AccessRecord.Action.MEMBER_LOGIN)

        response = self.client.get(self.url)
        self.assertNotIn(login, response.context['page_obj'].object_list)
        self.assertIn('no-store', response['Cache-Control'])

        response = self.client.get(self.url, {'actor': 'review', 'action': AccessRecord.Action.RANK_CHANGE,
                                              'start': today.isoformat(), 'end': today.isoformat()})
        self.assertEqual(list(response.context['page_obj']), [wanted])
        response = self.client.get(self.url, {'action': AccessRecord.Action.MEMBER_LOGIN})
        self.assertEqual(list(response.context['page_obj']), [login])
        response = self.client.get(self.url, {'start': '2026-12-07', 'end': '2026-12-01'})
        self.assertIn('end', response.context['filters'].errors)
        self.assertEqual(list(response.context['page_obj']), [])

    def test_paginates_filtered_results_in_groups_of_fifty(self):
        AccessRecord.objects.bulk_create([
            AccessRecord(actor_name='lookup-admin', action=AccessRecord.Action.USER_VIEW)
            for _ in range(51)
        ])
        response = self.client.get(self.url, {'actor': 'lookup'})
        self.assertEqual(len(response.context['page_obj']), 50)
        self.assertContains(response, '?actor=lookup&amp;page=2')
        response = self.client.get(self.url, {'actor': 'lookup', 'page': 2})
        self.assertEqual(len(response.context['page_obj']), 1)

    def test_review_requires_post_and_csrf_and_displays_last_review(self):
        review_url = reverse('common:admin_mark_records_reviewed')
        self.assertEqual(self.client.get(review_url).status_code, 405)
        self.assertEqual(self.client.post(review_url).status_code, 403)
        self.client.get(self.url)
        token = self.client.cookies['csrftoken'].value
        self.assertRedirects(self.client.post(review_url, HTTP_X_CSRFTOKEN=token), self.url)
        event = AccessRecord.objects.get(action=AccessRecord.Action.RECORDS_REVIEWED)
        self.assertEqual(event.actor, self.admin)
        self.assertEqual(self.client.get(self.url).context['last_review'], event)

    def test_regular_member_cannot_view_or_mark_reviewed(self):
        profile = self.member.profile
        profile.is_email_verified = True
        profile.save(update_fields=['is_email_verified'])
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertEqual(Client().post(reverse('common:admin_mark_records_reviewed')).status_code, 302)
        self.assertFalse(AccessRecord.objects.filter(action=AccessRecord.Action.RECORDS_REVIEWED).exists())


class AccessRecordRetentionTests(TestCase):
    def test_dry_run_and_distinct_retention_cutoffs(self):
        now = timezone.now()
        actions = AccessRecord.Action
        for days, action in ((399, actions.USER_VIEW), (401, actions.USER_VIEW),
                             (1124, actions.RANK_CHANGE), (1126, actions.PRIVILEGE_CHANGE),
                             (1124, actions.ACTIVE_CHANGE)):
            AccessRecord.objects.create(at=now - timedelta(days=days), action=action)

        output = StringIO()
        call_command('purge_personal_data', dry_run=True, stdout=output)
        self.assertIn('접근 기록 2건 삭제 대상', output.getvalue())
        self.assertEqual(AccessRecord.objects.count(), 5)

        output = StringIO()
        call_command('purge_personal_data', stdout=output)
        self.assertIn('접근 기록 2건 삭제', output.getvalue())
        self.assertCountEqual(AccessRecord.objects.values_list('action', flat=True),
                              [actions.USER_VIEW, actions.RANK_CHANGE, actions.ACTIVE_CHANGE])
