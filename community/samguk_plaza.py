"""천하도에서 만나는 자리: 통합 채팅, 다른 성 구경, 방명록. 이름은 모두 성 이름이에요.

- 채팅은 7일 뒤 지워지고, 신고된 글만 90일 남아요(samguk_daily 가 매일 정리해요). 처리방침 시행일부터 열려요.
- 도배: 3초에 한 번, 1분에 여섯 번, 같은 말은 5분에 한 번. 욕설과 링크는 보낼 수 없어요.
- 신고가 세 성에서 들어온 글은 운영자가 볼 때까지 가려요.
"""
from datetime import date, timedelta
import re
import unicodedata

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import samguk
from .models import SamgukChat, SamgukFort, SamgukFriend, SamgukGuestbook
from .samguk_campaign_battle import OFFICERS

OPENS = date(2027, 1, 8)                                        # 채팅을 적은 개인정보 처리방침의 시행일
LENGTH, SHOWN = 100, 60
GAP, BURST, REPEAT = timedelta(seconds=3), 6, timedelta(minutes=5)
KEEP, KEEP_REPORTED = timedelta(days=7), timedelta(days=90)
HIDE_AT = 3
MUTE = timedelta(days=1)
LINK = re.compile(r'https?:|www\.|[a-z0-9-]+\.(com|net|org|kr|io|gg|me|xyz|shop|link|tv)\b|오픈\s*채팅|카톡\s*(방|아이디)', re.I)
# 문장에서 쓰는 금칙어예요. 성 이름용(samguk_world.RESTRICTED)과 달리 "다시 방패병", "보지 마세요" 같은 평범한 말은 지나가요.
CURSE = re.compile('|'.join((
    r'(?<![다역출잠도동혹몹즉임택표게몇])[시씨쉬쒸쓔씌씹슈][^가-힣\s]{0,3}[발빨팔벌펄뻘](?![점표전견달생행령간굴휘걸])',
    r'(?<![가-힣])[시씨쉬][\s\W\d_]+[발빨](?![가-힣])|[시씨]이+[발빨벌]', r'씨[^가-힣\s]{0,3}[발빨벌뻘]', r'ㅅ[^가-힣ㄱ-ㅎ]{0,2}ㅂ(?![ㄱ-ㅎ])|ㅆ[^가-힣]{0,2}ㅂ|ㅂ[^가-힣ㄱ-ㅎ]{0,2}ㅅ(?![ㄱ-ㅎ])|ㅄ',
    r'ㅈ[^가-힣ㄱ-ㅎ]{0,2}ㄹ(?![ㄱ-ㅎ])|ㅈ[^가-힣ㄱ-ㅎ]{0,2}ㄴ(?![ㄱ-ㅎ])|ㄷㅊ|ㄲㅈ', r'[시씨]부[랄럴]|시[^가-힣\s]{0,2}바[랄알]',
    r'(?<![창패궁기보수])병[^가-힣\s]{0,2}[신씬](?![청경규나])|[븅빙]신', r'[개깨][^가-힣\s]{0,2}[새쌔세쉐색쎄][^가-힣\s]{0,2}[끼키]|새끼(?!손|고양|강아|호랑|발|줄)|개같은|개년|개놈|개소리',
    r'좆|좃|[졷존죤]나|존[^가-힣\s]{0,2}내|지랄|염병하|닥쳐|꺼져라|[뒤디][져질](라|래|버)', r'미친[^가-힣]*[놈년새]|또라이|돌아이|빡대가리|대가리[^가-힣]*(깨|터)|호로새|쌍[놈년]|썅',
    r'느금|니[^가-힣\s]{0,2}[애에]미|엠창|애비[^가-힣]*(없|뒤)|애미|패드립', r'보빨|섹[^가-힣\s]{0,2}스|강간|성폭행|창녀|몸캠|야동',
    r'짱깨|쪽바리|깜둥이|전라디언|홍어새|한남충|김치녀|된장녀|틀딱|맘충|급식충|장애인?새|정신병자|병자새|fuck|shit|bitch|asshole',
)), re.I)


def check(ok, message):
    if not ok:
        raise samguk.GameError(message)


