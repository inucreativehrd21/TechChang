import re

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from .models import (Answer, Category, CollectionProject, Comment, Portfolio,
                     PortfolioAsset, PortfolioCollection, Project, Question)


class NginxConfigTests(SimpleTestCase):
    def test_new_server_config_guards_private_folders(self):
        """새 서버는 이 파일을 복사해서 만들어요. 권한 확인이 빠지면 비공개 첨부가 그대로 열려요."""
        conf = (settings.BASE_DIR/'deploy/nginx.conf').read_text(encoding='utf-8')
        guarded = re.findall(r'location \^~ /media/(\w+)/ \{\s*alias \S+/media/\1/;\s*auth_request /_media_auth;', conf)
        self.assertEqual(set(guarded), {'question_files', 'questions', 'answers', 'comments', 'portfolio'})
        self.assertRegex(conf, r'location = /_media_auth \{\s*internal;\s*proxy_pass http://127\.0\.0\.1:8000/media/_authorize/;')


class MediaAuthorizationTests(TestCase):
    def setUp(self):
        self.client.defaults['HTTP_USER_AGENT'] = 'Mozilla/5.0'
        self.owner = User.objects.create_user('media_owner', password='test-password')
        self.other = User.objects.create_user('media_other', password='test-password')
        for user in (self.owner, self.other):
            user.profile.is_email_verified = True
            user.profile.save(update_fields=['is_email_verified'])
        self.category = Category.objects.create(name='문의')
        self.question = Question.objects.create(
            author=self.owner, category=self.category, subject='비공개 문의',
            content='본문', create_date=timezone.now(),
            file='question_files/private.pdf', image='questions/private.png',
        )
        self.collection = PortfolioCollection.objects.create(
            user=self.owner, portfolio_name='비공개 포트폴리오', slug='private-media',
            approval_status='draft', is_published=False,
        )
        self.asset = PortfolioAsset.objects.create(
            collection=self.collection, image='portfolio/html_assets/private.png',
            original_name='private.png',
        )

    def auth(self, path):
        return self.client.get('/media/_authorize/', HTTP_X_ORIGINAL_URI=path)

    def test_column_feed_excludes_bot_inquiry(self):
        from .feeds import ColumnFeed

        self.owner.username = Question.BOT_USERNAME
        self.owner.save(update_fields=['username'])
        self.assertNotIn(self.question, ColumnFeed().items())
        self.question.category = Category.objects.create(name='HRD')
        self.question.save(update_fields=['category'])
        self.assertIn(self.question, ColumnFeed().items())

    def test_private_question_and_portfolio_media_require_owner(self):
        for path in ('/media/question_files/private.pdf',
                     '/media/questions/private.png',
                     '/media/portfolio/html_assets/private.png'):
            with self.subTest(path=path):
                self.assertEqual(self.auth(path).status_code, 403)
                self.client.force_login(self.owner)
                self.assertEqual(self.auth(path).status_code, 204)
                self.client.force_login(self.other)
                self.assertEqual(self.auth(path).status_code, 403)
                self.client.logout()

    def test_public_media_and_unknown_files(self):
        self.question.category.name = '자유'
        self.question.category.save(update_fields=['name'])
        self.collection.approval_status = 'approved'
        self.collection.is_published = True
        self.collection.save(update_fields=['approval_status', 'is_published'])
        self.assertEqual(self.auth('/media/question_files/private.pdf').status_code, 204)
        self.assertEqual(self.auth('/media/portfolio/html_assets/private.png').status_code, 204)
        self.assertEqual(self.auth('/media/portfolio/html_assets/untracked.png').status_code, 403)
        self.assertEqual(self.auth('/media/portfolio/html_assets/private.html').status_code, 403)
        self.assertEqual(self.auth('/media/portfolio/../html_assets/private.png').status_code, 403)

    def test_related_images_follow_parent_visibility(self):
        Answer.objects.create(
            author=self.owner, question=self.question, content='답변',
            create_date=timezone.now(), image='answers/private.png',
        )
        Comment.objects.create(
            author=self.owner, question=self.question, content='댓글',
            create_date=timezone.now(), image='comments/private.png',
        )
        legacy = Portfolio.objects.create(
            user=self.owner, approval_status='draft', is_public=False,
            profile_image='portfolio/profiles/private.png',
        )
        Project.objects.create(
            portfolio=legacy, title='프로젝트', description='설명',
            image='portfolio/projects/private.png',
        )
        CollectionProject.objects.create(
            portfolio_collection=self.collection, title='컬렉션 프로젝트',
            description='설명', image='portfolio/projects/collection-private.png',
        )
        paths = ('/media/answers/private.png', '/media/comments/private.png',
                 '/media/portfolio/profiles/private.png',
                 '/media/portfolio/projects/private.png',
                 '/media/portfolio/projects/collection-private.png')
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.auth(path).status_code, 403)
                self.client.force_login(self.owner)
                self.assertEqual(self.auth(path).status_code, 204)
                self.client.logout()

    def test_invalid_portfolio_upload_is_rejected_before_save(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse('community:portfolio_collection_edit', args=[self.collection.slug]),
            {'profile_image': SimpleUploadedFile('attack.html', b'<script>alert(1)</script>',
                                                  content_type='text/html')},
        )
        self.assertEqual(response.status_code, 400)
        self.collection.refresh_from_db()
        self.assertFalse(self.collection.profile_image)

    def test_inaccessible_questions_cannot_change_answers_votes_or_points(self):
        from common.models import PointHistory

        answer = Answer.objects.create(author=self.owner, question=self.question, content='답변',
                                       create_date=timezone.now())
        self.client.force_login(self.other)
        points = self.other.profile.points
        history_count = PointHistory.objects.filter(user=self.other).count()
        for deleted in (False, True):
            if deleted:
                self.question.is_deleted = True
                self.question.category = Category.objects.create(name='일반')
                self.question.save()
            for name, target in [('answer_create', self.question), ('question_vote', self.question),
                                 ('answer_vote', answer)]:
                response = self.client.post(reverse(f'community:{name}', args=[target.pk]), {'content': '답변'})
                self.assertEqual(response.status_code, 404, name)
        self.assertEqual(self.question.answer_set.count(), 1)
        self.assertFalse(self.question.voter.exists())
        self.assertFalse(answer.voter.exists())
        self.other.profile.refresh_from_db()
        self.assertEqual(self.other.profile.points, points)
        self.assertEqual(PointHistory.objects.filter(user=self.other).count(), history_count)

    def test_deleting_answer_once_revokes_only_its_comment_media(self):
        from common.models import PointHistory

        self.client.force_login(self.owner)
        create = reverse('community:answer_create', args=[self.question.pk])
        for text in ('첫째', '둘째'):
            self.assertEqual(self.client.post(create, {'content': text}).status_code, 302)
        first, second = Answer.objects.filter(question=self.question).order_by('pk')
        for answer in (first, second):
            Comment.objects.create(author=self.owner, answer=answer, content='첨부', create_date=timezone.now(),
                                   image=f'comments/{answer.pk}.png')
            self.assertEqual(self.auth(f'/media/comments/{answer.pk}.png').status_code, 204)
        delete = reverse('community:answer_delete', args=[first.pk])
        self.assertEqual(self.client.post(delete).status_code, 302)
        self.owner.profile.refresh_from_db()
        balance = self.owner.profile.points
        self.assertEqual(self.client.post(delete).status_code, 404)
        self.owner.profile.refresh_from_db()
        self.assertEqual(self.owner.profile.points, balance)
        refunds = PointHistory.objects.filter(user=self.owner, description__startswith=f'답변 삭제 #{first.pk}:')
        self.assertEqual(refunds.count(), 1)
        self.assertEqual(self.auth(f'/media/comments/{first.pk}.png').status_code, 403)
        self.assertEqual(self.auth(f'/media/comments/{second.pk}.png').status_code, 204)

    def test_vote_get_cannot_change_state(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse('community:question_vote', args=[self.question.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertFalse(self.question.voter.filter(pk=self.other.pk).exists())


@skipUnlessDBFeature('has_select_for_update')
class AnswerDeletionConcurrencyTests(TransactionTestCase):
    def test_simultaneous_deletes_make_one_deduction(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        from common.models import PointHistory
        from .utils import award_answer_points

        user = User.objects.create_user('answer_owner')
        user.profile.is_email_verified = True
        user.profile.save(update_fields=['is_email_verified'])
        question = Question.objects.create(author=user, subject='질문', content='본문',
                                           category=Category.objects.create(name='일반'), create_date=timezone.now())
        answer = Answer.objects.create(author=user, question=question, content='답변', create_date=timezone.now())
        awarded = award_answer_points(user, answer)
        self.assertGreater(awarded, 0)
        clients = [Client(HTTP_USER_AGENT='Mozilla/5.0') for _ in range(2)]
        for client in clients:
            client.force_login(user)
        barrier = Barrier(2)
        url = reverse('community:answer_delete', args=[answer.pk])

        def delete(client):
            try:
                barrier.wait(timeout=10)
                return client.post(url).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(sorted(workers.map(delete, clients)), [302, 404])
        refunds = PointHistory.objects.filter(user=user, description__startswith=f'답변 삭제 #{answer.pk}:')
        self.assertEqual(list(refunds.values_list('amount', flat=True)), [-awarded])
