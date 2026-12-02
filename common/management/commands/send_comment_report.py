"""
회원 댓글 정리 메일 — 기간 안에 회원이 게시글(질문·칼럼과 그 답변)에 단 댓글을 글별로 묶어 운영자에게 한 통 보낸다.

정리는 코드로만 한다(AI 요약 없음): 댓글은 회원이 쓴 개인정보가 섞일 수 있는 내용이라 일반 콘텐츠 프롬프트에 넣지 않는다
(CLAUDE.md 개인정보 경계). 메일 HTML 은 장고 템플릿(자동 이스케이프)으로 만든다 — 댓글 본문은 사용자 입력이다.

모으는 것: 글에 단 **답변**(Answer — 화면에서 회원이 글 아래 쓰는 글이 이것이다)과 글·답변에 단 **댓글**(Comment).
2026-12-02: 처음엔 Comment 만 모아 서버 리포트의 '오늘 답변 5'가 메일에선 0건으로 빠졌다.
빼는 것: 운영진(staff·superuser), 연구팀 봇 계정, 탈퇴 회원, AI 답변, 삭제된 글·답변과 거기 달린 댓글.

사용법:
    python manage.py send_comment_report                 # 최근 7일, DJANGO_ADMIN_EMAIL 로
    python manage.py send_comment_report --days 30 --to admin@example.com
    python manage.py send_comment_report --since 2026-11-01 --dry-run   # 발송 없이 본문 출력

크론(운영, 매일 오전 8시 — 전날 8시부터 24시간분):
    0 8 * * * ... manage.py send_comment_report --days 1
"""
import os
from collections import Counter, OrderedDict
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

EXCERPT = 200
TOP_COMMENTERS = 5


def _excerpt(text: str) -> str:
    text = ' '.join((text or '').split())
    return text if len(text) <= EXCERPT else text[:EXCERPT].rstrip() + '…'


def collect(start, end, *, include_staff=False) -> dict:
    """기간 [start, end) 의 회원 댓글을 글별로 묶는다. 메일 본문(텍스트·HTML)이 같은 결과를 쓴다."""
    from common.management.commands.auto_write_columns import BOT_USERNAME
    from common.services.account import WITHDRAWN_PREFIX
    from common.templatetags.common_tags import display_name
    from community.models import Answer, Comment

    def members(qs):
        qs = (qs.filter(create_date__gte=start, create_date__lt=end)
              .exclude(author__username=BOT_USERNAME).exclude(author__username__startswith=WITHDRAWN_PREFIX))
        return qs if include_staff else qs.exclude(Q(author__is_staff=True) | Q(author__is_superuser=True))

    answers = (members(Answer.objects.filter(is_deleted=False, is_ai=False, question__is_deleted=False))
               .select_related('author', 'author__profile', 'question'))
    comments = (members(Comment.objects.exclude(question__is_deleted=True)
                        .exclude(answer__is_deleted=True).exclude(answer__question__is_deleted=True))
                .select_related('author', 'author__profile', 'question', 'answer__question'))
    entries = ([(a.create_date, a.question, '답변', f'answer_{a.pk}', a, False) for a in answers]
               + [(c.create_date, c.question or (c.answer.question if c.answer else None),
                   '답변에 단 댓글' if c.answer_id else '글에 단 댓글', f'comment_{c.pk}', c, bool(c.image))
                  for c in comments])
    base = getattr(settings, 'SITE_BASE_URL', 'https://techchang.com').rstrip('/')
    posts, people, kinds = OrderedDict(), Counter(), Counter()
    for at, post, kind, anchor, row, image in sorted(entries, key=lambda e: e[0]):
        if post is None:
            continue
        name = display_name(row.author)
        people[name] += 1
        kinds['답변' if kind == '답변' else '댓글'] += 1
        group = posts.setdefault(post.pk, {'title': post.subject, 'url': f'{base}/{post.pk}/', 'comments': []})
        group['comments'].append({'author': name, 'at': timezone.localtime(at), 'text': _excerpt(row.content),
                                  'kind': kind, 'image': image, 'url': f'{base}/{post.pk}/#{anchor}'})
    groups = sorted(posts.values(), key=lambda g: (-len(g['comments']), g['title']))
    return {'start': timezone.localtime(start), 'end': timezone.localtime(end),
            'total': sum(people.values()), 'answers': kinds['답변'], 'comments': kinds['댓글'],
            'people': len(people), 'post_count': len(groups),
            'top': people.most_common(TOP_COMMENTERS), 'posts': groups, 'include_staff': include_staff}