def clean(text, limit=LENGTH):
    """보낼 수 있는 글인지 확인하고 다듬어요. 방명록과 채팅이 함께 써요."""
    check(isinstance(text, str), '글을 적어 주세요.')
    text = ' '.join(unicodedata.normalize('NFC', ''.join(c for c in text if c.isprintable() or c.isspace())).split())
    text = re.sub(r'(.)\1{7,}', lambda m: m[1]*7, text)
    check(any(c.isalnum() or 'ㄱ' <= c <= 'ㅣ' for c in text), '글을 적어 주세요.')
    check(len(text) <= limit, f'{limit}자까지 적을 수 있어요.')
    check(not LINK.search(text), '링크나 다른 채팅방 안내는 보낼 수 없어요.')
    check(not CURSE.search(text) and not CURSE.search(re.sub(r'(.)\1+', r'\1', text)), '욕설이나 비하하는 말은 보낼 수 없어요. 고쳐서 다시 보내 주세요.')
    return text


def named(fort):
    from .samguk_world import identity
    return identity(fort)


def blocked_ids(user):
    """서로 차단한 사람의 회원 번호"""
    pairs = SamgukFriend.objects.filter(status='blocked').filter(Q(from_user=user) | Q(to_user=user))
    return {b if a == user.pk else a for a, b in pairs.values_list('from_user_id', 'to_user_id')}


# ── 채팅 ──
def fort_of(user):
    fort = SamgukFort.objects.filter(campaign__user=user).first()
    check(fort, '삼국지를 한 번 열면 성이 생겨요. 게임을 먼저 시작해 주세요.')
    return fort


def is_open(user, today=None):
    return user.is_staff or (today or timezone.localdate()) >= OPENS


def line(row, fort, staff):
    return dict(id=row.pk, fort=row.fort_id, name=named(row.fort), text=row.text, at=int(row.created.timestamp()*1000),
                mine=row.fort_id == fort.pk, **(dict(reports=len(row.reporters), hidden=row.hidden) if staff else {}))


def chat(user, after=0):
    """after 보다 새로운 글. 처음에는 최근 글만 보내요."""
    fort = fort_of(user)
    if not is_open(user):
        return dict(open=False, opens=OPENS.isoformat(), items=[], last=0)
    rows = SamgukChat.objects.filter(pk__gt=after, created__gt=timezone.now()-KEEP).exclude(
        fort__campaign__user_id__in=blocked_ids(user)).select_related('fort')
    if not user.is_staff:
        rows = rows.filter(hidden=False)
    rows = [*rows.order_by('-pk')[:SHOWN]][::-1]
    # 그사이 가려지거나 지워진 글은 화면에서도 내려요.
    gone = [] if not after else [*SamgukChat.objects.filter(pk__lte=after, pk__gt=after-SHOWN, hidden=True).values_list('pk', flat=True)]
    return dict(open=True, items=[line(r, fort, user.is_staff) for r in rows], last=rows[-1].pk if rows else after, gone=gone,
                muted=int(fort.muted.timestamp()*1000) if fort.muted and fort.muted > timezone.now() else 0, staff=user.is_staff)


@transaction.atomic
def say(user, text):
    # 한꺼번에 보낸 글도 차례로 세도록 내 성 줄을 잠가요.
    fort, now = SamgukFort.objects.select_for_update().get(pk=fort_of(user).pk), timezone.now()
    check(is_open(user), f'통합 채팅은 {OPENS.month}월 {OPENS.day}일에 열려요.')
    check(not fort.muted or fort.muted <= now, '신고가 확인되어 지금은 채팅을 보낼 수 없어요.')
    text = clean(text)
    mine = [*fort.chats.filter(created__gt=now-REPEAT).order_by('-pk')[:20]]
    check(not mine or now-mine[0].created >= GAP, '조금 천천히 보내 주세요.')
    check(sum(now-m.created < timedelta(minutes=1) for m in mine) < BURST, '1분에 여섯 번까지 보낼 수 있어요. 잠시 뒤에 다시 보내 주세요.')
    fold = lambda t: re.sub(r'[\W_]|(.)(?=\1)', '', t).lower()
    check(all(fold(m.text) != fold(text) for m in mine), '같은 말을 되풀이해 보낼 수 없어요.')
    return line(fort.chats.create(text=text, created=now), fort, user.is_staff)


