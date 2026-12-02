"""회원 댓글 정리 메일(send_comment_report) — 누구를 빼는지, 글별로 묶는지, 사용자 입력이 HTML 로 새지 않는지."""
from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from community.models import Answer, Category, Comment, Question


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', SITE_BASE_URL='https://example.test')
class CommentReportTests(TestCase):
    def setUp(self):
        now = timezone.now()
        board, _ = Category.objects.get_or_create(name='자유게시판')
        self.member = User.objects.create_user('member1', password='x')
        staff = User.objects.create_user('staff1', password='x', is_staff=True)
        bot = User.objects.create_user('techchang연구팀', password='x')
        gone = User.objects.create_user('withdrawn_42', password='x')

        def post(subject, deleted=False):
            return Question.objects.create(author=self.member, category=board, subject=subject, content='본문',
                                           create_date=now, is_deleted=deleted)

        self.open, self.other, removed = post('열린 글'), post('다른 글'), post('지운 글', deleted=True)
        answer = Answer.objects.create(author=staff, question=self.open, content='답변', create_date=now)

        def comment(author, text, *, question=None, answer=None, ago=timedelta(hours=1)):
            return Comment.objects.create(author=author, content=text, question=question, answer=answer,
                                          create_date=now - ago)

        comment(self.member, '<script>alert(1)</script> 좋은 글이에요', question=self.open)
        comment(self.member, '답변 고마워요', answer=answer)
        comment(self.member, '두 번째 글 댓글', question=self.other)
        comment(self.member, '오래된 댓글', question=self.open, ago=timedelta(days=10))
        comment(staff, '운영진 댓글', question=self.open)
        comment(bot, '봇 댓글', question=self.open)
        comment(gone, '탈퇴 회원 댓글', question=self.open)
        comment(self.member, '지운 글 댓글', question=removed)
        # 회원이 글 아래 쓰는 글은 Answer 다(2026-12-02: 서버 리포트 '오늘 답변 5'가 메일에선 0건이던 원인)
        Answer.objects.create(author=self.member, question=self.other, content='회원 답변이에요', create_date=now - timedelta(hours=2))
        Answer.objects.create(author=self.member, question=self.other, content='AI 답변', create_date=now, is_ai=True)
        Answer.objects.create(author=self.member, question=self.other, content='지운 답변', create_date=now, is_deleted=True)

    def test_groups_member_comments_and_escapes_html(self):
        call_command('send_comment_report', '--to', 'ops@example.test', stdout=StringIO())
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertIn('(4건)', message.subject)
        text, html = message.body, message.alternatives[0][0]
        for hidden in ('운영진 댓글', '봇 댓글', '탈퇴 회원 댓글', '지운 글 댓글', '오래된 댓글', 'AI 답변', '지운 답변'):
            self.assertNotIn(hidden, text)
        self.assertIn('■ 열린 글 — 2건', text)                       # 글 댓글 + 그 글의 답변 댓글
        self.assertIn('답변에 단 댓글', text)
        self.assertIn('■ 다른 글 — 2건', text)                       # 회원 답변 + 글 댓글
        self.assertIn('(답변): 회원 답변이에요', text)
        self.assertIn('답변 1건 · 댓글 3건', text)
        self.assertIn(f'https://example.test/{self.other.pk}/#answer_', html)
        self.assertNotIn('<script>alert(1)</script>', html)           # 사용자 입력은 이스케이프
        self.assertIn('&lt;script&gt;', html)
        self.assertIn(f'https://example.test/{self.open.pk}/#comment_', html)

    def test_include_staff_and_empty_period(self):
        out = StringIO()
        call_command('send_comment_report', '--include-staff', '--dry-run', stdout=out)
        self.assertIn('운영진 댓글', out.getvalue())
        self.assertEqual(len(mail.outbox), 0)                          # 미리보기는 보내지 않는다
        Comment.objects.all().delete()
        Answer.objects.all().delete()
        call_command('send_comment_report', '--to', 'ops@example.test', stdout=StringIO())
        self.assertIn('새 회원 답변·댓글이 없어요', mail.outbox[0].body)

    def test_bad_arguments(self):
        for args in (['--since', '2026/11/01'], ['--days', '0']):
            with self.subTest(args=args), self.assertRaises(CommandError):
                call_command('send_comment_report', *args, '--dry-run', stdout=StringIO())