def render_text(data: dict) -> str:
    lines = [f"테크창 회원 답변·댓글 정리 ({data['start']:%Y-%m-%d %H:%M} ~ {data['end']:%Y-%m-%d %H:%M})", '']
    if not data['total']:
        return '\n'.join(lines + ['이 기간에 새 회원 답변·댓글이 없어요.'])
    lines.append(f"답변 {data['answers']}건 · 댓글 {data['comments']}건 · 쓴 회원 {data['people']}명 · "
                 f"글 {data['post_count']}편")
    lines.append('많이 쓴 회원: ' + ', '.join(f'{n}({c}건)' for n, c in data['top']))
    for post in data['posts']:
        lines += ['', f"■ {post['title']} — {len(post['comments'])}건", f"  {post['url']}"]
        for c in post['comments']:
            lines.append(f"  - {c['at']:%m.%d %H:%M} {c['author']} ({c['kind']}{', 이미지' if c['image'] else ''}): {c['text']}")
    return '\n'.join(lines)


class Command(BaseCommand):
    help = '기간 안의 회원 댓글을 글별로 정리해 운영자에게 메일 한 통을 보냅니다.'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=7, help='최근 며칠(기본 7일). --since 를 주면 무시')
        parser.add_argument('--since', default='', help='시작일 YYYY-MM-DD(그날 0시부터 지금까지)')
        parser.add_argument('--to', default='', help='수신자(기본: DJANGO_ADMIN_EMAIL → settings.ADMINS 첫 주소)')
        parser.add_argument('--include-staff', action='store_true', help='운영진 댓글도 포함')
        parser.add_argument('--dry-run', action='store_true', help='발송 없이 본문만 출력')

    def handle(self, *args, **opts):
        end = timezone.now()
        if opts['since']:
            try:
                day = datetime.strptime(opts['since'], '%Y-%m-%d').date()
            except ValueError as exc:
                raise CommandError('--since 는 YYYY-MM-DD 형식이에요.') from exc
            start = timezone.make_aware(datetime.combine(day, time.min))
        else:
            if opts['days'] < 1:
                raise CommandError('--days 는 1 이상이에요.')
            start = end - timedelta(days=opts['days'])
        if start >= end:
            raise CommandError('시작 시각이 지금보다 늦어요.')
        recipient = (opts['to'] or os.environ.get('DJANGO_ADMIN_EMAIL', '')
                     or (getattr(settings, 'ADMINS', None) or [('', '')])[0][1])
        if not recipient and not opts['dry_run']:
            raise CommandError('수신자 이메일이 없어요. --to 또는 DJANGO_ADMIN_EMAIL 을 설정하세요.')

        data = collect(start, end, include_staff=opts['include_staff'])
        text = render_text(data)
        if opts['dry_run']:
            enc = getattr(self.stdout._out, 'encoding', None) or 'utf-8'
            self.stdout.write(text.encode(enc, errors='replace').decode(enc))
            return
        html = render_to_string('common/comment_report_email.html', data)
        subject = (f"[테크창] 💬 회원 답변·댓글 정리 {data['start']:%m.%d}~{data['end']:%m.%d} "
                   f"({data['total']}건)")
        send_mail(subject=subject, message=text, from_email=settings.DEFAULT_FROM_EMAIL,
                  recipient_list=[recipient], html_message=html, fail_silently=False)
        self.stdout.write(self.style.SUCCESS(f"회원 댓글 정리 발송 완료 → {recipient} ({data['total']}건)"))