@transaction.atomic
def moderate(user, op, pk):
    """신고는 누구나, 지우기와 하루 쉬게 하기는 운영자가 해요. 자기 글은 스스로 지울 수 있어요."""
    fort = fort_of(user)
    check(type(pk) is int, '글을 찾을 수 없어요.')
    row = SamgukChat.objects.select_for_update().filter(pk=pk).first()
    check(row, '이미 지워진 글이에요.')
    if op == 'report':
        check(row.fort_id != fort.pk, '내 글은 신고할 수 없어요.')
        check(fort.pk not in row.reporters, '이미 신고한 글이에요. 운영자가 확인할게요.')
        row.reporters = [*row.reporters, fort.pk]
        row.hidden = row.hidden or len(row.reporters) >= HIDE_AT
        row.save(update_fields=['reporters', 'hidden'])
    elif op == 'delete' and (user.is_staff or row.fort_id == fort.pk):
        row.hidden = True
        row.save(update_fields=['hidden'])
    elif op == 'mute' and user.is_staff:
        SamgukFort.objects.filter(pk=row.fort_id).update(muted=timezone.now()+MUTE)
        row.hidden = True
        row.save(update_fields=['hidden'])
    else:
        check(False, '할 수 없는 일이에요.')
    return dict(id=row.pk, hidden=row.hidden)


def purge(now):
    """기한이 지난 채팅을 지우고, 지운 수를 돌려줘요."""
    old = SamgukChat.objects.filter(created__lt=now-KEEP)
    return old.filter(reporters=[]).delete()[0]+old.filter(created__lt=now-KEEP_REPORTED).delete()[0]


# ── 구경과 방명록 ──
def notes(fort, viewer):
    owner = fort.campaign.user_id
    rows = SamgukGuestbook.objects.filter(owner_id=owner).select_related('author__samguk_campaign__fort').defer(
        'author__samguk_campaign__state').exclude(author_id__in=blocked_ids(viewer))
    if viewer.pk != owner:
        rows = rows.filter(hidden=False)
    out = []
    for r in rows[:30]:
        writer = getattr(getattr(r.author, 'samguk_campaign', None), 'fort', None)
        out.append(dict(id=r.pk, name=named(writer), fort=writer.pk if writer else 0, text=r.text, day=r.day.isoformat(),
                        mine=r.author_id == viewer.pk, hidden=r.hidden))
    return out


def visit(fort, viewer):
    """성을 구경해요. 건물 배치와 대표 장수, 방명록만 보이고 병사와 군량은 보이지 않아요."""
    s = fort.campaign.state
    if 'estate' not in s or 'b' not in s['estate']:
        check(False, '아직 새 영지로 옮기지 않은 성이에요. 성주가 다시 들어오면 구경할 수 있어요.')
    e, owned = s['estate'], s.get('owned', [])
    team = [c for c in (s.get('display'), *s['team']) if c in OFFICERS]
    today = samguk.game_day()
    return dict(id=fort.pk, name=named(fort), level=fort.level, power=fort.power//10*10, mine=fort.campaign.user_id == viewer.pk,
                b=[{k: b[k] for k in ('i', 'k', 'x', 'y', 'l')} for b in e['b']], walls=e['walls'], team=[*dict.fromkeys(team)][:4],
                officers=len(owned), stage=s['level'], honors=s.get('honors', []),
                wrote=SamgukGuestbook.objects.filter(owner=fort.campaign.user_id, author=viewer, day=today).exists(), notes=notes(fort, viewer))


def greet(fort, me, user, text):
    owner = fort.campaign.user
    text, day = clean(text), samguk.game_day()
    check(owner.pk != user.pk, '내 성에는 인사를 남길 수 없어요.')
    check(not me.muted or me.muted <= timezone.now(), '신고가 확인되어 지금은 글을 남길 수 없어요.')
    _, new = SamgukGuestbook.objects.get_or_create(owner=owner, author=user, day=day, defaults=dict(text=text))
    check(new, '이 성에는 오늘 이미 인사를 남겼어요.')
    return visit(fort, user)


def tidy(fort, user, value):
    """내 방명록에서 글을 가리거나 지우고, 남의 글을 신고해요."""
    op, pk = value.get('how'), value.get('id')
    check(type(pk) is int, '글을 찾을 수 없어요.')
    row = SamgukGuestbook.objects.filter(pk=pk).first()
    check(row, '이미 지워진 글이에요.')
    if op == 'report':
        SamgukGuestbook.objects.filter(pk=pk).update(reported=True)
    elif op == 'delete' and (user.pk in (row.owner_id, row.author_id) or user.is_staff):
        row.delete()
    elif op == 'hide' and user.pk == row.owner_id:
        SamgukGuestbook.objects.filter(pk=pk).update(hidden=not row.hidden)
    else:
        check(False, '할 수 없는 일이에요.')
    home = SamgukFort.objects.select_related('campaign__user').filter(campaign__user_id=row.owner_id).first()
    return visit(home or fort, user)
